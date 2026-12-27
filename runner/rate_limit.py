"""
Fail-Fast Rate Limit, Quota & Spend Guard for ReelForge.
Tracks per-provider cooldowns and request windows in work/cache/rate_limits.json so ReelForge:
  1. Never retries blindly in an infinite/long sleep loop when a rate or credit limit hits.
  2. Stops immediately with the exact provider, limit type (RPM/TPM/RPD/Credit/Hourly),
     and exact local reset timestamp.
  3. Refuses to fire new requests to a rate-limited provider until the cooldown window
     has genuinely passed.

Documented API limits enforced:
  - Gemini API: Parses HTTP 429/402/403 JSON `google.rpc.QuotaFailure` (`quotaId`) and
    `google.rpc.RetryInfo` (`retryDelay`) plus `Retry-After` header. Daily RPD resets at
    midnight Pacific Time (America/Los_Angeles). Optional daily USD spend safety cap.
  - Pixabay API: Official 100 requests / 60 seconds (enforced locally at 95/60s + reads
    `X-RateLimit-Remaining` and `X-RateLimit-Reset` response headers).
  - Coverr API: Official Free tier 50 requests / hour (enforced locally at 48/3600s + reads
    `X-RateLimit-*` / `Retry-After` headers).
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = REPO_ROOT / "work" / "cache" / "rate_limits.json"
LAST_STOP_PATH = REPO_ROOT / "work" / "last_rate_limit.json"

_LOCK = threading.Lock()

# Proactive local rolling-window limits (slightly below official ceilings for safety margin)
PROACTIVE_WINDOWS: dict[str, tuple[int, int, str]] = {
    "pixabay": (95, 60, "Pixabay API limit (100 requests / 60 seconds)"),
    "coverr": (48, 3600, "Coverr Free API limit (50 requests / hour)"),
}

DEFAULT_DAILY_USD_CAP = 2.00


class RateLimitExceededError(RuntimeError):
    """Raised immediately when an API rate limit, daily quota, or credit cap is reached."""

    def __init__(
        self,
        provider: str,
        bucket: str,
        reason_type: str,
        reason_message: str,
        blocked_until_epoch: float,
        quota_id: str = "",
    ) -> None:
        self.provider = provider
        self.bucket = bucket
        self.reason_type = reason_type
        self.reason_message = reason_message
        self.blocked_until_epoch = blocked_until_epoch
        self.quota_id = quota_id
        self.wait_seconds = max(1, int(round(blocked_until_epoch - time.time())))
        self.retry_at_str = format_local_time(blocked_until_epoch)
        super().__init__(self.format_banner())

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "bucket": self.bucket,
            "reason_type": self.reason_type,
            "reason_message": self.reason_message,
            "quota_id": self.quota_id,
            "blocked_until_epoch": round(self.blocked_until_epoch, 2),
            "retry_at": self.retry_at_str,
            "wait_seconds": max(0, int(round(self.blocked_until_epoch - time.time()))),
        }

    def format_banner(self) -> str:
        rem = max(0, int(round(self.blocked_until_epoch - time.time())))
        lines = [
            "",
            "=" * 64,
            "[STOPPED — RATE / CREDIT LIMIT REACHED]",
            f"  Provider:    {self.bucket}",
            f"  Reason:      {self.reason_type} — {self.reason_message}",
        ]
        if self.quota_id:
            lines.append(f"  Quota ID:    {self.quota_id}")
        lines.extend(
            [
                f"  Retry after: {self.retry_at_str} (in {format_duration(rem)})",
                "  Action:      Stopped immediately (no blind waiting). Re-run after the cooldown passes.",
                "=" * 64,
            ]
        )
        return "\n".join(lines)


def format_duration(seconds: int | float) -> str:
    sec = max(0, int(round(seconds)))
    if sec < 60:
        return f"{sec}s"
    mins, s = divmod(sec, 60)
    if mins < 60:
        return f"{mins}m {s}s" if s else f"{mins}m"
    hrs, m = divmod(mins, 60)
    return f"{hrs}h {m}m" if m else f"{hrs}h"


def format_local_time(epoch: float) -> str:
    dt = datetime.fromtimestamp(epoch).astimezone()
    return dt.strftime("%Y-%m-%d %H:%M:%S %Z")


def next_midnight_pacific_epoch(now_epoch: float | None = None) -> float:
    """Gemini daily quotas (RPD) reset at midnight Pacific Time (America/Los_Angeles)."""
    now_ts = now_epoch if now_epoch is not None else time.time()
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo("America/Los_Angeles")
        now_pt = datetime.fromtimestamp(now_ts, tz=tz)
        next_mid = (now_pt + timedelta(days=1)).replace(hour=0, minute=1, second=0, microsecond=0)
        return next_mid.timestamp()
    except Exception:
        # Windows fallback if tzdata is not installed: conservative PST (UTC-8)
        tz = timezone(timedelta(hours=-8))
        now_pt = datetime.fromtimestamp(now_ts, tz=tz)
        next_mid = (now_pt + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
        return next_mid.timestamp()


def _load_state(state_path: Path = STATE_PATH) -> dict[str, Any]:
    if not state_path.exists():
        return {"cooldowns": {}, "request_log": {}, "daily_spend_usd": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("cooldowns", {})
            data.setdefault("request_log", {})
            data.setdefault("daily_spend_usd", {})
            return data
    except Exception:
        pass
    return {"cooldowns": {}, "request_log": {}, "daily_spend_usd": {}}


def _save_state(state: dict[str, Any], state_path: Path = STATE_PATH) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_path.with_suffix(f".tmp.{os.getpid()}.{threading.get_ident()}")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(state_path)


def _get_daily_usd_cap() -> float:
    raw = os.environ.get("REELFORGE_DAILY_USD_CAP", "").strip()
    if not raw:
        return DEFAULT_DAILY_USD_CAP
    try:
        return max(0.0, float(raw))
    except ValueError:
        return DEFAULT_DAILY_USD_CAP


def _set_cooldown_unlocked(
    state: dict[str, Any],
    provider: str,
    bucket: str,
    reason_type: str,
    reason_message: str,
    blocked_until_epoch: float,
    quota_id: str = "",
) -> RateLimitExceededError:
    entry = {
        "provider": provider,
        "bucket": bucket,
        "reason_type": reason_type,
        "reason_message": reason_message,
        "quota_id": quota_id,
        "blocked_until_epoch": round(blocked_until_epoch, 2),
        "retry_at": format_local_time(blocked_until_epoch),
        "recorded_at": format_local_time(time.time()),
    }
    state["cooldowns"][bucket] = entry
    return RateLimitExceededError(
        provider=provider,
        bucket=bucket,
        reason_type=reason_type,
        reason_message=reason_message,
        blocked_until_epoch=blocked_until_epoch,
        quota_id=quota_id,
    )


def check_before_request(
    bucket: str,
    provider: str,
    state_path: Path = STATE_PATH,
    now_epoch: float | None = None,
) -> None:
    """
    Fail immediately BEFORE hitting the network if:
      1. A recorded cooldown for this provider/model has not expired yet.
      2. A proactive rolling request-rate window (Pixabay/Coverr) is full.
      3. The optional daily Gemini USD safety cap has been reached.
    """
    now = now_epoch if now_epoch is not None else time.time()
    with _LOCK:
        state = _load_state(state_path)
        changed = False

        # 1. Active cooldown check
        cd = state["cooldowns"].get(bucket)
        if cd:
            until = float(cd.get("blocked_until_epoch", 0))
            if now < until:
                raise RateLimitExceededError(
                    provider=cd.get("provider", provider),
                    bucket=bucket,
                    reason_type=cd.get("reason_type", "RATE_LIMIT"),
                    reason_message=cd.get("reason_message", "Cooldown still active from previous rate limit."),
                    blocked_until_epoch=until,
                    quota_id=cd.get("quota_id", ""),
                )
            # Cooldown has passed -> clear it cleanly!
            del state["cooldowns"][bucket]
            changed = True

        # 2. Proactive rolling window guard (e.g. Pixabay 95/60s, Coverr 48/hr)
        if bucket in PROACTIVE_WINDOWS:
            max_reqs, window_sec, desc = PROACTIVE_WINDOWS[bucket]
            recent = [t for t in state["request_log"].get(bucket, []) if now - float(t) < window_sec]
            if len(recent) != len(state["request_log"].get(bucket, [])):
                state["request_log"][bucket] = recent
                changed = True
            if len(recent) >= max_reqs:
                oldest = float(min(recent))
                until = oldest + window_sec + 2.0
                err = _set_cooldown_unlocked(
                    state,
                    provider=provider,
                    bucket=bucket,
                    reason_type="HOURLY_LIMIT" if window_sec >= 3600 else "RPM",
                    reason_message=f"Local safety ceiling hit ({len(recent)}/{max_reqs}) for {desc}.",
                    blocked_until_epoch=until,
                )
                _save_state(state, state_path)
                raise err

        # 3. Daily Gemini spend safety cap
        if provider == "gemini":
            cap = _get_daily_usd_cap()
            if cap > 0:
                today_key = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
                spent = float(state["daily_spend_usd"].get(today_key, 0.0))
                if spent >= cap:
                    next_utc = (
                        datetime.fromtimestamp(now, tz=timezone.utc) + timedelta(days=1)
                    ).replace(hour=0, minute=0, second=5, microsecond=0)
                    err = _set_cooldown_unlocked(
                        state,
                        provider="gemini",
                        bucket=bucket,
                        reason_type="DAILY_SPEND_CAP",
                        reason_message=(
                            f"Estimated daily Gemini spend (${spent:.4f}) reached safety cap (${cap:.2f}). "
                            "Raise REELFORGE_DAILY_USD_CAP in .env if intended."
                        ),
                        blocked_until_epoch=next_utc.timestamp(),
                    )
                    _save_state(state, state_path)
                    raise err

        if changed:
            _save_state(state, state_path)


def record_request(bucket: str, window_sec: int = 3600, state_path: Path = STATE_PATH) -> None:
    now = time.time()
    with _LOCK:
        state = _load_state(state_path)
        log = [t for t in state["request_log"].get(bucket, []) if now - float(t) < window_sec]
        log.append(round(now, 3))
        state["request_log"][bucket] = log[-250:]
        _save_state(state, state_path)


def record_gemini_spend(usd: float, state_path: Path = STATE_PATH) -> None:
    if usd <= 0:
        return
    today_key = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")
    with _LOCK:
        state = _load_state(state_path)
        prev = float(state["daily_spend_usd"].get(today_key, 0.0))
        state["daily_spend_usd"][today_key] = round(prev + usd, 6)
        # Keep only the latest 14 days
        keys = sorted(state["daily_spend_usd"].keys())
        for old_k in keys[:-14]:
            del state["daily_spend_usd"][old_k]
        _save_state(state, state_path)


def _header_get(headers: Any, name: str) -> str:
    if not headers:
        return ""
    try:
        val = headers.get(name)
        if val is not None:
            return str(val).strip()
        for k, v in headers.items():
            if str(k).lower() == name.lower():
                return str(v).strip()
    except Exception:
        pass
    return ""


def _parse_delay_seconds(raw: str) -> float | None:
    if not raw:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*s?\b", str(raw).strip(), re.I)
    if m:
        return float(m.group(1))
    return None


def record_stock_headers(
    bucket: str,
    provider: str,
    headers: Any,
    default_window_sec: float = 65.0,
    state_path: Path = STATE_PATH,
) -> None:
    """Read X-RateLimit-Remaining / X-RateLimit-Reset after a Pixabay/Coverr response."""
    rem_raw = _header_get(headers, "X-RateLimit-Remaining")
    reset_raw = _header_get(headers, "X-RateLimit-Reset")
    if not rem_raw:
        return
    try:
        rem = int(float(rem_raw))
    except ValueError:
        return
    if rem <= 1:
        wait_s = _parse_delay_seconds(reset_raw) or default_window_sec
        # Some APIs return Unix epoch in X-RateLimit-Reset instead of delta seconds
        if wait_s > 1_600_000_000:
            until = wait_s + 2.0
        else:
            until = time.time() + max(5.0, wait_s) + 2.0
        with _LOCK:
            state = _load_state(state_path)
            _set_cooldown_unlocked(
                state,
                provider=provider,
                bucket=bucket,
                reason_type="HOURLY_LIMIT" if default_window_sec >= 3600 else "RPM",
                reason_message=f"Provider reported X-RateLimit-Remaining={rem}; pausing until reset.",
                blocked_until_epoch=until,
            )
            _save_state(state, state_path)


def record_http_rate_limit(
    bucket: str,
    provider: str,
    headers: Any,
    body_text: str = "",
    default_wait_sec: float = 65.0,
    state_path: Path = STATE_PATH,
) -> RateLimitExceededError:
    """Record a 429 from Pixabay/Coverr and return a structured RateLimitExceededError."""
    retry_after = _header_get(headers, "Retry-After") or _header_get(headers, "X-RateLimit-Reset")
    wait_s = _parse_delay_seconds(retry_after) or default_wait_sec
    if wait_s > 1_600_000_000:
        until = wait_s + 2.0
    else:
        until = time.time() + max(10.0, wait_s) + 2.0
    reason_type = "HOURLY_LIMIT" if wait_s >= 1800 else "RPM"
    snippet = (body_text or "").strip()[:140]
    msg = f"HTTP 429 from {provider}" + (f" ({snippet})" if snippet else "")
    with _LOCK:
        state = _load_state(state_path)
        err = _set_cooldown_unlocked(
            state,
            provider=provider,
            bucket=bucket,
            reason_type=reason_type,
            reason_message=msg,
            blocked_until_epoch=until,
        )
        _save_state(state, state_path)
        return err


def classify_and_record_gemini_error(
    model: str,
    status_code: int,
    headers: Any,
    body_text: str,
    state_path: Path = STATE_PATH,
    now_epoch: float | None = None,
) -> RateLimitExceededError | None:
    """
    Inspect a Gemini API HTTP error. If it is a rate limit (429), credit/billing cap (402/403),
    or quota exhaustion, persist the exact cooldown and return RateLimitExceededError.
    Returns None for non-quota errors (e.g., 400 bad request, 503 transient overload).
    """
    now = now_epoch if now_epoch is not None else time.time()
    body_low = (body_text or "").lower()

    is_billing_403 = status_code == 403 and any(
        k in body_low for k in ("billing", "quota", "credit", "budget", "spend", "payment")
    )
    if status_code not in (429, 402) and not is_billing_403:
        return None

    # Parse structured JSON error payload if present
    message = ""
    quota_id = ""
    quota_metric = ""
    quota_value = ""
    retry_delay_sec: float | None = None

    try:
        parsed = json.loads(body_text)
        err_obj = parsed.get("error") if isinstance(parsed, dict) else None
        if isinstance(err_obj, dict):
            message = str(err_obj.get("message") or "").strip()
            for det in err_obj.get("details") or []:
                if not isinstance(det, dict):
                    continue
                dtype = str(det.get("@type") or "")
                if "QuotaFailure" in dtype:
                    for v in det.get("violations") or []:
                        if isinstance(v, dict):
                            quota_id = str(v.get("quotaId") or quota_id)
                            quota_metric = str(v.get("quotaMetric") or quota_metric)
                            quota_value = str(v.get("quotaValue") or quota_value)
                elif "RetryInfo" in dtype and det.get("retryDelay"):
                    retry_delay_sec = _parse_delay_seconds(str(det.get("retryDelay")))
    except Exception:
        pass

    if retry_delay_sec is None:
        hdr_retry = _header_get(headers, "Retry-After")
        if hdr_retry:
            retry_delay_sec = _parse_delay_seconds(hdr_retry)
    if retry_delay_sec is None:
        m = re.search(r"retry\s+in\s+(\d+(?:\.\d+)?)\s*s", body_text or "", re.I)
        if m:
            retry_delay_sec = float(m.group(1))

    combined = f"{quota_id} {quota_metric} {message} {body_text}".lower()

    # Classify exact root cause & exact reset timestamp
    if "limit: 0" in combined or quota_value == "0":
        reason_type = "ZERO_QUOTA"
        reason_msg = (
            f"Model '{model}' has 0 quota on your current Gemini tier (enable billing or switch model)."
        )
        until = now + 3600.0
    elif status_code == 402 or any(k in combined for k in ("billing", "credit", "budget", "spend", "payment")):
        reason_type = "CREDIT_OR_BILLING"
        reason_msg = message[:220] or f"Gemini billing/credit/spend limit reached for '{model}'."
        until = now + (retry_delay_sec + 5.0 if retry_delay_sec else 3600.0)
    elif any(k in combined for k in ("perday", "per_day", "daily", "rpd")) or (
        retry_delay_sec is not None and retry_delay_sec >= 1800
    ):
        reason_type = "RPD"
        reason_msg = (
            f"Daily request quota (RPD) reached for '{model}'. Resets at midnight Pacific Time."
        )
        until = (now + retry_delay_sec + 3.0) if (retry_delay_sec and retry_delay_sec >= 1800) else next_midnight_pacific_epoch(now)
    elif any(k in combined for k in ("token", "tpm")):
        reason_type = "TPM"
        wait_s = (retry_delay_sec + 3.0) if retry_delay_sec else 65.0
        reason_msg = f"Tokens-per-minute (TPM) limit reached for '{model}'."
        until = now + wait_s
    else:
        reason_type = "RPM"
        wait_s = (retry_delay_sec + 3.0) if retry_delay_sec else 65.0
        reason_msg = f"Requests-per-minute (RPM) limit reached for '{model}'."
        until = now + wait_s

    bucket = f"gemini:{model}"
    with _LOCK:
        state = _load_state(state_path)
        err = _set_cooldown_unlocked(
            state,
            provider="gemini",
            bucket=bucket,
            reason_type=reason_type,
            reason_message=reason_msg,
            blocked_until_epoch=until,
            quota_id=quota_id,
        )
        _save_state(state, state_path)
        return err


def write_last_stop_file(err: RateLimitExceededError, path: Path = LAST_STOP_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(err.to_dict(), indent=2), encoding="utf-8")


def get_status_report(state_path: Path = STATE_PATH) -> dict[str, Any]:
    now = time.time()
    today_key = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
    with _LOCK:
        state = _load_state(state_path)
        active: dict[str, Any] = {}
        expired: list[str] = []
        for bucket, cd in list(state["cooldowns"].items()):
            until = float(cd.get("blocked_until_epoch", 0))
            if now < until:
                active[bucket] = {
                    **cd,
                    "wait_seconds": int(round(until - now)),
                    "wait_human": format_duration(until - now),
                }
            else:
                expired.append(bucket)
        for b in expired:
            del state["cooldowns"][b]
        if expired:
            _save_state(state, state_path)

        windows = {}
        for bucket, (max_r, win_s, _) in PROACTIVE_WINDOWS.items():
            recent = [t for t in state["request_log"].get(bucket, []) if now - float(t) < win_s]
            windows[bucket] = {"used": len(recent), "cap": max_r, "window_sec": win_s}

        return {
            "active_cooldowns": active,
            "stock_windows": windows,
            "today_utc": today_key,
            "today_gemini_est_usd": float(state["daily_spend_usd"].get(today_key, 0.0)),
            "daily_usd_cap": _get_daily_usd_cap(),
        }


def format_status_report(state_path: Path = STATE_PATH) -> str:
    rep = get_status_report(state_path)
    lines = [
        "================ REELFORGE RATE-LIMIT & SPEND STATUS ================",
        f"  Gemini Est. Spend ({rep['today_utc']} UTC): ${rep['today_gemini_est_usd']:.4f} / ${rep['daily_usd_cap']:.2f} daily safety cap",
    ]
    for b, w in rep["stock_windows"].items():
        unit = "min" if w["window_sec"] == 60 else "hr"
        lines.append(f"  {b.capitalize():8s} window: {w['used']}/{w['cap']} requests in last 1 {unit}")
    if not rep["active_cooldowns"]:
        lines.append("  Active Cooldowns: NONE — all providers ready!")
    else:
        lines.append("  Active Cooldowns:")
        for b, cd in rep["active_cooldowns"].items():
            lines.append(
                f"    - {b}: {cd['reason_type']} | retry after {cd['retry_at']} (in {cd['wait_human']})"
            )
            lines.append(f"      Reason: {cd['reason_message']}")
    lines.append("=====================================================================")
    return "\n".join(lines)
