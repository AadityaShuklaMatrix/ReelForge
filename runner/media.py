"""
Milestone 1B (Part 2) — Parallel Media Acquisition & Pre-Baking.
Handles all 4 media sources cleanly WITHOUT relying on Pexels:
  - user_clip: smart non-overlapping timestamp slicing (-ss) when a long clip spans multiple
    scenes, or automatic fallback to fresh stock/motion media so short clips never loop twice!
  - stock_video: 4-tier free stock waterfall:
      1) Pixabay Videos API (optional free PIXABAY_API_KEY)
      2) Coverr Videos API  (optional free COVERR_API_KEY)
      3) Openverse API      (ZERO API key, commercial-use high-res images -> Ken Burns motion)
      4) Wikimedia Commons  (ZERO API key, real-world / tech photos -> Ken Burns motion)
  - ai_image: Gemini Nano Banana 2 Lite (9:16) with SHA-256 cache + graceful Free-Tier fallback
  - motion_graphic: zero external assets needed
Pre-bakes blurred backdrops in FFmpeg so Remotion never runs slow live CSS blur!
"""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

from runner.gemini_client import DEFAULT_IMAGE_MODEL, generate_ai_image, load_env_value, summarize_usage
from runner.models import SceneSpec, StoryboardJSON
from runner.proof import (
    capture_web_screenshot,
    fetch_brand_logo,
    fetch_entity_photo,
    fetch_hacker_news_proof,
    fetch_social_avatar,
    fetch_youtube_proof,
)
from runner.rate_limit import (
    RateLimitExceededError,
    check_before_request,
    record_http_rate_limit,
    record_request,
    record_stock_headers,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / "work" / "cache"
REMOTION_PUBLIC_MEDIA = REPO_ROOT / "remotion" / "public" / "media"
USER_AGENT = "ReelForge/1.0 (https://github.com/reelforge; open-source-video-tool)"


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


def prebake_video_clip(
    src: Path,
    dst: Path,
    blur_dst: Path | None,
    target_sec: float,
    framed: bool,
    start_sec: float = 0.0,
) -> None:
    """Transcode clip slice to short-GOP (-g 15) H.264 for fast Remotion seeking + optional tiny blurred backdrop."""
    dur = max(0.5, probe_duration(src))
    usable = max(0.5, dur - start_sec)
    need_loop = usable < target_sec + 0.5
    ss_args = ["-ss", f"{start_sec:.3f}"] if start_sec > 0.05 else []
    loop_args = ["-stream_loop", "-1"] if need_loop else []
    scale_vf = (
        "scale=960:640:force_original_aspect_ratio=increase,crop=960:640,fps=30,format=yuv420p"
        if framed
        else "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p"
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            *loop_args, *ss_args, "-i", str(src),
            "-t", f"{target_sec + 0.6:.3f}",
            "-an", "-vf", scale_vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-g", "15", "-movflags", "+faststart",
            str(dst),
        ],
        check=True,
    )
    if blur_dst is not None:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                *loop_args, *ss_args, "-i", str(src),
                "-t", f"{target_sec + 0.6:.3f}",
                "-an",
                "-vf", "scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=18,fps=30,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-g", "15",
                str(blur_dst),
            ],
            check=True,
        )


def make_blurred_image(src_img: Path, blur_dst: Path) -> None:
    blur_dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(src_img),
            "-vf", "scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=18",
            "-q:v", "4",
            str(blur_dst),
        ],
        check=True,
    )


