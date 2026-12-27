"""
Milestone 1B + A2 — Storyboard Planner.
Turns a compact TemplateJSON (~800 tokens) + any brand-new topic (+ optional user clips)
into a rich, fast-paced StoryboardJSON mapped onto our Remotion LEGO scene & proof primitives.
Enforces AI-image caps, required nested card specs, and non-repeating media deterministically.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import time
from pathlib import Path

from runner.gemini_client import DEFAULT_LLM_MODEL, generate_structured
from runner.models import (
    ChecklistDataSpec,
    ChecklistItemSpec,
    FrameDataSpec,
    SearchCtaSpec,
    SocialPostSpec,
    StatDataSpec,
    StepperDataSpec,
    StepperItemSpec,
    StoryboardJSON,
    TemplateJSON,
)

PLAN_SYSTEM_PROMPT = """You are an elite short-form video writer and motion director for Instagram Reels & YouTube Shorts.
Given a compact TemplateJSON (style, hook pattern, pacing, skin, canvas_mode, caption style, audio profile) and a NEW topic,
write a tight, high-retention StoryboardJSON mapped onto our Remotion LEGO scene & real-proof primitives.

SCENE PRIMITIVES (use a rich variety so no two consecutive scenes look identical!):
1. 'hook' — Opening 2.5–4s attention grabber. For product/founder/website stories, set `media_source='web_screenshot'` + `media_query='<real domain>'` + `brand_icon='<domain or brand>'` + `proof_banner='<Product Name · Metric>'` so the hook opens immediately with real visual proof instead of a blank screen!
2. 'stat_split' — Three powerful modes (MUST set `stat_data`):
   - Animated rising revenue/growth chart (`chart_mode=True`, `chart_brand='stripe'`, `chart_subtitle='Monthly revenue'`, `chart_start_val='$523'`, `big_value='$35,000'`)
   - Editorial stacked big-number blocks (`stack_mode=True`, `compare_left='A MONTH TO RUN'`, `compare_left_val='$500'`, `compare_right='A MONTH TO LOOK AFTER'`, `compare_right_val='3 hours'`)
   - Classic Before/After split comparison (`compare_left`, `compare_right`, `compare_left_val`, `compare_right_val`)
3. 'checklist' — Progressive word-locked stacking rows (MUST set `checklist_data` with 2–4 items). Great for myth-busting (`An app | No`, `Clever | No`), team split (`Viktor | Design`, `Pontus | Code`), or numbered advice (`hero_banner='Just start.'`, `numbered=True`, items `'You learn something'`, `'You take the next step'`). Set each item's `trigger_keyword` to a single lowercase spoken word in this scene's `narration`!
4. 'contrast_pivot' — Punchy 1.8–2.8s FULL-BLEED JET-BLACK pattern-interrupt question screen (e.g. `"So why did it *explode*?"` or `"So how does it *make money*?"`). Use 1–2 per storytelling Reel to reset viewer attention! Set `media_source='motion_graphic'`.
5. 'framed_showcase' — Crisp bordered website/app showcase card (MUST set `frame_data`). Prefer `media_source='web_screenshot'` with `media_query='<real domain>'` whenever discussing a real website/product!
6. 'social_post' — Authentic X / LinkedIn / Reddit post card (MUST set `social_data`) with real brand logo (`𝕏`), author name, `@handle`, 2–4 crisp bullet lines, optional `attach_url` (real live website screenshot embedded inside the tweet!), and `highlight_banner` (e.g. `'1.1M views in 48 hours'`). Set `media_source='motion_graphic'`.
7. 'hacker_news' — Authentic Hacker News front-page card with real orange `Y` logo & REAL Algolia-fetched HN rows! MUST set `media_source='hn_proof'` and `media_query='<short HN search query like Cursor Directory>'`.
8. 'youtube_proof' — Authentic YouTube coverage card with real red YouTube logo & REAL video thumbnails! MUST set `media_source='youtube_proof'` and `media_query='<short YouTube search query>'`, plus optional `proof_banner`.
9. 'stepper' — Progressive 2–4 step horizontal boxes (MUST set `stepper_data`, e.g. `1: Find`, `2: Copy`, `3: Paste` with `highlight=True` on the final step and word-locked `trigger_keyword`s). Can also set `media_source='web_screenshot'` to show the live site above the steps!
10. 'media' — Visual B-roll/photo scene (`stock_video`, `ai_image`, `user_clip`, or `web_screenshot`). In `framed_paper` canvas mode, media is automatically framed neatly inside a bordered card on the cream paper canvas!
11. 'search_cta' — High-craft editorial closing CTA with a live-typing rounded URL search bar (MUST set `search_cta_data` with `url_to_type`).
12. 'cta' — Punchy closing follow/save card.

