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


class ShotObservation(BaseModel):
    time_range: str = Field(description="Approximate timestamp span, e.g. '0:00-0:04'.")
    subject_kind: str = Field(
        description="Free open-vocabulary label of what is shown: e.g. 'person_portrait', 'group_photo', 'article_cutout', 'website_ui', 'social_post', 'stock_ticker', 'progress_bar', 'cinematic_broll', 'text_title'."
    )
    layout_description: str = Field(
        description="Concise spatial layout seen on screen, e.g. 'big uppercase first/last name flanking centered portrait + white stamp below' or 'darkened article with lit headline strip'."
    )
    photo_treatment: str = Field(description="e.g. 'bw_to_color', 'bw', 'full_color', 'dimmed_bg', 'framed_card', 'none'.")
    typography_used: str = Field(description="e.g. 'heavy_condensed_allcaps + italic_serif', 'clean_sans_card', 'mono_kicker'.")
    entities_shown: list[str] = Field(
        default_factory=list,
        description="Specific named people, companies, articles, or websites visibly shown in this shot (saved ONLY in analyze_meta, never inside TemplateJSON).",
    )


class AnalyzeBundle(BaseModel):
    shot_log: list[ShotObservation] = Field(
        min_length=4,
        max_length=16,
        description="STEP 1 (Observe First, Open Vocabulary — NO checklist!): Chronological visual breakdown of the actual shots, layouts, photos, typography, and entities seen in the video.",
    )
    template: TemplateJSON = Field(
        description="STEP 2: Reusable topic-agnostic TemplateJSON compiled faithfully from shot_log (capturing VisualGrammar, pacing, scene primitives, captions, and audio feel without topic facts)."
    )
    missing_capabilities: list[str] = Field(
        default_factory=list,
        description="Honest list of any signature visual effects in shot_log that our current scene primitives cannot faithfully reproduce (empty if well-covered).",
    )
    detected_topic: str = Field(
        description="Concise 1-sentence description of the specific topic/story covered in this reference video (saved ONLY in local metadata for blind remakes, never inside TemplateJSON)."
    )
    detected_key_points: list[str] = Field(
        default_factory=list,
        max_length=10,
        description="4-9 concrete facts, named people, dates, quotes, headlines, URLs, or numbers mentioned in this reference video.",
    )

