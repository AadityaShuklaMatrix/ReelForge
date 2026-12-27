"""
Unified Gemini API helper for ReelForge.
Uses the Interactions API (v1beta) with automatic retries, Files API upload/cleanup,
and strict Pydantic JSON parsing so every AI step returns validated structured data.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import TypeVar

from google import genai
from pydantic import BaseModel

from runner.rate_limit import (
    RateLimitExceededError,
    check_before_request,
    classify_and_record_gemini_error,
    record_gemini_spend,
    record_request,
)

T = TypeVar("T", bound=BaseModel)

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_LLM_MODEL = os.environ.get("REELFORGE_LLM_MODEL", "gemini-3.5-flash-lite")
FALLBACK_LLM_MODEL = os.environ.get("REELFORGE_FALLBACK_MODEL", "gemini-4-hydrogen")
DEFAULT_TTS_MODEL = os.environ.get("REELFORGE_TTS_MODEL", "gemini-3.8-flash-lite-tts")
DEFAULT_TRANSCRIBE_MODEL = os.environ.get("REELFORGE_TRANSCRIBE_MODEL", "gemini-transcribe-1")
DEFAULT_IMAGE_MODEL = os.environ.get("REELFORGE_IMAGE_MODEL", "gemini-3.1-flash-lite-image")

# Published Google AI Studio paid-tier rates (USD per 1M tokens)
MODEL_RATES_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-4-hydrogen": (0.30, 2.50),
    "gemini-3.8-flash-lite-tts": (0.50, 6.00),
    "gemini-transcribe-1": (1.25, 7.50),
    "gemini-3.1-flash-lite-image": (0.30, 30.00),
}


def summarize_usage(step: str, model: str, usage: dict | None, cached: bool = False) -> dict:
    """Normalize a Gemini usage dict into clean token counts and estimated paid USD cost."""
    u = usage or {}
    in_tok = int(u.get("total_input_tokens") or u.get("prompt_token_count") or 0)
    out_tok = int(u.get("total_output_tokens") or u.get("candidates_token_count") or 0)
    tot_tok = int(u.get("total_tokens") or (in_tok + out_tok))
    in_rate, out_rate = MODEL_RATES_PER_1M.get(model, (0.30, 2.50))
    est_usd = 0.0 if cached else (in_tok * in_rate + out_tok * out_rate) / 1_000_000.0
    return {
        "step": step,
        "model": model,
        "cached": cached,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "total_tokens": tot_tok,
        "est_paid_usd": round(est_usd, 6),
    }


def load_env_value(key_name: str) -> str:
    """Read an API key from environment or nearby .env files without logging secrets."""
    val = os.environ.get(key_name, "").strip()
    if val:
        return val
    here = Path(__file__).resolve()
    candidates = [
        here.parents[1] / ".env",       # projects/reelforge/.env
        Path.cwd() / ".env",
    ]
    if len(here.parents) > 3:
        candidates.insert(1, here.parents[3] / ".env")  # optional parent VideoStudio/.env
    for env_path in candidates:
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == key_name:
                return v.strip().strip('"').strip("'")
    return ""


def get_api_key() -> str:
    key = load_env_value("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is missing in environment or .env")
    return key


def get_sdk_client(api_key: str | None = None) -> genai.Client:
    return genai.Client(api_key=api_key or get_api_key(), http_options={"api_version": "v1beta"})


def call_interactions_rest(payload: dict, api_key: str | None = None, timeout_sec: int = 75) -> dict:
    """
    POST to Gemini Interactions API with fail-fast rate-limit & credit enforcement.
    - Checks persisted cooldowns & daily spend cap BEFORE touching the network.
    - On HTTP 429 / 402 / quota or billing errors: records exact cooldown & raises
      RateLimitExceededError IMMEDIATELY (zero blind waiting/retrying!).
    - On transient 503 overload only: tries 1 quick fallback switch (never hangs).
    """
    key = api_key or get_api_key()
    cur_payload = dict(payload)
    last_err: Exception | None = None

    for attempt in range(2):
        model = str(cur_payload.get("model") or DEFAULT_LLM_MODEL)
        bucket = f"gemini:{model}"
        check_before_request(bucket=bucket, provider="gemini")

        body = json.dumps(cur_payload).encode("utf-8")
        req = urllib.request.Request(
            INTERACTIONS_URL,
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        record_request(bucket=bucket, window_sec=65)
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            usage = data.get("usage")
            if isinstance(usage, dict):
                rec = summarize_usage("api", model, usage, cached=False)
                record_gemini_spend(rec["est_paid_usd"])
            return data
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")[:8192]
            except Exception:
                pass
            rl_err = classify_and_record_gemini_error(
                model=model,
                status_code=e.code,
                headers=e.headers,
                body_text=err_body,
            )
            if rl_err is not None:
                raise rl_err from e

            # Only retry ONCE on transient 503 server overload (not rate-limit/quota)
            if e.code == 503 and attempt == 0:
                if model == DEFAULT_LLM_MODEL and FALLBACK_LLM_MODEL != model:
                    print(f"  [gemini] {model} overloaded (503), switching once to {FALLBACK_LLM_MODEL}...", flush=True)
                    cur_payload["model"] = FALLBACK_LLM_MODEL
                else:
                    print(f"  [gemini] HTTP 503 transient overload on {model}, retrying once in 3s...", flush=True)
                    time.sleep(3.0)
                last_err = RuntimeError(f"HTTP {e.code}: {err_body[:400]}")
                continue
            raise RuntimeError(f"Gemini API HTTP {e.code}: {err_body[:600]}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == 0:
                if cur_payload.get("model") == DEFAULT_LLM_MODEL and FALLBACK_LLM_MODEL != DEFAULT_LLM_MODEL:
                    print(f"  [gemini] {DEFAULT_LLM_MODEL} timed out, switching once to {FALLBACK_LLM_MODEL}...", flush=True)
                    cur_payload["model"] = FALLBACK_LLM_MODEL
                else:
                    print(f"  [gemini] Network/timeout ({e}), retrying once in 3s...", flush=True)
                    time.sleep(3.0)
                last_err = e
                continue
            raise
    raise RuntimeError(f"Gemini API failed: {last_err}")


def extract_output_text(resp: dict) -> str:
    """Extract combined model output text from an Interactions API response."""
    parts: list[str] = []
    for step in resp.get("steps", []):
        if step.get("type") == "model_output":
            for item in step.get("content", []):
                if item.get("type") == "text" and item.get("text"):
                    parts.append(str(item["text"]))
    # Fallback for older 'outputs' key if returned
    if not parts:
        for item in resp.get("outputs", []):
            if item.get("type") == "text" and item.get("text"):
                parts.append(str(item["text"]))
    return "\n".join(parts).strip()


def extract_json_object(raw_text: str) -> dict:
    """Robustly pull a JSON object out of model output (even if wrapped in code fences)."""
    txt = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, re.S)
    if fence:
        txt = fence.group(1)
    else:
        start = txt.find("{")
        end = txt.rfind("}")
        if start != -1 and end != -1 and end > start:
            txt = txt[start : end + 1]
    return json.loads(txt)


def generate_structured(
    input_content: list[dict] | str,
    schema_cls: type[T],
    system_instruction: str,
    model: str = DEFAULT_LLM_MODEL,
    api_key: str | None = None,
    timeout_sec: int = 120,
) -> tuple[T, dict]:
    """
    Call Gemini Interactions API and return (validated_pydantic_instance, usage_dict).
    Retries once with the Pydantic validation error if the model slips on any field.
    """
    schema_json = json.dumps(schema_cls.model_json_schema(), indent=2)
    full_sys = (
        f"{system_instruction.strip()}\n\n"
        "Return ONLY one valid JSON object matching this exact JSON Schema (no markdown commentary outside JSON):\n"
        f"{schema_json}"
    )

    if isinstance(input_content, str):
        inp = [{"type": "user_input", "content": [{"type": "text", "text": input_content}]}]
    else:
        inp = [{"type": "user_input", "content": input_content}]

    last_err = ""
    for attempt in range(2):
        cur_inp = inp
        if attempt == 1:
            cur_inp = [
                {
                    "type": "user_input",
                    "content": list(inp[0]["content"])
                    + [
                        {
                            "type": "text",
                            "text": (
                                f"Your previous JSON failed schema validation with:\n{last_err}\n"
                                "Fix every invalid field and return ONLY the corrected valid JSON object."
                            ),
                        }
                    ],
                }
            ]
        payload = {
            "model": model,
            "system_instruction": full_sys,
            "input": cur_inp,
            "store": False,
        }
        resp = call_interactions_rest(payload, api_key=api_key, timeout_sec=timeout_sec)
        raw = extract_output_text(resp)
        try:
            data = extract_json_object(raw)
            obj = schema_cls.model_validate(data)
            return obj, resp.get("usage", {})
        except Exception as e:
            last_err = str(e)
            if attempt == 0:
                print(f"  [gemini] Schema retry ({e.__class__.__name__})...", flush=True)
                continue
            raise RuntimeError(f"Failed to parse {schema_cls.__name__}: {e}\nRaw output:\n{raw[:800]}") from e
    raise RuntimeError("Unreachable")


def upload_video_and_wait(
    video_path: Path,
    api_key: str | None = None,
    poll_sec: float = 2.0,
    max_wait_sec: float = 120.0,
):
    """Upload a video via Gemini Files API and poll until ACTIVE (with timeout & rate-limit guard)."""
    check_before_request(bucket="gemini:files_api", provider="gemini")
    client = get_sdk_client(api_key)
    print(f"  [files] Uploading {video_path.name} ({video_path.stat().st_size / 1e6:.2f} MB)...", flush=True)
    record_request(bucket="gemini:files_api", window_sec=65)
    try:
        uploaded = client.files.upload(file=str(video_path))
    except Exception as e:
        code = getattr(e, "code", None) or getattr(e, "status_code", None)
        if code in (429, 402, 403) or "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
            rl = classify_and_record_gemini_error("files_api", int(code or 429), {}, str(e))
            if rl is not None:
                raise rl from e
        raise

    t0 = time.time()
    while True:
        info = client.files.get(name=uploaded.name)
        state = str(getattr(info, "state", "")).upper()
        if "ACTIVE" in state:
            print(f"  [files] Ready: {info.name}", flush=True)
            return client, info
        if "FAILED" in state:
            raise RuntimeError(f"Gemini file processing failed for {video_path.name}: {info}")
        if time.time() - t0 > max_wait_sec:
            raise TimeoutError(f"Gemini file processing timed out after {max_wait_sec:.0f}s for {video_path.name}")
        time.sleep(poll_sec)


def delete_file_safe(client: genai.Client, file_name: str) -> None:
    try:
        client.files.delete(name=file_name)
    except Exception as e:
        print(f"  [files] Warning: cleanup failed for {file_name}: {e}", flush=True)


def generate_ai_image(
    prompt: str,
    out_path: Path,
    aspect_ratio: str = "9:16",
    model: str = DEFAULT_IMAGE_MODEL,
    api_key: str | None = None,
) -> tuple[Path, dict]:
    """Generate a vertical 9:16 hero image using Gemini Image (Nano Banana 2 Lite by default)."""
    payload = {
        "model": model,
        "input": prompt,
        "response_modalities": ["image"],
        "response_format": {
            "type": "image",
            "aspect_ratio": aspect_ratio,
        },
        "store": False,
    }
    resp = call_interactions_rest(payload, api_key=api_key, timeout_sec=90)
    img_b64 = None
    for step in resp.get("steps", []):
        if step.get("type") == "model_output":
            for item in step.get("content", []):
                if item.get("type") == "image" and item.get("data"):
                    img_b64 = item["data"]
                    break
    if not img_b64:
        raise RuntimeError(f"No image data returned from {model}: {str(resp)[:400]}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(base64.b64decode(img_b64))
    return out_path, resp.get("usage", {})
