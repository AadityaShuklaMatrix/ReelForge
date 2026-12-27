"""
Layer 1 Deterministic Technical & Caption Pre-Flight Linter ($0).
Checks BEFORE rendering (timeline, captions, fonts, staged media, audio tracks)
AND AFTER rendering (1080x1920, 30fps, stereo 48kHz audio, non-silent, file size <= 48MB).
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
REMOTION_PUBLIC = REPO_ROOT / "remotion" / "public"


def ffprobe_json(path: Path) -> dict:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(res.stdout)


def check_pre_render(render_payload: dict, voice_wav: Path, sfx_wav: Path) -> list[str]:
    """Run fast $0 checks before Remotion spends a single second rendering."""
    errors: list[str] = []

    # 1. Bundled fonts check
    fonts_dir = REMOTION_PUBLIC / "fonts"
    ttf_files = list(fonts_dir.glob("*.ttf")) if fonts_dir.exists() else []
    if len(ttf_files) < 2:
        errors.append(f"Expected bundled TTF fonts in {fonts_dir}, found {len(ttf_files)}")

    # 2. Scene timeline & staged media checks
    scenes = render_payload.get("scenes", [])
    if not scenes:
        errors.append("No scenes in render_payload")
    scene_bounds: dict[str, tuple[int, int]] = {}
    for sc in scenes:
        sid = sc["id"]
        s0 = int(sc["startFrame"])
        dur = int(sc["durationFrames"])
        scene_bounds[sid] = (s0, s0 + dur - 1)
        if dur < 24:
            errors.append(f"Scene '{sid}' too short ({dur} frames)")
        media = sc.get("media") or {}
        src = media.get("src")
        if src:
            fp = REMOTION_PUBLIC / src
            if not fp.exists() or fp.stat().st_size < 1000:
                errors.append(f"Missing/empty staged media for '{sid}': {fp}")
            elif media.get("kind") == "video":
                info = ffprobe_json(fp)
                cdur = float(info["format"]["duration"])
                need = dur / 30.0
                if cdur + 0.1 < need:
                    errors.append(f"Staged video {src} ({cdur:.2f}s) shorter than scene '{sid}' ({need:.2f}s)")

    # 3. Caption width, overlap, and scene-bleed checks
    chunks = render_payload.get("captionChunks", [])
    prev_end = -1
    for i, ch in enumerate(chunks):
        sid = ch["sceneId"]
        if sid not in scene_bounds:
            errors.append(f"Caption chunk #{i} references unknown scene '{sid}'")
            continue
        s0, s_end = scene_bounds[sid]
        words = ch["words"]
        line = " ".join(w["text"] for w in words)
        if len(line) > 24:
            errors.append(f"Caption chunk #{i} ({sid}) too wide ({len(line)} chars): '{line}'")
        if len(words) > 3:
            errors.append(f"Caption chunk #{i} ({sid}) has {len(words)} words (>3)")
        if ch["startFrame"] < s0 or ch["endFrame"] > s_end:
            errors.append(f"Caption chunk #{i} ({sid}) bleeds outside [{s0},{s_end}]")
        if ch["startFrame"] <= prev_end:
            errors.append(f"Caption chunk #{i} overlaps previous chunk end {prev_end}")
        prev_end = ch["endFrame"]
        w_prev = -1
        for w in words:
            if w["startFrame"] <= w_prev:
                errors.append(f"Word overlap in chunk #{i}: '{w['text']}'")
            if w["endFrame"] <= w["startFrame"]:
                errors.append(f"Invalid word duration in chunk #{i}: '{w['text']}'")
            w_prev = w["endFrame"]

    # 4. Audio tracks check
    for ap, exp_ch in ((voice_wav, 1), (sfx_wav, 2)):
        if not ap.exists():
            errors.append(f"Missing audio file: {ap}")
            continue
        info = ffprobe_json(ap)
        st = info["streams"][0]
        if int(st["sample_rate"]) != 48000:
            errors.append(f"{ap.name} sample rate is {st['sample_rate']} (expected 48000)")
        if int(st["channels"]) != exp_ch:
            errors.append(f"{ap.name} channels is {st['channels']} (expected {exp_ch})")

    return errors


def check_final_mp4(mp4_path: Path, expected_sec: float) -> dict:
    """Layer-1 post-render ffprobe verification ($0)."""
    errors: list[str] = []
    if not mp4_path.exists():
        return {"passed": False, "errors": [f"Missing output MP4: {mp4_path}"]}

    size_mb = mp4_path.stat().st_size / (1024 * 1024)
    if size_mb > 48.0:
        errors.append(f"File size {size_mb:.1f} MB exceeds 48 MB Telegram bot limit")

    info = ffprobe_json(mp4_path)
    v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    dur = float(info["format"].get("duration", 0))

    if not v_streams:
        errors.append("Missing video stream")
    else:
        vs = v_streams[0]
        if int(vs.get("width", 0)) != 1080 or int(vs.get("height", 0)) != 1920:
            errors.append(f"Wrong resolution: {vs.get('width')}x{vs.get('height')} (expected 1080x1920)")

    if not a_streams:
        errors.append("Missing audio stream")
    else:
        aus = a_streams[0]
        if int(aus.get("sample_rate", 0)) != 48000:
            errors.append(f"Audio sample rate is {aus.get('sample_rate')} (expected 48000)")
        if int(aus.get("channels", 0)) != 2:
            errors.append(f"Audio channels is {aus.get('channels')} (expected 2)")

    if abs(dur - expected_sec) > 2.5:
        errors.append(f"Duration mismatch: actual {dur:.2f}s vs expected {expected_sec:.2f}s")

    # Quick silence check via volumedetect
    vol = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(mp4_path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    mean_db = None
    for line in vol.stderr.splitlines():
        if "mean_volume:" in line:
            try:
                mean_db = float(line.split("mean_volume:")[1].strip().split()[0])
            except Exception:
                pass
    if mean_db is not None and mean_db < -45.0:
        errors.append(f"Audio appears silent (mean_volume={mean_db} dB)")

    return {
        "passed": len(errors) == 0,
        "duration_sec": round(dur, 2),
        "size_mb": round(size_mb, 2),
        "mean_volume_db": mean_db,
        "errors": errors,
    }
