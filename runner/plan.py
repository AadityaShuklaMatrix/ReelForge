"""
Milestone 1B (Part 1) — Storyboard Planner.
Turns a compact TemplateJSON (~600 tokens) + any brand-new topic (+ optional user clips)
into a strict StoryboardJSON mapped onto our 5 LEGO Remotion scene primitives.
Enforces the smart AI-image cap deterministically so per-video costs stay low.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

from runner.gemini_client import DEFAULT_LLM_MODEL, generate_structured, load_env_value
from runner.models import StoryboardJSON, TemplateJSON

PLAN_SYSTEM_PROMPT = """You are a viral short-form video writer and director for Instagram Reels & YouTube Shorts.
Given a compact TemplateJSON (style, hook pattern, pacing, skin, caption style, audio profile) and a NEW topic,
write a complete, high-retention StoryboardJSON mapped onto our 5 Remotion LEGO scene primitives:

SCENE PRIMITIVES:
1. 'hook' — First 2-4 seconds. Grab attention immediately using the template's hook_strategy. No slow intros!
2. 'media' — Full-bleed vertical visual (stock_video, ai_image, or user_clip) with dynamic motion & optional word-locked callout badge.
3. 'framed_showcase' — Floating browser window, phone mockup, news headline card, or quote card over a sleek backdrop. MUST set `frame_data`.
4. 'stat_split' — Big animated stat/metric pop (e.g. '$3.2T', '94%', '10X') OR Before/After split comparison. MUST set `stat_data`.
5. 'cta' — Short 2-4 second punchy closing thought + comment/follow prompt.

WRITING & VISUAL RULES:
- Plain, punchy, spoken everyday English (~150-175 WPM). Short sentences. Zero corporate fluff!
- Spell out numbers and symbols naturally in `narration` for clean TTS (e.g., "three trillion dollars", "ninety four percent", "ten times faster"), while keeping short punchy symbols in `headline` and `stat_data.big_value` (e.g., "$3T", "94%", "10X").
- Scene `id`s must be lowercase snake_case: start with 'hook', then 'scene_1', 'scene_2', ..., end with 'cta'.
- Keep `headline` <= 42 characters and `subtext` <= 32 characters so nothing ever clips on 9:16 screens.
- For `callout`: `trigger_keyword` MUST be a real single lowercase word that actually appears in that scene's `narration`.
- MEDIA SOURCE BUDGETING:
  - Prefer `motion_graphic` for 'hook', 'stat_split', and 'cta' (fast, crisp, $0).
  - Use `ai_image` ONLY for up to MAX_AI_IMAGES most visually dramatic hero scenes (write vivid vertical 9:16 editorial/cinematic prompts with NO text inside the image!).
  - Use `stock_video` (2-4 word concrete Pexels search query) or `motion_graphic` for other scenes.
  - If USER_CLIPS are provided, assign them to `user_clip` scenes using their exact filename in `media_query`.
