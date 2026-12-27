"""
Reel / Short URL Downloader (yt-dlp wrapper).
Cleanly downloads an Instagram Reel or YouTube Short URL to a local MP4 for ReelForge's
Analyze & Remake pipelines (also used by Phase 2 GitHub Actions).
Supports optional IG_COOKIES_FILE env var for Instagram rate-limit resilience.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path

from runner.gemini_client import load_env_value

REPO_ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_CACHE_DIR = REPO_ROOT / "work" / "cache" / "downloads"


def _url_slug(url: str) -> str:
    m = re.search(r"/(?:reel|reels|shorts|p)/([A-Za-z0-9_-]{6,20})", url)
    if m:
        return re.sub(r"[^A-Za-z0-9_-]", "", m.group(1))
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()[:12]


def download_reel(url: str, out_dir: Path | None = None, force: bool = False) -> Path:
    """Download an Instagram Reel or YouTube Short URL to a local MP4 using yt-dlp."""
    target_dir = out_dir or DOWNLOAD_CACHE_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    slug = _url_slug(url)
    final_mp4 = target_dir / f"ref_{slug}.mp4"
    if not force and final_mp4.exists() and final_mp4.stat().st_size > 20_000:
        print(f"  [download] Using cached MP4 -> {final_mp4.name}", flush=True)
        return final_mp4

    out_tpl = str(target_dir / f"ref_{slug}.%(ext)s")
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--no-warnings",
        "--no-progress",
        "--merge-output-format", "mp4",
        "-o", out_tpl,
    ]
    cookies_file = load_env_value("IG_COOKIES_FILE") or os.environ.get("IG_COOKIES_FILE", "").strip()
    if cookies_file and Path(cookies_file).exists():
        cmd.extend(["--cookies", cookies_file])
    cmd.append(url)

    print(f"  [download] Downloading reference video ({slug}) via yt-dlp...", flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        err_msg = "\n".join(x.strip() for x in (proc.stderr, proc.stdout) if x and x.strip())
        raise RuntimeError(
            f"yt-dlp failed to download {url}:\n{err_msg[-900:]}\n"
            "Tip: If Instagram asks for login/rate-limits, set IG_COOKIES_FILE or pass a local --video MP4."
        )

    if final_mp4.exists() and final_mp4.stat().st_size > 10_000:
        print(f"  [download] Saved -> {final_mp4} ({final_mp4.stat().st_size / 1e6:.2f} MB)", flush=True)
        return final_mp4

    # Fallback: locate whatever extension yt-dlp produced and remux/convert to mp4
    matches = sorted(target_dir.glob(f"ref_{slug}.*"), key=lambda p: p.stat().st_size, reverse=True)
    if not matches:
        raise RuntimeError(f"yt-dlp reported success but no file found for {slug} in {target_dir}")
    src = matches[0]
    if src.suffix.lower() != ".mp4":
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-c", "copy", str(final_mp4)],
            check=True,
        )
        src.unlink(missing_ok=True)
        return final_mp4
    return src
