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

from pydantic import BaseModel, Field

from runner.download import download_reel
from runner.gemini_client import (
    DEFAULT_LLM_MODEL,
    delete_file_safe,
    generate_structured,
    upload_video_and_wait,
)
from runner.models import TemplateJSON

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPO_ROOT / "templates"
ANALYZE_META_DIR = REPO_ROOT / "work" / "cache" / "analyze_meta"


class AnalyzeBundle(BaseModel):
    template: TemplateJSON = Field(
        description="Reusable topic-agnostic TemplateJSON capturing ONLY style, pacing, visual layout, captions, and audio feel."
    )
    detected_topic: str = Field(
        description="Concise 1-sentence description of the specific topic/story covered in this reference video (saved ONLY in local metadata for blind remakes, never inside TemplateJSON)."
    )
    detected_key_points: list[str] = Field(
        default_factory=list,
        max_length=8,
        description="3-7 concrete facts, names, URLs, numbers, or steps mentioned in this reference video.",
    )

ANALYZE_SYSTEM_PROMPT = """You are an elite short-form video director and Reverse-Engineering analyst for Instagram Reels & YouTube Shorts.
Watch the reference vertical video carefully (both visuals and audio/speech pacing) and extract a COMPACT, REUSABLE TemplateJSON blueprint that lets us recreate the same style, hook psychology, cut pacing, visual skin, canvas mode, caption energy, and audio profile on ANY completely different topic.

CRITICAL RULES:
1. Extract the STYLE & STRUCTURE, NEVER the specific topic facts of the reference video.
2. Map the video's vibe cleanly to one of our 4 Remotion Theme Skins:
   - 'editorial': crisp editorial/case-study feel (works on BOTH warm cream grid-paper light palettes AND dark moody documentary palettes!)
   - 'bold_viral': high-contrast punchy creator style, saturated accents, big kinetic captions
   - 'comic_arcade': bright daylight comic panels, playful thick borders, pop stickers, fun energy
   - 'sleek_promo': clean modern Apple/SaaS dark or light aesthetic, floating browser/phone frames
3. Choose `visual_style.canvas_mode` carefully:
   - 'framed_paper': when the video stays on ONE unified light/grid-paper canvas and displays UI cards, screenshots, charts, social posts, checklists, and media inside neat rounded bordered cards!
   - 'full_bleed': when clips/images fill the entire 9:16 screen edge-to-edge.
4. Choose `caption_style.style`:
   - 'minimal_dark_pill': compact solid dark pill (`#1A1A1A`) with crisp small white text (ideal for clean editorial/founder case studies).
   - 'karaoke_pill' / 'box_pop' / 'bold_outline' / 'clean_minimal': for punchier creator captions.
5. Map each beat in `pacing.beat_outline` (6 to 12 snappy beats for fast editorial Reels!) to our LEGO scene primitives:
   - 'hook': opening 2-4s attention grabber (can include a live website card or metric!)
   - 'checklist': progressive stacking rows (e.g. 'An app | No', 'Clever | No' OR numbered takeaways '1. ...', '2. ...')
   - 'contrast_pivot': full-bleed jet-black pattern-interrupt question screen (e.g. 'So how does it *make money*?')
   - 'framed_showcase': crisp website/app screenshot or product card with real brand badge
   - 'social_post': authentic X/Twitter/LinkedIn post card with real logo, avatar, embedded screenshot, & reach banner
   - 'hacker_news': authentic Hacker News list card with real orange Y logo & highlighted row
   - 'youtube_proof': authentic YouTube showcase card with real red YouTube logo & real video thumbnails
   - 'stepper': progressive STEP 1 -> STEP 2 -> STEP 3 flow boxes
   - 'stat_split': animated Stripe-style rising revenue chart, stacked big-number blocks ('$500' + '3 hours'), or split comparison
   - 'media': B-roll/photo visual (framed inside a card if canvas_mode='framed_paper', or full-bleed otherwise)
   - 'search_cta': editorial CTA with live-typing rounded URL search bar
   - 'cta': closing punchline / follow & save card
6. Keep `id` short, lowercase snake_case (e.g. 'editorial_founder_case_study', 'bold_mythbust_listicle').
7. Preserve any user focus notes faithfully in `user_focus_notes` and let them guide your choices.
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
    tpl, target, usage, _meta = analyze_video_with_meta(
        video_path=video_path,
        notes=notes,
        template_id=template_id,
        out_path=out_path,
        model=model,
    )
    return tpl, target, usage


def analyze_video_with_meta(
    video_path: Path,
    notes: str = "",
    template_id: str | None = None,
    out_path: Path | None = None,
    model: str = DEFAULT_LLM_MODEL,
) -> tuple[TemplateJSON, Path, dict, dict]:
    if not video_path.exists():
        raise FileNotFoundError(f"Reference video not found: {video_path}")

    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmpdir:
        proxy_path = make_analysis_proxy(video_path, Path(tmpdir) / "proxy.mp4")
        client, uploaded = upload_video_and_wait(proxy_path)
    try:
        user_prompt = (
            "Analyze this reference Reel/Short and produce the AnalyzeBundle JSON.\n"
            "- Put ONLY the reusable, topic-agnostic style blueprint inside `template`.\n"
            "- Put the reference video's specific topic & concrete facts/URLs/numbers inside `detected_topic` and `detected_key_points`.\n"
            f"User focus notes: {notes.strip() if notes.strip() else '(none provided)'}\n"
            "Pay special attention to: first 2-3 seconds hook pattern, average cut rhythm, "
            "caption styling & placement, color palette, canvas mode, and vocal pacing/energy."
        )
        content = [
            {"type": "video", "uri": uploaded.uri, "mime_type": uploaded.mime_type or "video/mp4"},
            {"type": "text", "text": user_prompt},
        ]
        print(f"  [analyze] Running {model} structured analysis...", flush=True)
        bundle, usage = generate_structured(
            input_content=content,
            schema_cls=AnalyzeBundle,
            system_instruction=ANALYZE_SYSTEM_PROMPT,
            model=model,
            timeout_sec=75,
        )
    finally:
        delete_file_safe(client, uploaded.name)

    tpl = bundle.template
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

    meta = {
        "template_id": tpl.id,
        "source_video": str(video_path),
        "detected_topic": bundle.detected_topic,
        "detected_key_points": bundle.detected_key_points,
    }
    ANALYZE_META_DIR.mkdir(parents=True, exist_ok=True)
    (ANALYZE_META_DIR / f"{tpl.id}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    dt = time.time() - t0
    print(f"  [analyze] DONE in {dt:.1f}s -> {target}", flush=True)
    if usage:
        print(f"  [analyze] Token usage: {json.dumps(usage)}", flush=True)
    return tpl, target, usage, meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract a reusable TemplateJSON from a reference Reel MP4 or URL.")
    src_grp = parser.add_mutually_exclusive_group(required=True)
    src_grp.add_argument("--video", help="Path to local reference MP4")
    src_grp.add_argument("--url", help="Instagram Reel or YouTube Short URL to download & analyze")
    parser.add_argument("--notes", default="", help="Optional focus notes (e.g. 'learn hook, pacing, captions')")
    parser.add_argument("--id", default=None, help="Optional override for template id")
    parser.add_argument("--out", default=None, help="Optional explicit output path for TemplateJSON")
    parser.add_argument("--model", default=DEFAULT_LLM_MODEL, help=f"Gemini model (default: {DEFAULT_LLM_MODEL})")
    args = parser.parse_args()

    vid_path = download_reel(args.url) if args.url else Path(args.video).resolve()
    tpl, out_file, _ = analyze_video(
        video_path=vid_path,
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