def _download_valid_image(url: str, dst: Path) -> bool:
    """Download an image URL and verify it opens cleanly as RGB JPEG/PNG with decent resolution."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
        if len(raw) < 12_000:
            return False
        img = Image.open(io.BytesIO(raw))
        w, h = img.size
        if min(w, h) < 400:
            return False
        img = img.convert("RGB")
        # Resize very large photos down to <= 1600px on longest side for fast Remotion decoding
        if max(w, h) > 1600:
            img.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        dst.parent.mkdir(parents=True, exist_ok=True)
        img.save(dst, format="JPEG", quality=90)
        return True
    except Exception:
        return False


SEARCH_CACHE_TTL_SEC = 24 * 3600


def _load_search_cache(provider: str, q_clean: str) -> dict | None:
    p = CACHE_DIR / "search_cache" / f"{provider}_{sha16(q_clean.lower())}.json"
    if not p.exists():
        return None
    try:
        if time.time() - p.stat().st_mtime > SEARCH_CACHE_TTL_SEC:
            return None
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _save_search_cache(provider: str, q_clean: str, data: dict) -> None:
    p = CACHE_DIR / "search_cache" / f"{provider}_{sha16(q_clean.lower())}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data), encoding="utf-8")


def fetch_pixabay_video(query: str, api_key: str, used_urls: set[str], lock: threading.Lock) -> Path | None:
    """Tier 1: Free Pixabay Videos API (100 req/60s limit, 24h search cache + X-RateLimit header guard)."""
    q_clean = query.strip()[:60] or "abstract technology"
    cache_dir = CACHE_DIR / "stock_pixabay"
    cache_dir.mkdir(parents=True, exist_ok=True)

    data = _load_search_cache("pixabay", q_clean)
    if data is None:
        try:
            check_before_request(bucket="pixabay", provider="pixabay")
        except RateLimitExceededError as rl:
            print(
                f"  [rate-limit] Pixabay paused ({rl.reason_type}, retry after {rl.retry_at_str}) -> skipping Pixabay.",
                flush=True,
            )
            return None

        url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
            {"key": api_key, "q": q_clean, "per_page": 8, "safesearch": "true"}
        )
        record_request(bucket="pixabay", window_sec=65)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=18) as resp:
                record_stock_headers("pixabay", "pixabay", resp.headers, default_window_sec=65.0)
                data = json.loads(resp.read().decode("utf-8"))
            _save_search_cache("pixabay", q_clean, data)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                body = e.read().decode("utf-8", errors="replace")[:200]
                rl = record_http_rate_limit("pixabay", "pixabay", e.headers, body, default_wait_sec=65.0)
                print(
                    f"  [rate-limit] Pixabay 429 hit ({rl.reason_type}, retry after {rl.retry_at_str}) -> pausing Pixabay.",
                    flush=True,
                )
                return None
            print(f"  [media] Pixabay lookup failed for '{q_clean}': HTTP {e.code}", flush=True)
            return None
        except Exception as e:
            print(f"  [media] Pixabay lookup failed for '{q_clean}': {e}", flush=True)
            return None

    for hit in data.get("hits", []):
        vids = hit.get("videos", {})
        chosen = vids.get("medium") or vids.get("large") or vids.get("small")
        link = (chosen or {}).get("url")
        if not link:
            continue
        with lock:
            if link in used_urls:
                continue
            used_urls.add(link)
        cached = cache_dir / f"{sha16(link)}.mp4"
        if cached.exists() and cached.stat().st_size > 20_000:
            return cached
        try:
            dl_req = urllib.request.Request(link, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(dl_req, timeout=40) as dl_resp:
                cached.write_bytes(dl_resp.read())
            if cached.stat().st_size > 20_000:
                return cached
        except Exception as e:
            print(f"  [media] Pixabay download failed: {e}", flush=True)
            continue
    return None


def fetch_coverr_video(query: str, api_key: str, used_urls: set[str], lock: threading.Lock) -> Path | None:
    """Tier 2: Free Coverr Videos API (50 req/hr limit, 24h search cache + strict hourly guard)."""
    q_clean = query.strip()[:60] or "technology"
    cache_dir = CACHE_DIR / "stock_coverr"
    cache_dir.mkdir(parents=True, exist_ok=True)

    data = _load_search_cache("coverr", q_clean)
    if data is None:
        try:
            check_before_request(bucket="coverr", provider="coverr")
        except RateLimitExceededError as rl:
            print(
                f"  [rate-limit] Coverr paused ({rl.reason_type}, retry after {rl.retry_at_str}) -> skipping Coverr.",
                flush=True,
            )
            return None

        url = "https://api.coverr.co/videos?" + urllib.parse.urlencode(
            {"query": q_clean, "page_size": 6, "urls": "true", "api_key": api_key}
        )
        record_request(bucket="coverr", window_sec=3605)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=18) as resp:
                record_stock_headers("coverr", "coverr", resp.headers, default_window_sec=3600.0)
                data = json.loads(resp.read().decode("utf-8"))
            _save_search_cache("coverr", q_clean, data)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                body = e.read().decode("utf-8", errors="replace")[:200]
                rl = record_http_rate_limit("coverr", "coverr", e.headers, body, default_wait_sec=3600.0)
                print(
                    f"  [rate-limit] Coverr 429 hit ({rl.reason_type}, retry after {rl.retry_at_str}) -> pausing Coverr.",
                    flush=True,
                )
                return None
            print(f"  [media] Coverr lookup failed for '{q_clean}': HTTP {e.code}", flush=True)
            return None
        except Exception as e:
            print(f"  [media] Coverr lookup failed for '{q_clean}': {e}", flush=True)
            return None

    for hit in data.get("hits", []):
        urls = hit.get("urls") or {}
        link = urls.get("mp4_download") or urls.get("mp4")
        if not link:
            continue
        with lock:
            if link in used_urls:
                continue
            used_urls.add(link)
        cached = cache_dir / f"{sha16(link)}.mp4"
        if cached.exists() and cached.stat().st_size > 20_000:
            return cached
        try:
            dl_req = urllib.request.Request(link, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(dl_req, timeout=40) as dl_resp:
                cached.write_bytes(dl_resp.read())
            if cached.stat().st_size > 20_000:
                return cached
        except Exception:
            continue
    return None


def fetch_openverse_image(query: str, used_urls: set[str], lock: threading.Lock) -> Path | None:
    """Tier 3 (ZERO API KEY): Openverse openly licensed commercial-use high-res photos."""
    q_clean = query.strip()[:60] or "modern workspace"
    cache_dir = CACHE_DIR / "stock_openverse"
    cache_dir.mkdir(parents=True, exist_ok=True)

    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": q_clean, "license_type": "commercial", "page_size": 10}
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"  [media] Openverse lookup failed for '{q_clean}': {e}", flush=True)
        return None

    for item in data.get("results", []):
        img_url = item.get("url")
        if not img_url or not img_url.lower().startswith("http"):
            continue
        if (item.get("width") or 800) < 500 or (item.get("height") or 800) < 400:
            continue
        with lock:
            if img_url in used_urls:
                continue
            used_urls.add(img_url)
        cached = cache_dir / f"{sha16(img_url)}.jpg"
        if cached.exists() and cached.stat().st_size > 12_000:
            return cached
        if _download_valid_image(img_url, cached):
            return cached
    return None


def fetch_wikimedia_image(query: str, used_urls: set[str], lock: threading.Lock) -> Path | None:
    """Tier 4 (ZERO API KEY): Wikimedia Commons photo search fallback."""
    q_clean = query.strip()[:60] or "computer technology"
    cache_dir = CACHE_DIR / "stock_wikimedia"
    cache_dir.mkdir(parents=True, exist_ok=True)

    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrsearch": q_clean,
            "gsrlimit": "8",
            "prop": "imageinfo",
            "iiprop": "url|mime|size",
            "iiurlwidth": "1280",
            "format": "json",
        }
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"  [media] Wikimedia lookup failed for '{q_clean}': {e}", flush=True)
        return None

    pages = (data.get("query") or {}).get("pages") or {}
    for page in pages.values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime", "")).lower()
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        img_url = info.get("thumburl") or info.get("url")
        if not img_url:
            continue
        with lock:
            if img_url in used_urls:
                continue
            used_urls.add(img_url)
        cached = cache_dir / f"{sha16(img_url)}.jpg"
        if cached.exists() and cached.stat().st_size > 12_000:
            return cached
        if _download_valid_image(img_url, cached):
            return cached
    return None


def fetch_free_stock(
    query: str,
    pixabay_key: str,
    coverr_key: str,
    used_urls: set[str],
    lock: threading.Lock,
) -> tuple[str, Path] | None:
    """Try free stock video APIs first (if keyed), then keyless Openverse & Wikimedia photos."""
    if pixabay_key:
        vid = fetch_pixabay_video(query, pixabay_key, used_urls, lock)
        if vid:
            return "video", vid
    if coverr_key:
        vid = fetch_coverr_video(query, coverr_key, used_urls, lock)
        if vid:
            return "video", vid
    img = fetch_openverse_image(query, used_urls, lock)
    if img:
        return "image", img
    img = fetch_wikimedia_image(query, used_urls, lock)
    if img:
        return "image", img
    return None


def _stage_media_asset(
    kind: str,
    raw_path: Path,
    scene: SceneSpec,
    stage_dir: Path,
    rel_prefix: str,
    target_sec: float,
    framed: bool,
    start_sec: float = 0.0,
) -> dict:
    if kind == "video":
        dst = stage_dir / f"{scene.id}.mp4"
        blur_dst = (stage_dir / f"{scene.id}_blur.mp4") if framed else None
        prebake_video_clip(raw_path, dst, blur_dst, target_sec=target_sec, framed=framed, start_sec=start_sec)
        return {
            "kind": "video",
            "src": f"{rel_prefix}/{dst.name}",
            "blurSrc": f"{rel_prefix}/{blur_dst.name}" if blur_dst else None,
        }
    ext = raw_path.suffix.lower() if raw_path.suffix.lower() in (".png", ".jpg", ".jpeg") else ".jpg"
    dst = stage_dir / f"{scene.id}{ext}"
    shutil.copy2(raw_path, dst)
    blur_rel = None
    if framed:
        blur_dst = stage_dir / f"{scene.id}_blur.jpg"
        make_blurred_image(dst, blur_dst)
        blur_rel = f"{rel_prefix}/{blur_dst.name}"
    return {
        "kind": "image",
        "src": f"{rel_prefix}/{dst.name}",
        "blurSrc": blur_rel,
    }


BUILTIN_BRAND_ICONS = {
    "x", "twitter", "youtube", "hackernews", "hn", "stripe", "cursor", "github",
    "reddit", "openai", "anthropic", "google", "apple", "vercel", "producthunt",
    "instagram", "tiktok", "linkedin", "notion", "figma", "shopify", "discord", "telegram",
}


def _stage_file_copy(src: Path, stage_dir: Path, name_stem: str, rel_prefix: str) -> str | None:
    if not src or not src.exists():
        return None
    ext = src.suffix.lower() if src.suffix.lower() in (".png", ".jpg", ".jpeg", ".svg", ".webp") else ".jpg"
    dst = stage_dir / f"{name_stem}{ext}"
    shutil.copy2(src, dst)
    return f"{rel_prefix}/{dst.name}"


def prepare_scene_media(
    scene: SceneSpec,
    job_id: str,
    target_sec: float,
    user_clip_assignment: tuple[Path, float] | None,
    pixabay_key: str,
    coverr_key: str,
    used_urls: set[str],
    lock: threading.Lock,
    stage_dir: Path,
    canvas_mode: str = "full_bleed",
) -> tuple[str, dict, list[dict]]:
    framed = scene.type == "framed_showcase" and canvas_mode != "framed_paper"
    rel_prefix = f"media/{job_id}"
    usage_records: list[dict] = []
    proof_data: dict = {}

    # Optional dynamic brand/domain logo fetch (only if not covered by inline SVG pack)
    if scene.brand_icon:
        norm_brand = scene.brand_icon.lower().strip().replace(" ", "")
        if norm_brand not in BUILTIN_BRAND_ICONS:
            logo_p = fetch_brand_logo(scene.brand_icon)
            if logo_p:
                proof_data["brandLogoSrc"] = _stage_file_copy(logo_p, stage_dir, f"{scene.id}_logo", rel_prefix)

    # Smart Proof 0: Portrait Trio (fetch real photo for each of the 2-3 panels!)
    if scene.type == "portrait_trio" and scene.portrait_trio_data:
        panel_srcs: list[str | None] = []
        for idx, panel in enumerate(scene.portrait_trio_data.panels):
            ent_p = fetch_entity_photo(panel.photo_query or panel.name)
            staged = _stage_file_copy(ent_p, stage_dir, f"{scene.id}_trio_{idx}", rel_prefix) if ent_p else None
            panel_srcs.append(staged)
        proof_data["trioPhotos"] = panel_srcs
        return scene.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": proof_data}, usage_records

    # Smart Proof 0b: Real Person / Group / Entity Photo via Wikipedia/Wikimedia ($0, keyless!)
    if scene.media_source == "entity_photo":
        q = scene.media_query or scene.headline.replace("*", "")
        ent_p = fetch_entity_photo(q)
        if ent_p:
            info = _stage_media_asset("image", ent_p, scene, stage_dir, rel_prefix, target_sec, framed)
            if proof_data:
                info["proofData"] = proof_data
            return scene.id, info, usage_records
        print(f"  [media] Entity photo fallback for '{q}' -> trying free stock.", flush=True)
        found = fetch_free_stock(q, pixabay_key, coverr_key, used_urls, lock)
        if found:
            kind, raw = found
            info = _stage_media_asset(kind, raw, scene, stage_dir, rel_prefix, target_sec, framed)
            if proof_data:
                info["proofData"] = proof_data
            return scene.id, info, usage_records
        return scene.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": proof_data}, usage_records

    # Smart Proof 1: Social Post (real founder avatar + optional real embedded website screenshot)
    if scene.type == "social_post" and scene.social_data:
        sd = scene.social_data
        av_p = fetch_social_avatar(sd.handle, fallback_domain=sd.attach_url or "")
        if av_p:
            proof_data["avatarSrc"] = _stage_file_copy(av_p, stage_dir, f"{scene.id}_avatar", rel_prefix)
        if sd.attach_url:
            shot_p = capture_web_screenshot(sd.attach_url, width=1280, height=760)
            if shot_p:
                proof_data["attachSrc"] = _stage_file_copy(shot_p, stage_dir, f"{scene.id}_attach", rel_prefix)
        return scene.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": proof_data}, usage_records

    # Smart Proof 2: Real Hacker News Algolia proof
    if scene.type == "hacker_news" or scene.media_source == "hn_proof":
        hn = fetch_hacker_news_proof(scene.media_query or scene.headline.replace("*", ""))
        if hn:
            proof_data["hn"] = hn
        return scene.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": proof_data}, usage_records

    # Smart Proof 3: Real YouTube coverage thumbnails via yt-dlp
    if scene.type == "youtube_proof" or scene.media_source == "youtube_proof":
        yt = fetch_youtube_proof(scene.media_query or scene.headline.replace("*", ""), max_items=3)
        if yt and yt.get("items"):
            staged_items = []
            for idx, it in enumerate(yt["items"]):
                tp = Path(it["thumb_path"]) if it.get("thumb_path") else None
                staged_rel = _stage_file_copy(tp, stage_dir, f"{scene.id}_yt_{idx}", rel_prefix) if tp else None
                staged_items.append({
                    "title": it["title"],
                    "channel": it["channel"],
                    "views": it.get("views", 0),
                    "thumbSrc": staged_rel,
                })
            proof_data["youtube"] = staged_items
        return scene.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": proof_data}, usage_records

    # Smart Proof 4: Live headless Chromium website screenshot
    if scene.media_source == "web_screenshot" and scene.media_query:
        shot_p = capture_web_screenshot(scene.media_query, width=1280, height=840)
        if shot_p:
            info = _stage_media_asset("image", shot_p, scene, stage_dir, rel_prefix, target_sec, framed)
            if proof_data:
                info["proofData"] = proof_data
            return scene.id, info, usage_records
        print(f"  [media] Web screenshot fallback for '{scene.media_query}' -> motion_graphic.", flush=True)
        return scene.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": proof_data}, usage_records

    # 1. User-uploaded raw video clip (already sliced to non-overlapping timestamp if reused!)
    if scene.media_source == "user_clip" and user_clip_assignment is not None:
        src, start_sec = user_clip_assignment
        if src.exists():
            info = _stage_media_asset("video", src, scene, stage_dir, rel_prefix, target_sec, framed, start_sec=start_sec)
            if proof_data:
                info["proofData"] = proof_data
            return scene.id, info, usage_records

    # 2. Free Multi-Source Stock (Pixabay / Coverr / keyless Openverse / keyless Wikimedia)
    if scene.media_source == "stock_video":
        found = fetch_free_stock(scene.media_query or scene.headline.replace("*", ""), pixabay_key, coverr_key, used_urls, lock)
        if found:
            kind, raw = found
            info = _stage_media_asset(kind, raw, scene, stage_dir, rel_prefix, target_sec, framed)
            if proof_data:
                info["proofData"] = proof_data
            return scene.id, info, usage_records

    # 3. Capped AI hero image (cached by prompt hash; falls back to free stock then motion_graphic)
    if scene.media_source == "ai_image":
        prompt = (
            scene.media_query
            or f"Vertical 9:16 dramatic editorial visual representing {scene.headline}, high contrast, no text, no watermark."
        )
        img_cache = CACHE_DIR / "ai_images" / f"{sha16(DEFAULT_IMAGE_MODEL + '|' + prompt)}.png"
        ok = img_cache.exists() and img_cache.stat().st_size > 10_000
        if ok:
            print(f"  [media] AI image [CACHE] for '{scene.id}'", flush=True)
            usage_records.append(summarize_usage(f"ai_image:{scene.id}", DEFAULT_IMAGE_MODEL, {}, cached=True))
        else:
            try:
                print(f"  [media] Generating AI hero image for '{scene.id}'...", flush=True)
                _, usage = generate_ai_image(prompt=prompt, out_path=img_cache, aspect_ratio="9:16")
                usage_records.append(summarize_usage(f"ai_image:{scene.id}", DEFAULT_IMAGE_MODEL, usage, cached=False))
                ok = True
            except RateLimitExceededError as rl:
                if rl.reason_type in ("CREDIT_OR_BILLING", "DAILY_SPEND_CAP"):
                    raise
                print(
                    f"  [rate-limit] AI image skipped for '{scene.id}' ({rl.reason_type}, retry after {rl.retry_at_str}); using free stock.",
                    flush=True,
                )
                ok = False
            except Exception as e:
                print(f"  [media] AI image unavailable for '{scene.id}' ({str(e)[:120]}); trying free stock.", flush=True)
                ok = False
        if ok:
            info = _stage_media_asset("image", img_cache, scene, stage_dir, rel_prefix, target_sec, framed)
            if proof_data:
                info["proofData"] = proof_data
            return scene.id, info, usage_records

        found = fetch_free_stock(scene.headline.replace("*", ""), pixabay_key, coverr_key, used_urls, lock)
        if found:
            kind, raw = found
            info = _stage_media_asset(kind, raw, scene, stage_dir, rel_prefix, target_sec, framed)
            if proof_data:
                info["proofData"] = proof_data
            return scene.id, info, usage_records

    # 4. Pure motion graphic (0 external media)
    return scene.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": proof_data}, usage_records


def plan_user_clip_slices(
    storyboard: StoryboardJSON,
    scene_durations: dict[str, float],
    user_clips: list[Path],
) -> dict[str, tuple[Path, float] | None]:
    """
    Assign user clips WITHOUT repeating the same footage from 00:00:
    - If a clip is used across multiple scenes AND is long enough, slice non-overlapping offsets (-ss).
    - If a clip is too short to slice cleanly for a second scene, return None for the duplicate scene
      so it switches to fresh stock/motion media instead of looping the exact same 3 seconds!
    """
    clips_map = {p.name: p for p in user_clips if p.exists()}
    clip_durs = {p.name: probe_duration(p) for p in clips_map.values()}
    clip_cursors: dict[str, float] = {name: 0.0 for name in clips_map}
    assignments: dict[str, tuple[Path, float] | None] = {}

    for sc in storyboard.scenes:
        if sc.media_source != "user_clip" or not clips_map:
            assignments[sc.id] = None
            continue
        name = sc.media_query if sc.media_query in clips_map else next(iter(clips_map.keys()))
        dur = clip_durs[name]
        cursor = clip_cursors[name]
        need = max(2.5, scene_durations.get(sc.id, 4.5))
        if cursor == 0.0:
            assignments[sc.id] = (clips_map[name], 0.0)
            clip_cursors[name] = need + 0.5
        elif cursor + 2.5 <= dur:
            assignments[sc.id] = (clips_map[name], round(cursor, 2))
            clip_cursors[name] = cursor + need + 0.5
        else:
            # Too short to slice again without repeating the same frames -> let it fall back cleanly
            print(
                f"  [media] Skipping duplicate short clip '{name}' ({dur:.1f}s) on '{sc.id}' -> using fresh visual instead.",
                flush=True,
            )
            sc.media_source = "stock_video"
            if not sc.media_query or sc.media_query == name:
                sc.media_query = sc.headline
            assignments[sc.id] = None
    return assignments


def prepare_all_media(
    storyboard: StoryboardJSON,
    scene_durations: dict[str, float],
    user_clips: list[Path] | None = None,
    workers: int = 8,
) -> tuple[dict[str, dict], list[dict]]:
    """Prepare and stage all scene media into remotion/public/media/<job_id>/ in parallel."""
    stage_dir = REMOTION_PUBLIC_MEDIA / storyboard.job_id
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    pixabay_key = load_env_value("PIXABAY_API_KEY")
    coverr_key = load_env_value("COVERR_API_KEY")
    used_urls: set[str] = set()
    lock = threading.Lock()
    clip_slices = plan_user_clip_slices(storyboard, scene_durations, user_clips or [])

    manifest: dict[str, dict] = {}
    all_usage: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [
            ex.submit(
                prepare_scene_media,
                sc,
                storyboard.job_id,
                scene_durations.get(sc.id, 6.0),
                clip_slices.get(sc.id),
                pixabay_key,
                coverr_key,
                used_urls,
                lock,
                stage_dir,
                storyboard.canvas_mode,
            )
            for sc in storyboard.scenes
        ]
        for fut in as_completed(futs):
            sid, info, u_recs = fut.result()
            manifest[sid] = info
            all_usage.extend(u_recs)
            proof_tag = ""
            pd = info.get("proofData") or {}
            if pd.get("hn"):
                proof_tag = f" + HN({len(pd['hn'].get('items', []))} rows)"
            elif pd.get("youtube"):
                proof_tag = f" + YT({len(pd['youtube'])} thumbs)"
            elif pd.get("attachSrc") or pd.get("avatarSrc"):
                proof_tag = " + SocialProof"
            print(f"  [media] Ready {sid}: {info['kind']} ({info['src'] or 'motion_graphic'}){proof_tag}", flush=True)

    return manifest, all_usage
