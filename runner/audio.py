"""
Milestone 1B (Part 3) — Single-Call Cached Audio, Exact Word Timings, Procedural SFX & FFmpeg Mixer.
Uses ONE TTS call + ONE Transcribe call per Reel (staying well inside Free Tier 3 RPM limits
while producing natural continuous vocal flow), then aligns every scene boundary & caption chunk
precisely to the spoken word timestamps.
"""
from __future__ import annotations

import asyncio
import base64
import difflib
import hashlib
import inspect
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from runner.gemini_client import (
    DEFAULT_TRANSCRIBE_MODEL,
    DEFAULT_TTS_MODEL,
    call_interactions_rest,
    get_api_key,
    summarize_usage,
)
from runner.models import StoryboardJSON
from runner.rate_limit import RateLimitExceededError

FPS = 30
SAMPLE_RATE = 48000
TAIL_END_SEC = 0.50

REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIO_CACHE_DIR = REPO_ROOT / "work" / "cache" / "audio"

# Free Microsoft Edge Neural backup voices mapped to each Gemini voice profile
EDGE_VOICE_MAP: dict[str, str] = {
    "Puck": "en-US-AndrewMultilingualNeural",
    "Kore": "en-US-AvaMultilingualNeural",
    "Charon": "en-US-ChristopherNeural",
    "Fenrir": "en-US-BrianMultilingualNeural",
    "Aoede": "en-US-EmmaMultilingualNeural",
}


def sha16(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def probe_duration(path: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(res.stdout.strip())


def prepare_trimmed_wav(raw_wav: Path, out_wav: Path, tempo: float) -> float:
    tempo_filter = f"atempo={tempo:.3f}," if abs(tempo - 1.0) > 0.01 else ""
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_wav),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.06:start_threshold=-42dB,areverse,"
            f"{tempo_filter}aresample={SAMPLE_RATE}",
            "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True,
    )
    return probe_duration(out_wav)


def pad_wav_to_frames(src_wav: Path, out_wav: Path, total_frames: int) -> None:
    tsec = total_frames / FPS
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_wav),
            "-af", f"aresample={SAMPLE_RATE},apad=pad_dur={tsec + 1.0:.4f},atrim=0:{tsec:.6f},asetpts=PTS-STARTPTS",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )


def parse_offset_sec(val) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    return float(str(val).strip().rstrip("s"))


def tts_full_script(
    api_key: str,
    full_text: str,
    style: str,
    voice: str,
    tempo: float,
    force: bool = False,
) -> tuple[Path, str, float, bool, dict]:
    AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    sig = sha16(f"tts_full|{DEFAULT_TTS_MODEL}|{voice}|{tempo:.3f}|{style}|{full_text}")
    trimmed = AUDIO_CACHE_DIR / f"{sig}.wav"
    usage_cache = AUDIO_CACHE_DIR / f"{sig}_tts_usage.json"
    if not force and trimmed.exists() and trimmed.stat().st_size > 4000:
        cached_u = json.loads(usage_cache.read_text(encoding="utf-8")) if usage_cache.exists() else {}
        return trimmed, sig, probe_duration(trimmed), True, cached_u

    payload = {
        "model": DEFAULT_TTS_MODEL,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": full_text,
                        "annotations": [{"type": "speech_metadata", "style": style}],
                    }
                ],
            }
        ],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]},
        "store": False,
    }
    res = call_interactions_rest(payload, api_key=api_key, timeout_sec=90)
    audio_b64 = None
    for step in res.get("steps", []):
        if step.get("type") == "model_output":
            for item in step.get("content", []):
                if item.get("type") == "audio" and item.get("data"):
                    audio_b64 = item["data"]
    if not audio_b64:
        raise RuntimeError(f"No TTS audio returned: {str(res)[:300]}")

    raw_wav = AUDIO_CACHE_DIR / f"{sig}_raw.wav"
    raw_wav.write_bytes(base64.b64decode(audio_b64))
    dur = prepare_trimmed_wav(raw_wav, trimmed, tempo=tempo)
    raw_wav.unlink(missing_ok=True)
    usage = res.get("usage", {})
    usage_cache.write_text(json.dumps(usage, indent=2), encoding="utf-8")
    return trimmed, sig, dur, False, usage