- Keep total scene count between 4 and 7 scenes so total duration matches the template's target duration cleanly.
"""


def enforce_budget_and_consistency(
    sb: StoryboardJSON,
    max_ai_images: int,
    user_clips: list[Path],
    has_pexels: bool,
) -> StoryboardJSON:
    """Deterministically enforce AI image cap, required nested fields, and user clip mapping."""
    # Map user clips if supplied
    user_clip_names = [p.name for p in user_clips]
    if user_clip_names:
        assigned = 0
        for sc in sb.scenes:
            if sc.media_source == "user_clip":
                if not sc.media_query or sc.media_query not in user_clip_names:
                    sc.media_query = user_clip_names[assigned % len(user_clip_names)]
                assigned += 1
        # If model forgot to use supplied clips, attach them to middle scenes
        if assigned == 0:
            for sc in sb.scenes:
                if sc.type in ("media", "framed_showcase"):
                    sc.media_source = "user_clip"
                    sc.media_query = user_clip_names[assigned % len(user_clip_names)]
                    assigned += 1
                    if assigned >= len(user_clip_names):
                        break

    # Enforce hard AI image cap
    ai_count = 0
    for sc in sb.scenes:
        if sc.media_source == "ai_image":
            ai_count += 1
            if ai_count > max_ai_images:
                sc.media_source = "stock_video" if has_pexels else "motion_graphic"
                if sc.media_source == "stock_video" and sc.media_query:
                    # Shorten verbose art prompt to a clean 3-word stock query
                    words = [w for w in re.findall(r"[A-Za-z]+", sc.media_query) if len(w) > 3]
                    sc.media_query = " ".join(words[:3]) or sb.topic[:28]

    # Ensure stock_video falls back cleanly if no Pexels key and AI cap allows 1 more, else motion_graphic
    if not has_pexels:
        for sc in sb.scenes:
            if sc.media_source == "stock_video":
                if ai_count < max_ai_images and sc.type in ("media", "framed_showcase"):
                    sc.media_source = "ai_image"
                    sc.media_query = (
                        f"Vertical 9:16 high-contrast cinematic editorial visual illustrating: "
                        f"{sc.media_query or sc.headline}. Dramatic lighting, clean composition, no text, no watermarks."
                    )
                    ai_count += 1
                else:
                    sc.media_source = "motion_graphic"

    # Guarantee required sub-objects for stat_split & framed_showcase
    for sc in sb.scenes:
        if sc.type == "stat_split" and sc.stat_data is None:
            sc.type = "media"
        if sc.type == "framed_showcase" and sc.frame_data is None:
            from runner.models import FrameDataSpec
            sc.frame_data = FrameDataSpec(frame_kind="news_card", url_or_source=sb.title[:28])
        # Sanitize scene id
        sc.id = re.sub(r"[^a-z0-9_]+", "_", sc.id.lower()).strip("_") or "scene"

    return sb


def plan_storyboard(
    template: TemplateJSON,
    topic: str,
    job_id: str | None = None,
    user_clips: list[Path] | None = None,
    max_ai_images: int = 2,
    tweak_notes: str = "",
    out_path: Path | None = None,
    model: str = DEFAULT_LLM_MODEL,
) -> tuple[StoryboardJSON, dict]:
    t0 = time.time()
    clips = user_clips or []
    has_pexels = bool(load_env_value("PEXELS_API_KEY"))

    if not job_id:
        slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:24] or "reel"
        short_h = hashlib.sha256(f"{template.id}|{topic}".encode()).hexdigest()[:6]
        job_id = f"{slug}_{short_h}"

    clip_info = (
        "USER_CLIPS available (use these exact filenames with media_source='user_clip'): "
        + ", ".join(p.name for p in clips)
        if clips
        else "USER_CLIPS: none"
    )
    user_prompt = (
        f"JOB_ID: {job_id}\n"
        f"NEW TOPIC: {topic}\n"
        f"MAX_AI_IMAGES: {max_ai_images}\n"
        f"PEXELS_STOCK_AVAILABLE: {'yes' if has_pexels else 'no (use ai_image up to MAX_AI_IMAGES and motion_graphic for the rest)'}\n"
        f"{clip_info}\n"
        f"EXTRA TWEAK NOTES: {tweak_notes.strip() or '(none)'}\n\n"
        "TEMPLATE JSON:\n"
        f"{template.model_dump_json(indent=2)}"
    )

    print(f"  [plan] Generating StoryboardJSON for '{topic}' (max_ai_images={max_ai_images})...", flush=True)
    sb, usage = generate_structured(
        input_content=user_prompt,
        schema_cls=StoryboardJSON,
        system_instruction=PLAN_SYSTEM_PROMPT,
        model=model,
        timeout_sec=120,
    )
    sb.job_id = job_id
    sb.template_id = template.id
    sb.topic = topic
    sb = enforce_budget_and_consistency(sb, max_ai_images=max_ai_images, user_clips=clips, has_pexels=has_pexels)

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(sb.model_dump_json(indent=2), encoding="utf-8")

    dt = time.time() - t0
    ai_used = sum(1 for s in sb.scenes if s.media_source == "ai_image")
    stock_used = sum(1 for s in sb.scenes if s.media_source == "stock_video")
    clip_used = sum(1 for s in sb.scenes if s.media_source == "user_clip")
    print(
        f"  [plan] DONE in {dt:.1f}s -> {len(sb.scenes)} scenes "
        f"(ai_image={ai_used}, stock={stock_used}, user_clip={clip_used})",
        flush=True,
    )
    return sb, usage


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a StoryboardJSON from a TemplateJSON and topic.")
    parser.add_argument("--template", required=True, help="Path to TemplateJSON")
    parser.add_argument("--topic", required=True, help="Topic for the new Reel")
    parser.add_argument("--job-id", default=None, help="Optional job id")
    parser.add_argument("--clips", nargs="*", default=[], help="Optional user raw video clip paths")
    parser.add_argument("--max-ai-images", type=int, default=2, help="Smart cap for AI images (default: 2)")
    parser.add_argument("--tweak", default="", help="Optional tweak notes")
    parser.add_argument("--out", required=True, help="Output path for storyboard.json")
    args = parser.parse_args()

    tpl = TemplateJSON.model_validate_json(Path(args.template).read_text(encoding="utf-8"))
    sb, _ = plan_storyboard(
        template=tpl,
        topic=args.topic,
        job_id=args.job_id,
        user_clips=[Path(c).resolve() for c in args.clips],
        max_ai_images=args.max_ai_images,
        tweak_notes=args.tweak,
        out_path=Path(args.out).resolve(),
    )
    print(f"Saved storyboard -> {args.out} ({len(sb.scenes)} scenes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
