"""
Milestone 1B (Part 2) — Parallel Media Acquisition & Pre-Baking.
Handles all 4 media sources cleanly:
  - user_clip: pre-baked short-GOP (-g 15) 1080x1920 clip + tiny blurred backdrop
  - stock_video: free Pexels vertical video search + pre-baked short-GOP clip
  - ai_image: Gemini Nano Banana 2 Lite (9:16) with SHA-256 cache + tiny blurred backdrop
  - motion_graphic: zero external assets needed
Pre-bakes blurred backdrops in FFmpeg so Remotion never runs slow live CSS blur!
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from runner.gemini_client import DEFAULT_IMAGE_MODEL, generate_ai_image, load_env_value
from runner.models import SceneSpec, StoryboardJSON

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / "work" / "cache"
REMOTION_PUBLIC_MEDIA = REPO_ROOT / "remotion" / "public" / "media"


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


def prebake_video_clip(src: Path, dst: Path, blur_dst: Path | None, target_sec: float, framed: bool) -> None:
    """Transcode clip to short-GOP (-g 15) H.264 for fast Remotion seeking + optional tiny blurred backdrop."""
    dur = max(0.5, probe_duration(src))
    loop_args = ["-stream_loop", "-1"] if dur < target_sec + 0.5 else []
    scale_vf = (
        "scale=960:640:force_original_aspect_ratio=increase,crop=960:640,fps=30,format=yuv420p"
        if framed
        else "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p"
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            *loop_args, "-i", str(src),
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
                *loop_args, "-i", str(src),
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


def fetch_pexels_video(query: str, api_key: str) -> Path | None:
    """Download and cache a vertical HD stock video from Pexels."""
    q_clean = query.strip()[:60] or "abstract technology"
    cache_dir = CACHE_DIR / "pexels"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached = cache_dir / f"{sha16(q_clean)}.mp4"
    if cached.exists() and cached.stat().st_size > 20_000:
        return cached

    url = (
        "https://api.pexels.com/videos/search?"
        + urllib.parse.urlencode({"query": q_clean, "orientation": "portrait", "per_page": 5})
    )
    req = urllib.request.Request(url, headers={"Authorization": api_key, "User-Agent": "ReelForge/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"  [media] Pexels lookup failed for '{q_clean}': {e}", flush=True)
        return None

    for vid in data.get("videos", []):
        files = sorted(
            vid.get("video_files", []),
            key=lambda f: abs((f.get("height") or 0) - 1280),
        )
        for vf in files:
            link = vf.get("link")
            if link and vf.get("file_type") == "video/mp4":
                try:
                    dl_req = urllib.request.Request(link, headers={"User-Agent": "ReelForge/1.0"})
                    with urllib.request.urlopen(dl_req, timeout=45) as dl_resp:
                        cached.write_bytes(dl_resp.read())
                    return cached
                except Exception as e:
                    print(f"  [media] Pexels download failed: {e}", flush=True)
                    continue
    return None


def prepare_scene_media(
    scene: SceneSpec,
    job_id: str,
    target_sec: float,
    user_clips_by_name: dict[str, Path],
    pexels_key: str,
    stage_dir: Path,
) -> tuple[str, dict]:
    framed = scene.type == "framed_showcase"
    rel_prefix = f"media/{job_id}"

    # 1. User-uploaded raw video clip
    if scene.media_source == "user_clip":
        src = user_clips_by_name.get(scene.media_query or "")
        if src is None and user_clips_by_name:
            src = next(iter(user_clips_by_name.values()))
        if src and src.exists():
            dst = stage_dir / f"{scene.id}.mp4"
            blur_dst = (stage_dir / f"{scene.id}_blur.mp4") if framed else None
            prebake_video_clip(src, dst, blur_dst, target_sec=target_sec, framed=framed)
            return scene.id, {
                "kind": "video",
                "src": f"{rel_prefix}/{dst.name}",
                "blurSrc": f"{rel_prefix}/{blur_dst.name}" if blur_dst else None,
            }

    # 2. Free Pexels stock video
    if scene.media_source == "stock_video" and pexels_key:
        raw = fetch_pexels_video(scene.media_query or scene.headline, pexels_key)
        if raw and raw.exists():
            dst = stage_dir / f"{scene.id}.mp4"
            blur_dst = (stage_dir / f"{scene.id}_blur.mp4") if framed else None
            prebake_video_clip(raw, dst, blur_dst, target_sec=target_sec, framed=framed)
            return scene.id, {
                "kind": "video",
                "src": f"{rel_prefix}/{dst.name}",
                "blurSrc": f"{rel_prefix}/{blur_dst.name}" if blur_dst else None,
            }

    # 3. Capped AI hero image (cached by prompt hash; falls back cleanly on Free Tier limit: 0)
    if scene.media_source == "ai_image":
        prompt = (
            scene.media_query
            or f"Vertical 9:16 dramatic editorial visual representing {scene.headline}, high contrast, no text, no watermark."
        )
        img_cache = CACHE_DIR / "ai_images" / f"{sha16(DEFAULT_IMAGE_MODEL + '|' + prompt)}.png"
        ok = img_cache.exists() and img_cache.stat().st_size > 10_000
        if ok:
            print(f"  [media] AI image [CACHE] for '{scene.id}'", flush=True)
        else:
            try:
                print(f"  [media] Generating AI hero image for '{scene.id}'...", flush=True)
                generate_ai_image(prompt=prompt, out_path=img_cache, aspect_ratio="9:16")
                ok = True
            except Exception as e:
                print(f"  [media] AI image unavailable for '{scene.id}' ({str(e)[:120]}); falling back cleanly.", flush=True)
                ok = False
        if ok:
            dst = stage_dir / f"{scene.id}.png"
            shutil.copy2(img_cache, dst)
            blur_rel = None
            if framed:
                blur_dst = stage_dir / f"{scene.id}_blur.jpg"
                make_blurred_image(dst, blur_dst)
                blur_rel = f"{rel_prefix}/{blur_dst.name}"
            return scene.id, {
                "kind": "image",
                "src": f"{rel_prefix}/{dst.name}",
                "blurSrc": blur_rel,
            }
        # Fallback to Pexels stock if configured, else clean motion_graphic
        if pexels_key:
            raw = fetch_pexels_video(scene.headline, pexels_key)
            if raw and raw.exists():
                dst = stage_dir / f"{scene.id}.mp4"
                blur_dst = (stage_dir / f"{scene.id}_blur.mp4") if framed else None
                prebake_video_clip(raw, dst, blur_dst, target_sec=target_sec, framed=framed)
                return scene.id, {
                    "kind": "video",
                    "src": f"{rel_prefix}/{dst.name}",
                    "blurSrc": f"{rel_prefix}/{blur_dst.name}" if blur_dst else None,
                }

    # 4. Pure motion graphic (0 external media)
    return scene.id, {"kind": "none", "src": None, "blurSrc": None}


def prepare_all_media(
    storyboard: StoryboardJSON,
    scene_durations: dict[str, float],
    user_clips: list[Path] | None = None,
    workers: int = 4,
) -> dict[str, dict]:
    """Prepare and stage all scene media into remotion/public/media/<job_id>/ in parallel."""
    stage_dir = REMOTION_PUBLIC_MEDIA / storyboard.job_id
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    clips_map = {p.name: p for p in (user_clips or []) if p.exists()}
    pexels_key = load_env_value("PEXELS_API_KEY")

    manifest: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [
            ex.submit(
                prepare_scene_media,
                sc,
                storyboard.job_id,
                scene_durations.get(sc.id, 6.0),
                clips_map,
                pexels_key,
                stage_dir,
            )
            for sc in storyboard.scenes
        ]
        for fut in as_completed(futs):
            sid, info = fut.result()
            manifest[sid] = info
            print(f"  [media] Ready {sid}: {info['kind']} ({info['src'] or 'motion_graphic'})", flush=True)

    return manifest