async def _run_edge_tts_async(full_text: str, edge_voice: str, raw_mp3: Path) -> list[dict]:
    import edge_tts

    kwargs = {}
    if "boundary" in inspect.signature(edge_tts.Communicate.__init__).parameters:
        kwargs["boundary"] = "WordBoundary"
    comm = edge_tts.Communicate(full_text, edge_voice, **kwargs)
    words: list[dict] = []
    with raw_mp3.open("wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                txt = str(chunk.get("text", "")).strip()
                if not txt:
                    continue
                s_sec = float(chunk.get("offset", 0)) / 10_000_000.0
                d_sec = float(chunk.get("duration", 500_000)) / 10_000_000.0
                words.append({"text": txt, "startSec": round(s_sec, 4), "endSec": round(s_sec + max(0.05, d_sec), 4)})
    return words


def tts_full_script_edge(
    full_text: str,
    voice: str,
    tempo: float,
    force: bool = False,
) -> tuple[Path, str, float, bool, list[dict], str]:
    """Free neural backup TTS via edge-tts ($0, no API key, works on Windows & Linux CI)."""
    AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    edge_voice = EDGE_VOICE_MAP.get(voice, "en-US-AndrewMultilingualNeural")
    sig = sha16(f"tts_edge|{edge_voice}|{tempo:.3f}|{full_text}")
    trimmed = AUDIO_CACHE_DIR / f"{sig}.wav"
    edge_words_cache = AUDIO_CACHE_DIR / f"{sig}_edge_words.json"

    if not force and trimmed.exists() and trimmed.stat().st_size > 4000:
        ew = json.loads(edge_words_cache.read_text(encoding="utf-8")) if edge_words_cache.exists() else []
        return trimmed, sig, probe_duration(trimmed), True, ew, edge_voice

    raw_mp3 = AUDIO_CACHE_DIR / f"{sig}_raw.mp3"
    raw_words = asyncio.run(_run_edge_tts_async(full_text, edge_voice, raw_mp3))
    if not raw_mp3.exists() or raw_mp3.stat().st_size < 1000:
        raise RuntimeError(f"edge-tts failed to produce audio for voice '{edge_voice}'")

    raw_dur = max(0.1, probe_duration(raw_mp3))
    dur = prepare_trimmed_wav(raw_mp3, trimmed, tempo=tempo)
    raw_mp3.unlink(missing_ok=True)

    # Scale raw WordBoundary timings smoothly to the trimmed/tempo-adjusted WAV duration
    scaled_words: list[dict] = []
    if raw_words:
        first_start = raw_words[0]["startSec"]
        last_end = max(first_start + 0.1, raw_words[-1]["endSec"])
        span = max(0.1, min(raw_dur, last_end) - first_start)
        scale = dur / span
        for w in raw_words:
            ns = max(0.0, (w["startSec"] - first_start) * scale)
            ne = min(dur, max(ns + 0.05, (w["endSec"] - first_start) * scale))
            scaled_words.append({"text": w["text"], "startSec": round(ns, 4), "endSec": round(ne, 4)})
    edge_words_cache.write_text(json.dumps(scaled_words, indent=2), encoding="utf-8")
    return trimmed, sig, dur, False, scaled_words, edge_voice


def transcribe_full_audio(
    api_key: str,
    wav_path: Path,
    wav_sig: str,
    force: bool = False,
) -> tuple[list[dict], bool, dict]:
    tx_cache = AUDIO_CACHE_DIR / f"{wav_sig}_words.json"
    usage_cache = AUDIO_CACHE_DIR / f"{wav_sig}_tx_usage.json"
    if not force and tx_cache.exists():
        cached_u = json.loads(usage_cache.read_text(encoding="utf-8")) if usage_cache.exists() else {}
        return json.loads(tx_cache.read_text(encoding="utf-8")), True, cached_u

    b64 = base64.b64encode(wav_path.read_bytes()).decode("utf-8")
    res = call_interactions_rest(
        {
            "model": DEFAULT_TRANSCRIBE_MODEL,
            "input": [{"type": "audio", "data": b64, "mime_type": "audio/wav"}],
            "generation_config": {
                "transcription_config": {
                    "mode": {"type": "verbatim", "timestamp_granularities": ["word"]},
                    "language_codes": ["en-US"],
                }
            },
            "store": False,
        },
        api_key=api_key,
        timeout_sec=90,
    )
    words: list[dict] = []
    for step in res.get("steps", []):
        if step.get("type") != "model_output":
            continue
        for item in step.get("content", []):
            for ann in item.get("annotations", []) or []:
                if ann.get("type") != "word_info":
                    continue
                txt = str(ann.get("text", "")).strip()
                if not txt:
                    continue
                s_sec = parse_offset_sec(ann.get("start_offset", 0.0))
                e_sec = parse_offset_sec(ann.get("end_offset", s_sec + 0.06))
                words.append(
                    {"text": txt, "startSec": round(s_sec, 4), "endSec": round(max(e_sec, s_sec + 0.05), 4)}
                )
    tx_cache.write_text(json.dumps(words, indent=2), encoding="utf-8")
    usage = res.get("usage", {})
    usage_cache.write_text(json.dumps(usage, indent=2), encoding="utf-8")
    return words, False, usage


def _norm_tok(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def align_words_to_scenes(
    scenes: list,
    tx_words: list[dict],
    total_dur_sec: float,
) -> tuple[list[dict], dict[str, list[dict]], int]:
    """
    Align transcribed word stream back to each scene cleanly using SequenceMatcher,
    returning (scenes_meta, words_by_scene_local, total_frames).
    """
    total_frames = max(90, int(math.ceil((total_dur_sec + TAIL_END_SEC) * FPS)))
    n_scenes = len(scenes)
    if not tx_words:
        # Proportional fallback by character count
        lens = [max(10, len(s.narration)) for s in scenes]
        tot_l = sum(lens)
        cur = 0
        scenes_meta = []
        for idx, sc in enumerate(scenes):
            df = (total_frames - cur) if idx == n_scenes - 1 else max(36, int(round(total_frames * lens[idx] / tot_l)))
            scenes_meta.append(
                {
                    "id": sc.id,
                    "type": sc.type,
                    "startFrame": cur,
                    "durationFrames": df,
                    "clipDurationSec": round(df / FPS, 3),
                    "calloutTriggerFrame": max(12, int(df * 0.35)) if sc.callout else None,
                }
            )
            cur += df
        return scenes_meta, {s.id: [] for s in scenes}, cur

    # Build expected token list with scene index tags
    exp_tokens: list[str] = []
    exp_scene_idx: list[int] = []
    scene_first_exp: list[int] = []
    for si, sc in enumerate(scenes):
        scene_first_exp.append(len(exp_tokens))
        toks = [_norm_tok(w) for w in sc.narration.split() if _norm_tok(w)]
        if not toks:
            toks = ["scene"]
        for tk in toks:
            exp_tokens.append(tk)
            exp_scene_idx.append(si)

    tx_tokens = [_norm_tok(w["text"]) for w in tx_words]
    sm = difflib.SequenceMatcher(None, exp_tokens, tx_tokens, autojunk=False)
    exp_to_tx: dict[int, int] = {}
    for block in sm.get_matching_blocks():
        for k in range(block.size):
            exp_to_tx[block.a + k] = block.b + k

    # Determine start word index in tx_words for each scene
    scene_tx_start = [0]
    for si in range(1, n_scenes):
        e_start = scene_first_exp[si]
        e_end = scene_first_exp[si + 1] if si + 1 < n_scenes else len(exp_tokens)
        matched = None
        for ei in range(e_start, e_end):
            if ei in exp_to_tx:
                matched = exp_to_tx[ei]
                break
        if matched is None:
            ratio = e_start / max(1, len(exp_tokens))
            matched = int(round(ratio * len(tx_words)))
        # Ensure strictly non-decreasing
        matched = max(scene_tx_start[-1] + 1, min(len(tx_words) - (n_scenes - si), matched))
        scene_tx_start.append(matched)

    # Convert scene word ranges into exact contiguous frame ranges
    scene_start_frames = [0]
    for si in range(1, n_scenes):
        wi = scene_tx_start[si]
        prev_w_end = tx_words[max(0, wi - 1)]["endSec"]
        cur_w_start = tx_words[wi]["startSec"]
        mid_sec = (prev_w_end + cur_w_start) / 2.0
        sf = int(round(mid_sec * FPS))
        sf = max(scene_start_frames[-1] + 30, min(total_frames - 30 * (n_scenes - si), sf))
        scene_start_frames.append(sf)

    scenes_meta: list[dict] = []
    words_by_scene: dict[str, list[dict]] = {}
    for si, sc in enumerate(scenes):
        sf = scene_start_frames[si]
        ef = scene_start_frames[si + 1] if si + 1 < n_scenes else total_frames
        df = max(30, ef - sf)
        w_start = scene_tx_start[si]
        w_end = scene_tx_start[si + 1] if si + 1 < n_scenes else len(tx_words)
        local_words = []
        s0_sec = sf / FPS
        for w in tx_words[w_start:w_end]:
            ls = max(0.0, w["startSec"] - s0_sec)
            le = max(ls + 0.05, w["endSec"] - s0_sec)
            local_words.append({"text": w["text"], "startSec": round(ls, 4), "endSec": round(le, 4)})
        words_by_scene[sc.id] = local_words

        callout_frame = None
        if sc.callout:
            kw = _norm_tok(sc.callout.trigger_keyword)
            for lw in local_words:
                tok = _norm_tok(lw["text"])
                if kw and (kw == tok or kw in tok):
                    # Pop 3 frames early so the shortcut/callout lands right as the speaker says it
                    callout_frame = max(4, min(df - 22, int(round(lw["startSec"] * FPS)) - 3))
                    break
            if callout_frame is None:
                callout_frame = max(10, int(df * 0.28))

        # Word-locked progressive trigger frames for checklist items & stepper steps
        item_triggers: list[int] = []
        sub_items = (
            sc.checklist_data.items
            if getattr(sc, "checklist_data", None)
            else (sc.stepper_data.steps if getattr(sc, "stepper_data", None) else [])
        )
        if sub_items:
            n_sub = len(sub_items)
            prev_f = 0
            for idx_sub, item in enumerate(sub_items):
                kw = _norm_tok(getattr(item, "trigger_keyword", "") or "")
                found_f = None
                if kw:
                    for lw in local_words:
                        tok = _norm_tok(lw["text"])
                        if kw == tok or kw in tok:
                            cand = max(2, min(df - 14, int(round(lw["startSec"] * FPS)) - 2))
                            if cand >= prev_f:
                                found_f = cand
                                break
                if found_f is None:
                    # Smooth progressive spacing across the first 68% of the scene
                    found_f = 4 if idx_sub == 0 else min(df - 14, max(prev_f + 10, int(round((idx_sub / max(1, n_sub)) * df * 0.68))))
                item_triggers.append(found_f)
                prev_f = found_f

        scenes_meta.append(
            {
                "id": sc.id,
                "type": sc.type,
                "startFrame": sf,
                "durationFrames": df,
                "clipDurationSec": round(df / FPS, 3),
                "calloutTriggerFrame": callout_frame,
                "itemTriggerFrames": item_triggers,
            }
        )

    return scenes_meta, words_by_scene, total_frames


def build_caption_chunks(
    scenes_meta: list[dict],
    words_by_scene: dict[str, list[dict]],
    max_words: int = 3,
    max_chars: int = 20,
) -> list[dict]:
    chunks: list[dict] = []
    for sm in scenes_meta:
        sid = sm["id"]
        s0 = sm["startFrame"]
        s_end = s0 + sm["durationFrames"] - 1
        fwords = []
        prev_ef = s0 - 1
        for w in words_by_scene.get(sid, []):
            txt = w["text"].strip().rstrip(",;:")
            if not txt:
                continue
            sf = max(s0, prev_ef + 1, min(s_end - 1, s0 + int(round(w["startSec"] * FPS))))
            ef = max(sf + 1, min(s_end, s0 + int(round(w["endSec"] * FPS))))
            prev_ef = ef
            fwords.append({"text": txt, "startFrame": sf, "endFrame": ef})

        groups: list[list[dict]] = []
        buf: list[dict] = []
        chars = 0
        for fw in fwords:
            t = fw["text"]
            next_c = chars + (1 if buf else 0) + len(t)
            if buf and (len(buf) >= max_words or next_c > max_chars):
                groups.append(buf)
                buf = []
                chars = 0
            buf.append(fw)
            chars += (1 if len(buf) > 1 else 0) + len(t)
            if re.search(r"[.?!]$", t):
                groups.append(buf)
                buf = []
                chars = 0
        if buf:
            groups.append(buf)

        for gi, g in enumerate(groups):
            cf0 = g[0]["startFrame"]
            last_ef = g[-1]["endFrame"]
            if gi < len(groups) - 1:
                cf1 = max(cf0, min(s_end, groups[gi + 1][0]["startFrame"] - 1, last_ef + 8))
            else:
                cf1 = min(s_end, last_ef + 8)
            chunks.append({"sceneId": sid, "startFrame": cf0, "endFrame": cf1, "words": g})
    return chunks


# --- Procedural Stereo 48 kHz SFX ---
def _add_stereo(buf: np.ndarray, sig: np.ndarray, start_s: float, pan: float = 0.0) -> None:
    idx = int(round(start_s * SAMPLE_RATE))
    if idx < 0 or idx >= buf.shape[0]:
        return
    n = min(buf.shape[0] - idx, sig.shape[0])
    if n <= 0:
        return
    ang = (pan + 1.0) * (np.pi / 4.0)
    buf[idx : idx + n, 0] += sig[:n] * np.cos(ang)
    buf[idx : idx + n, 1] += sig[:n] * np.sin(ang)


def _pop(f0: float = 520.0, f1: float = 1150.0, gain: float = 0.30) -> np.ndarray:
    n = int(round(0.075 * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    f = f0 + (f1 - f0) * (1.0 - np.exp(-t * 48.0))
    return np.sin(2.0 * np.pi * np.cumsum(f) / SAMPLE_RATE) * np.exp(-t * 44.0) * (1.0 - np.exp(-t * 2600.0)) * gain


def _whoosh(gain: float = 0.36) -> np.ndarray:
    n = int(round(0.16 * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    noise = np.random.default_rng(77).standard_normal(n)
    w = np.convolve(noise, np.ones(12) / 12.0, mode="same") * np.sin(np.pi * t / 0.16) ** 1.3 * 0.48
    sub = np.sin(2.0 * np.pi * np.cumsum(210.0 * np.exp(-t * 24.0) + 58.0) / SAMPLE_RATE) * np.exp(-t * 34.0) * 0.62
    return (w + sub) * gain


def _impact(gain: float = 0.48) -> np.ndarray:
    n = int(round(0.20 * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    snap = np.random.default_rng(19).standard_normal(n) * np.exp(-t * 90.0) * 0.45
    sub = np.sin(2.0 * np.pi * np.cumsum(240.0 * np.exp(-t * 26.0) + 52.0) / SAMPLE_RATE) * np.exp(-t * 22.0) * 0.85
    return (snap + sub) * gain


def build_sfx_track(scenes_meta: list[dict], total_frames: int, intensity: str, out_path: Path) -> None:
    scale = {"subtle": 0.55, "punchy": 0.90, "arcade": 1.15}.get(intensity, 0.85)
    buf = np.zeros((int(round((total_frames / FPS) * SAMPLE_RATE)), 2), dtype=np.float64)

    for idx, sm in enumerate(scenes_meta):
        sf_start = sm["startFrame"]
        if idx == 0:
            _add_stereo(buf, _impact(0.45 * scale), 2 / FPS, 0.0)
        else:
            _add_stereo(buf, _whoosh(0.38 * scale), max(0.0, (sf_start - 2) / FPS), 0.0)
            if sm["type"] == "stat_split":
                _add_stereo(buf, _impact(0.42 * scale), (sf_start + 5) / FPS, 0.0)
            else:
                _add_stereo(buf, _pop(540.0, 1180.0, 0.28 * scale), (sf_start + 4) / FPS, 0.0)
        if sm.get("calloutTriggerFrame") is not None:
            _add_stereo(buf, _pop(620.0, 1340.0, 0.30 * scale), (sf_start + sm["calloutTriggerFrame"]) / FPS, 0.14)
        for sub_idx, tf in enumerate(sm.get("itemTriggerFrames") or []):
            if sub_idx > 0:
                _add_stereo(buf, _pop(580.0 + sub_idx * 90.0, 1220.0 + sub_idx * 100.0, 0.22 * scale), (sf_start + tf) / FPS, 0.0)

    peak = float(np.max(np.abs(buf)))
    if peak > 1e-8:
        target_db = -11.5 if intensity == "subtle" else -9.5
        buf *= (10.0 ** (target_db / 20.0)) / peak
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), buf.astype(np.float32), SAMPLE_RATE, subtype="PCM_16")


def build_audio_and_timings(
    storyboard: StoryboardJSON,
    job_dir: Path,
    workers: int = 3,
    force: bool = False,
    cached_audio_sig: str | None = None,
    tts_provider: str = "auto",
) -> dict:
    """
    Single-call TTS + exact word alignment + procedural SFX.
    tts_provider='auto' tries Gemini TTS first and falls back cleanly to free edge-tts
    if Gemini TTS hits RPM/RPD/ZERO_QUOTA (while still stopping on billing/spend caps).
    """
    voice = storyboard.audio.voice_name
    tempo = storyboard.audio.voice_tempo
    style = storyboard.audio.voice_style
    usage_records: list[dict] = []

    if cached_audio_sig and (AUDIO_CACHE_DIR / f"{cached_audio_sig}.wav").exists() and (AUDIO_CACHE_DIR / f"{cached_audio_sig}_words.json").exists():
        sig = cached_audio_sig
        wav_cached = AUDIO_CACHE_DIR / f"{sig}.wav"
        dur_sec = probe_duration(wav_cached)
        tts_usage_p = AUDIO_CACHE_DIR / f"{sig}_tts_usage.json"
        tts_usage = json.loads(tts_usage_p.read_text(encoding="utf-8")) if tts_usage_p.exists() else {}
        tx_words = json.loads((AUDIO_CACHE_DIR / f"{sig}_words.json").read_text(encoding="utf-8"))
        tx_usage_p = AUDIO_CACHE_DIR / f"{sig}_tx_usage.json"
        tx_usage = json.loads(tx_usage_p.read_text(encoding="utf-8")) if tx_usage_p.exists() else {}
        usage_records.append(summarize_usage("tts", DEFAULT_TTS_MODEL, tts_usage, cached=True))
        usage_records.append(summarize_usage("transcribe", DEFAULT_TRANSCRIBE_MODEL, tx_usage, cached=True))
        print(f"  [audio] TTS [CACHE:{sig}] full_reel ({dur_sec:.2f}s, 0 API calls)", flush=True)
        print(f"  [audio] TX  [CACHE:{sig}] full_reel ({len(tx_words)} words, 0 API calls)", flush=True)
    else:
        full_script = "\n".join(sc.narration.strip() for sc in storyboard.scenes)
        edge_words: list[dict] = []
        used_edge = False

        if tts_provider == "edge":
            wav_cached, sig, dur_sec, tts_hit, edge_words, edge_voice = tts_full_script_edge(
                full_text=full_script, voice=voice, tempo=tempo, force=force
            )
            used_edge = True
            usage_records.append(summarize_usage("tts_backup", f"edge-tts:{edge_voice}", {}, cached=True))
            print(f"  [audio] TTS {'[CACHE]' if tts_hit else '[EDGE] '} {edge_voice} ({dur_sec:.2f}s, $0)", flush=True)
        else:
            api_key = get_api_key()
            try:
                wav_cached, sig, dur_sec, tts_hit, tts_usage = tts_full_script(
                    api_key=api_key,
                    full_text=full_script,
                    style=style,
                    voice=voice,
                    tempo=tempo,
                    force=force,
                )
                usage_records.append(summarize_usage("tts", DEFAULT_TTS_MODEL, tts_usage, cached=tts_hit))
                print(f"  [audio] TTS {'[CACHE]' if tts_hit else '[NEW]  '} full_reel ({dur_sec:.2f}s, 1 API call)", flush=True)
            except RateLimitExceededError as rl:
                if tts_provider == "gemini" or rl.reason_type in ("CREDIT_OR_BILLING", "DAILY_SPEND_CAP"):
                    raise
                edge_voice = EDGE_VOICE_MAP.get(voice, "en-US-AndrewMultilingualNeural")
                print(
                    f"  [audio] Gemini TTS paused ({rl.reason_type}, retry after {rl.retry_at_str}) "
                    f"-> switching to free backup voice (edge-tts: {edge_voice})",
                    flush=True,
                )
                wav_cached, sig, dur_sec, tts_hit, edge_words, edge_voice = tts_full_script_edge(
                    full_text=full_script, voice=voice, tempo=tempo, force=force
                )
                used_edge = True
                usage_records.append(summarize_usage("tts_backup", f"edge-tts:{edge_voice}", {}, cached=True))
                print(f"  [audio] TTS {'[CACHE]' if tts_hit else '[EDGE] '} {edge_voice} ({dur_sec:.2f}s, $0)", flush=True)

        # Prefer exact Gemini word transcription (1 call), with automatic fallback to edge-tts WordBoundary timings
        try:
            api_key = get_api_key()
            tx_words, tx_hit, tx_usage = transcribe_full_audio(
                api_key=api_key, wav_path=wav_cached, wav_sig=sig, force=force
            )
            usage_records.append(summarize_usage("transcribe", DEFAULT_TRANSCRIBE_MODEL, tx_usage, cached=tx_hit))
            print(f"  [audio] TX  {'[CACHE]' if tx_hit else '[NEW]  '} full_reel ({len(tx_words)} words, 1 API call)", flush=True)
        except RateLimitExceededError as rl:
            if rl.reason_type in ("CREDIT_OR_BILLING", "DAILY_SPEND_CAP") or not (used_edge and edge_words):
                raise
            print(
                f"  [audio] Gemini Transcribe paused ({rl.reason_type}, retry after {rl.retry_at_str}) "
                f"-> using edge-tts WordBoundary timings ($0)",
                flush=True,
            )
            tx_words = edge_words
            (AUDIO_CACHE_DIR / f"{sig}_words.json").write_text(json.dumps(tx_words, indent=2), encoding="utf-8")
            usage_records.append(summarize_usage("transcribe_backup", "edge-tts:WordBoundary", {}, cached=True))

    scenes_meta, words_by_scene, total_frames = align_words_to_scenes(storyboard.scenes, tx_words, dur_sec)
    chunks = build_caption_chunks(
        scenes_meta,
        words_by_scene,
        max_words=storyboard.caption_style.max_words_per_chunk,
    )

    audio_dir = job_dir / "audio"
    voice_wav = audio_dir / "full_voice.wav"
    sfx_wav = audio_dir / "full_sfx.wav"
    pad_wav_to_frames(wav_cached, voice_wav, total_frames)
    build_sfx_track(scenes_meta, total_frames, storyboard.audio.sfx_intensity, sfx_wav)

    return {
        "fps": FPS,
        "totalFrames": total_frames,
        "totalDurationSec": round(total_frames / FPS, 3),
        "scenes": scenes_meta,
        "captionChunks": chunks,
        "voiceWav": str(voice_wav),
        "sfxWav": str(sfx_wav),
        "usageRecords": usage_records,
    }


def mix_final_video(
    silent_mp4: Path,
    voice_wav: Path,
    sfx_wav: Path,
    out_mp4: Path,
    music_path: Path | None = None,
) -> Path:
    """Instant FFmpeg mux (-c:v copy) with -14 LUFS loudness norm, 48 kHz stereo AAC, and optional music ducking."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if music_path and music_path.exists():
        fc = (
            "[1:a]aformat=channel_layouts=stereo,aresample=48000,asplit=2[v_main][v_sc];"
            "[2:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.85[sfx];"
            "[3:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.18[mus];"
            "[mus][v_sc]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=250[mus_duck];"
            "[v_main][sfx][mus_duck]amix=inputs=3:duration=first:normalize=0,"
            "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(silent_mp4),
            "-i", str(voice_wav),
            "-i", str(sfx_wav),
            "-stream_loop", "-1", "-i", str(music_path),
            "-filter_complex", fc,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ]
    else:
        fc = (
            "[1:a]aformat=channel_layouts=stereo,aresample=48000[v];"
            "[2:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.88[s];"
            "[v][s]amix=inputs=2:duration=first:normalize=0,"
            "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(silent_mp4),
            "-i", str(voice_wav),
            "-i", str(sfx_wav),
            "-filter_complex", fc,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ]
    subprocess.run(cmd, check=True)
    return out_mp4