WRITING, PACING & EDITORIAL CRAFT RULES:
- **Snappy 2.5–5s Rhythm:** For storytelling/editorial Reels (`framed_paper`), write **8 to 11 crisp, tight scenes** (~1–2 short sentences per scene, ~3–5s each) instead of 5 long slow scenes!
- **Inline Highlighted Headlines:** Keep `headline` <= 42 chars. Wrap the 1–3 punchiest words in `*asterisks*` (e.g. `"Built in *3 hours*"`, `"Scaled to *$35K a month*"`, `"Then *Hacker News*"`, `"So how does it *make money*?"`).
- **Real Proof First:** Whenever the topic mentions a real website/product, X/Twitter launch, Hacker News, YouTube, Stripe, or GitHub, USE the dedicated proof primitive (`web_screenshot`, `social_post`, `hacker_news`, `youtube_proof`, `stat_split` with `chart_brand`) and set `brand_icon` instead of generic stock B-roll!
- **Plain Spoken English (~160–185 WPM):** Short, conversational sentences. Spell out numbers and symbols naturally in `narration` for clean TTS (`"thirty five thousand dollars a month"`, `"one point one million views"`), while using crisp symbols in `headline` & card labels (`"$35K/mo"`, `"1.1M views"`).
- **Exact Word-Locked Triggers:** Every `callout.trigger_keyword`, `checklist_data.items[i].trigger_keyword`, and `stepper_data.steps[i].trigger_keyword` MUST be a single lowercase word that literally appears in that scene's `narration`!
- **Canvas & Caption Fidelity:** Preserve `template.visual_style.canvas_mode`, `template.skin`, `template.palette` colors, and `template.caption_style`.
- **Media Budgeting:** Use `ai_image` ONLY up to MAX_AI_IMAGES. Give every `stock_video` scene a DIFFERENT 2–4 word visual query. NEVER repeat the same short user clip across scenes.
"""


def enforce_budget_and_consistency(
    sb: StoryboardJSON,
    max_ai_images: int,
    user_clips: list[Path],
    has_stock: bool = True,
    template: TemplateJSON | None = None,
) -> StoryboardJSON:
    """Deterministically enforce AI image cap, canvas_mode, required nested specs, and non-repeating user clips."""
    if template is not None:
        sb.canvas_mode = template.visual_style.canvas_mode

    user_clip_names = [p.name for p in user_clips]
    if user_clip_names:
        assigned = 0
        used_names: set[str] = set()
        for sc in sb.scenes:
            if sc.media_source == "user_clip":
                chosen = sc.media_query if sc.media_query in user_clip_names else user_clip_names[assigned % len(user_clip_names)]
                if chosen in used_names and len(user_clip_names) == 1:
                    sc.media_source = "stock_video" if has_stock else "motion_graphic"
                    sc.media_query = sc.headline.replace("*", "")[:28]
                    continue
                sc.media_query = chosen
                used_names.add(chosen)
                assigned += 1
        if assigned == 0:
            for sc in sb.scenes:
                if sc.type in ("media", "framed_showcase"):
                    sc.media_source = "user_clip"
                    sc.media_query = user_clip_names[assigned]
                    assigned += 1
                    if assigned >= len(user_clip_names):
                        break

    # Enforce hard AI image cap
    ai_count = 0
    for sc in sb.scenes:
        if sc.media_source == "ai_image":
            ai_count += 1
            if ai_count > max_ai_images:
                sc.media_source = "stock_video" if has_stock else "motion_graphic"
                if sc.media_source == "stock_video" and sc.media_query:
                    words = [w for w in re.findall(r"[A-Za-z]+", sc.media_query) if len(w) > 3]
                    sc.media_query = " ".join(words[:3]) or sb.topic[:28]

    # Guarantee required nested objects & clean scene IDs (never crash Remotion on missing optional fields)
    seen_ids: set[str] = set()
    for idx, sc in enumerate(sb.scenes):
        if sc.type == "stat_split" and sc.stat_data is None:
            sc.stat_data = StatDataSpec(big_value="10X", label=sc.headline.replace("*", "")[:34])
        if sc.type == "framed_showcase" and sc.frame_data is None:
            sc.frame_data = FrameDataSpec(frame_kind="browser", url_or_source=sc.media_query or sb.title[:28])
        if sc.type == "checklist" and sc.checklist_data is None:
            sc.checklist_data = ChecklistDataSpec(
                items=[
                    ChecklistItemSpec(label=sc.headline.replace("*", "")[:24], badge="Key"),
                    ChecklistItemSpec(label=sc.subtext or "Keep it simple", badge="Yes", highlight=True),
                ]
            )
        if sc.type == "social_post" and sc.social_data is None:
            sc.social_data = SocialPostSpec(
                platform="x",
                author_name=sb.title[:24],
                handle="@founder",
                body_lines=[sc.narration[:110]],
            )
        if sc.type == "stepper" and sc.stepper_data is None:
            sc.stepper_data = StepperDataSpec(
                steps=[
                    StepperItemSpec(step_num=1, title="Start"),
                    StepperItemSpec(step_num=2, title="Build"),
                    StepperItemSpec(step_num=3, title="Ship", highlight=True),
                ]
            )
        if sc.type == "search_cta" and sc.search_cta_data is None:
            sc.search_cta_data = SearchCtaSpec(url_to_type=sc.media_query or "reelforge.app")
        if sc.type == "hacker_news":
            sc.media_source = "hn_proof"
            if not sc.media_query:
                sc.media_query = sb.title[:36]
        if sc.type == "youtube_proof":
            sc.media_source = "youtube_proof"
            if not sc.media_query:
                sc.media_query = sb.title[:36]
        if sc.type == "contrast_pivot":
            sc.media_source = "motion_graphic"

        base_id = re.sub(r"[^a-z0-9_]+", "_", sc.id.lower()).strip("_") or f"scene_{idx}"
        cand = base_id
        n = 2
        while cand in seen_ids:
            cand = f"{base_id}_{n}"
            n += 1
        sc.id = cand
        seen_ids.add(cand)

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
    has_stock = True

    if not job_id:
        slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:24] or "reel"
        short_h = hashlib.sha256(f"{template.id}|{topic}".encode()).hexdigest()[:6]
        job_id = f"{slug}_{short_h}"

    clip_info = (
        "USER_CLIPS available (use each filename AT MOST ONCE with media_source='user_clip'): "
        + ", ".join(p.name for p in clips)
        if clips
        else "USER_CLIPS: none"
    )
    user_prompt = (
        f"JOB_ID: {job_id}\n"
        f"NEW TOPIC: {topic}\n"
        f"MAX_AI_IMAGES: {max_ai_images}\n"
        "SMART_PROOF_AVAILABLE: yes — you can use live `web_screenshot` (any public domain like 'cursor.directory'), "
        "real `hn_proof` (Algolia Hacker News search), real `youtube_proof` (YouTube thumbnails), real `social_post` (X logo + avatar + attached site screenshot), "
        "and real `brand_icon` logos ('x', 'stripe', 'cursor', 'hackernews', 'youtube', 'github', or any domain)!\n"
        "FREE_STOCK_AVAILABLE: yes (Pixabay/Coverr/Openverse/Wikimedia — provide concrete 2-4 word visual queries, unique per scene)\n"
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
    sb = enforce_budget_and_consistency(
        sb, max_ai_images=max_ai_images, user_clips=clips, has_stock=has_stock, template=template
    )

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(sb.model_dump_json(indent=2), encoding="utf-8")

    dt = time.time() - t0
    ai_used = sum(1 for s in sb.scenes if s.media_source == "ai_image")
    stock_used = sum(1 for s in sb.scenes if s.media_source == "stock_video")
    proof_used = sum(1 for s in sb.scenes if s.media_source in ("web_screenshot", "hn_proof", "youtube_proof") or s.type == "social_post")
    clip_used = sum(1 for s in sb.scenes if s.media_source == "user_clip")
    print(
        f"  [plan] DONE in {dt:.1f}s -> {len(sb.scenes)} scenes "
        f"(proof={proof_used}, stock={stock_used}, ai_image={ai_used}, user_clip={clip_used})",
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