ANALYZE_SYSTEM_PROMPT = """You are an elite short-form video director and Reverse-Engineering analyst for Instagram Reels & YouTube Shorts.

Follow a STRICT 2-STEP PROCESS inside one JSON response so you NEVER force a video into the wrong mold:

STEP 1 — OBSERVE FIRST (`shot_log`, Open Vocabulary, NO Checklist):
Watch the video frame-by-frame and list 6-14 distinct visual shots chronologically. Describe HONESTLY what is on screen:
- Are REAL PEOPLE / PORTRAITS / GROUP PHOTOS shown? Do they flash from B&W to color? Are big names flanking the portrait?
- Are REAL NEWS ARTICLES shown with dimmed paragraphs and a bright highlighted headline?
- Are DATA BEATS shown as a monochrome scrolling stock ticker, a sleek minimal progress bar, a white SaaS line chart, or stacked boxes?
- What is the ACTUAL background surface? Pure jet black `#000000` cinema void, warm cream graph-paper with bordered cards, dark glass, or full-bleed footage?
- What is the ACTUAL typography? Heavy condensed ALL-CAPS + italic serif documentary type, clean Inter sans-serif, or chunky arcade display?
- Are there SEPARATE bottom subtitle pills, OR does the on-screen editorial text carry the words itself?

STEP 2 — COMPILE REUSABLE BLUEPRINT (`template` + `missing_capabilities`):
Compile `shot_log` faithfully into `TemplateJSON` (topic-agnostic! NO specific names/facts inside `template`):

A. Set the 4-Axis `visual_grammar` accurately from `shot_log`:
   - `surface_style`:
     * 'pure_black_cinema': jet-black `#000000` minimal documentary void (NO browser chrome, NO white SaaS cards, NO grid paper!)
     * 'warm_grid_paper': light cream graph-paper with neat bordered cards (Starter Story / case-study style)
     * 'dark_glass': sleek dark gradient cards
     * 'full_bleed_footage': edge-to-edge B-roll/clips
   - `typography_pairing`:
     * 'condensed_serif': ultra-condensed heavy ALL-CAPS display (`TIM COOK`, `OCT 2014`) + delicate italic serif quotes (`"Among the greatest gifts..."`)
     * 'editorial_sans': clean Inter sans-serif + serif accents
     * 'arcade_pop': chunky comic/creator display
   - `photo_treatment`: 'bw_to_color' | 'monochrome' | 'natural_color' | 'framed_card'
   - `caption_mode`:
     * 'none' or 'integrated_editorial' when the reference video has NO separate bottom subtitle pill box (cinematic/documentary reels where on-screen text/quotes carry the narrative!)
     * 'minimal_dark_pill' ONLY when the reference video genuinely uses a compact dark subtitle pill
     * 'karaoke_pill' for energetic creator captions

B. Match `visual_style.canvas_mode` & `caption_style.style` to `visual_grammar`:
   - For 'pure_black_cinema': set `canvas_mode='full_bleed'`, `bg_primary='#000000'`, `bg_secondary='#080808'`, `accent_color='#FFFFFF'`, and `caption_style.style='integrated_serif'` (or `'none'`). NEVER set `canvas_mode='framed_paper'` or `minimal_dark_pill` on a pure-black cinema documentary!
   - For 'warm_grid_paper': set `canvas_mode='framed_paper'`.

C. Map each beat in `pacing.beat_outline` (7 to 13 snappy beats) to the TRUE matching scene primitive:
   - Documentary / Biographical / Expose primitives:
     * 'portrait_flank': big uppercase words flanking a real person portrait (`TIM [photo] COOK`) + tiny mono kicker + crisp white stamp box (`GAY.`)
     * 'editorial_split': half-screen real person/event photo + giant condensed date/number (`OCT 2014`, `1`, `2007`, `HULK HOGAN`), italic serif pull-quote, OR repeating year timeline strip (`So Peter waits.`)
     * 'news_highlight': archival news article screenshot with dimmed body paragraphs and bright white illuminated headline strip
     * 'portrait_trio': 3-panel portrait lineup with mystery `[?]` card that flips to reveal the final person in color
     * 'stat_split': versatile data beat (monochrome scrolling ticker band `AAPL ▲ +2,000%`, minimal horizontal verdict bar `$140M`, animated revenue chart, OR stacked blocks — note which one in `visual_note`!)
   - SaaS / Product / Creator Case-Study primitives (ONLY use these if the reference video ACTUALLY shows them!):
     * 'framed_showcase': browser/app window screenshot
     * 'social_post': X/Twitter/LinkedIn post card
     * 'hacker_news': Hacker News front-page card
     * 'youtube_proof': YouTube thumbnail grid
     * 'checklist' / 'stepper' / 'search_cta'
   - Universal primitives:
     * 'hook': opening 2-4s attention grabber (archival B&W footage or website hero)
     * 'contrast_pivot': full-bleed pattern-interrupt question or chapter card
     * 'media': B-roll or archival group photo scene
     * 'cta': closing title slam or follow/save card

D. Populate `missing_capabilities` honestly if the reference video uses a signature visual element none of our primitives cover (e.g. '3d_map_zoom', 'hand_drawn_whiteboard').
E. Keep `id` short, lowercase snake_case and preserve `user_focus_notes`.
"""


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s[:40] or "custom_template"


def make_analysis_proxy(video_path: Path, out_mp4: Path) -> Path:
    """Shrink reference MP4s to a fast 420p @ 4fps proxy (~0.7-1.2 MB) — 2x faster upload & ~50% fewer video tokens."""
    size_mb = video_path.stat().st_size / (1024 * 1024)
    if size_mb <= 1.8:
        return video_path
    print(f"  [analyze] Making fast 420p@4fps analysis proxy ({size_mb:.1f} MB -> ~1 MB)...", flush=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(video_path),
            "-vf", "scale=420:-2,fps=4",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30",
            "-c:a", "aac", "-b:a", "48k", "-ac", "1",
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
        "shot_log": [s.model_dump() for s in bundle.shot_log],
        "missing_capabilities": bundle.missing_capabilities,
    }
    ANALYZE_META_DIR.mkdir(parents=True, exist_ok=True)
    (ANALYZE_META_DIR / f"{tpl.id}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    dt = time.time() - t0
    vg = tpl.visual_grammar
    print(
        f"  [analyze] DONE in {dt:.1f}s -> {target} "
        f"(shots={len(bundle.shot_log)}, surface={vg.surface_style}, type={vg.typography_pairing}, photo={vg.photo_treatment}, caps={vg.caption_mode})",
        flush=True,
    )
    if bundle.missing_capabilities:
        print(f"  [analyze] Missing capabilities flagged: {', '.join(bundle.missing_capabilities)}", flush=True)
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
