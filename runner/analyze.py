"""
Milestone 1A — Analyze Pipeline.
Uploads a reference Reel MP4 to Gemini once, extracts a compact reusable TemplateJSON
(~500-900 tokens) mapped onto our LEGO scene primitives, deletes the uploaded file,
and saves templates/<id>.json.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from runner.gemini_client import (
    DEFAULT_LLM_MODEL,
    delete_file_safe,
    generate_structured,
    upload_video_and_wait,
)
from runner.models import TemplateJSON

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPO_ROOT / "templates"

ANALYZE_SYSTEM_PROMPT = """You are an elite short-form video director and Reverse-Engineering analyst for Instagram Reels & YouTube Shorts.
Watch the reference vertical video carefully (both visuals and audio/speech pacing) and extract a COMPACT, REUSABLE TemplateJSON blueprint that lets us recreate the same style, hook psychology, cut pacing, visual skin, caption energy, and audio profile on ANY completely different topic.

CRITICAL RULES:
1. Extract the STYLE & STRUCTURE, NEVER the specific topic facts of the reference video.
2. Map the video's vibe cleanly to one of our 4 Remotion Theme Skins:
   - 'editorial': dark moody navy/slate, crisp news/documentary feel, clean bold typography
   - 'bold_viral': high-contrast punchy creator style, saturated accents, big kinetic captions
   - 'comic_arcade': bright daylight comic panels, playful thick borders, pop stickers, fun energy
   - 'sleek_promo': clean modern Apple/SaaS dark or light aesthetic, floating browser/phone frames
3. Map each beat in `pacing.beat_outline` to our 5 LEGO scene primitives:
   - 'hook': first 2-4s kinetic attention grabber
   - 'media': full-bleed B-roll, AI art, or user clip with dynamic zooms & word-locked callouts
   - 'framed_showcase': floating browser/phone/news/quote card over a sleek backdrop
   - 'stat_split': big animated metric pop OR before/after split comparison
   - 'cta': closing punchline / comment / follow prompt
4. Keep `id` short, lowercase snake_case (e.g. 'bold_mythbust_listicle', 'dark_tech_storyteller').
5. Preserve any user focus notes faithfully in `user_focus_notes` and let them guide your choices.
"""


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s[:40] or "custom_template"


def make_analysis_proxy(video_path: Path, out_mp4: Path) -> Path:
    """Shrink large reference MP4s to a crisp 480p proxy (~1-2 MB) for 10x faster upload & lower token cost."""
    size_mb = video_path.stat().st_size / (1024 * 1024)
    if size_mb <= 3.0:
        return video_path
    print(f"  [analyze] Making lightweight 480p analysis proxy ({size_mb:.1f} MB -> ~1.5 MB)...", flush=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(video_path),
            "-vf", "scale=480:-2,fps=10",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
            "-c:a", "aac", "-b:a", "64k", "-ac", "1",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    print(f"  [analyze] Proxy ready: {out_mp4.stat().st_size / (1024 * 1024):.2f} MB", flush=True)
    return out_mp4


def analyze_video(
    video_path: Path,
    notes: str = "",
    template_id: str | None = None,
    out_path: Path | None = None,
    model: str = DEFAULT_LLM_MODEL,
) -> tuple[TemplateJSON, Path, dict]:
    if not video_path.exists():
        raise FileNotFoundError(f"Reference video not found: {video_path}")

    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmpdir:
        proxy_path = make_analysis_proxy(video_path, Path(tmpdir) / "proxy.mp4")
        client, uploaded = upload_video_and_wait(proxy_path)
    try:
        user_prompt = (
            "Analyze this reference Reel/Short and produce the reusable TemplateJSON.\n"
            f"User focus notes: {notes.strip() if notes.strip() else '(none provided)'}\n"
            "Pay special attention to: first 2-3 seconds hook pattern, average cut rhythm, "
            "caption styling & placement, color palette, and vocal pacing/energy."
        )
        content = [
            {"type": "video", "uri": uploaded.uri, "mime_type": uploaded.mime_type or "video/mp4"},
            {"type": "text", "text": user_prompt},
        ]
        print(f"  [analyze] Running {model} structured analysis...", flush=True)
        tpl, usage = generate_structured(
            input_content=content,
            schema_cls=TemplateJSON,
            system_instruction=ANALYZE_SYSTEM_PROMPT,
            model=model,
            timeout_sec=60,
        )
    finally:
        delete_file_safe(client, uploaded.name)

    if template_id:
        tpl.id = slugify(template_id)
    else:
        tpl.id = slugify(tpl.id)
    if notes.strip():
        tpl.user_focus_notes = notes.strip()

    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    target = out_path or (TEMPLATES_DIR / f"{tpl.id}.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(tpl.model_dump_json(indent=2), encoding="utf-8")

    dt = time.time() - t0
    print(f"  [analyze] DONE in {dt:.1f}s -> {target}", flush=True)
    if usage:
        print(f"  [analyze] Token usage: {json.dumps(usage)}", flush=True)
    return tpl, target, usage


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract a reusable TemplateJSON from a reference Reel MP4.")
    parser.add_argument("--video", required=True, help="Path to local reference MP4")
    parser.add_argument("--notes", default="", help="Optional focus notes (e.g. 'learn hook, pacing, captions')")
    parser.add_argument("--id", default=None, help="Optional override for template id")
    parser.add_argument("--out", default=None, help="Optional explicit output path for TemplateJSON")
    parser.add_argument("--model", default=DEFAULT_LLM_MODEL, help=f"Gemini model (default: {DEFAULT_LLM_MODEL})")
    args = parser.parse_args()

    tpl, out_file, _ = analyze_video(
        video_path=Path(args.video).resolve(),
        notes=args.notes,
        template_id=args.id,
        out_path=Path(args.out).resolve() if args.out else None,
        model=args.model,
    )
    print("\n--- Extracted Template Summary ---")
    print(f"  ID:       {tpl.id}")
    print(f"  Name:     {tpl.name} ({tpl.category} / skin={tpl.skin})")
    print(f"  Summary:  {tpl.summary}")
    print(f"  Hook:     {tpl.hook_strategy.pattern} ({tpl.hook_strategy.duration_sec}s) — {tpl.hook_strategy.spoken_formula}")
    print(f"  Pacing:   {tpl.pacing.target_duration_sec}s total, {tpl.pacing.avg_cut_interval_sec}s avg cut, {len(tpl.pacing.beat_outline)} beats")
    print(f"  Captions: {tpl.caption_style.style} @ {tpl.caption_style.position} (highlight {tpl.caption_style.highlight_color})")
    print(f"  Voice:    {tpl.audio_profile.voice_name} @ {tpl.audio_profile.voice_tempo}x | music={tpl.audio_profile.music_mood}")
    print(f"  Saved:    {out_file}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
