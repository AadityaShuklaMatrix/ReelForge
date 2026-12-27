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
    EditorialSplitSpec,
    FrameDataSpec,
    NewsHighlightSpec,
    PortraitFlankSpec,
    PortraitTrioSpec,
    SearchCtaSpec,
    SocialPostSpec,
    StatDataSpec,
    StepperDataSpec,
    StepperItemSpec,
    StoryboardJSON,
    TemplateJSON,
    TrioPanelSpec,
)

PLAN_SYSTEM_PROMPT = """You are an elite short-form video writer and motion director for Instagram Reels & YouTube Shorts.
Given a compact TemplateJSON (including its 4-axis `visual_grammar`, `pacing.beat_outline`, `palette`, `caption_style`, `audio_profile`) and a NEW topic,
write a tight, high-retention StoryboardJSON that FAITHFULLY matches the template's visual world.

CRITICAL STYLE FIDELITY RULE (NEVER CLONE THE WRONG STYLE!):
- Respect `template.visual_grammar` strictly!
  * If `surface_style == 'pure_black_cinema'`: stay in a pure jet-black cinema documentary world! Use `portrait_flank`, `editorial_split`, `news_highlight`, `portrait_trio`, `stat_split` (with `ticker_mode=True` or `bar_mode=True`), `hook`, `media`, `contrast_pivot`, and `cta`. NEVER sneak in browser chrome (`framed_showcase`), white SaaS charts (`chart_brand='stripe'`), fake X tweets (`social_post`), checklists, or 4-step boxes unless the template's `beat_outline` explicitly asks for them!
  * If `surface_style == 'warm_grid_paper'`: stay in the crisp editorial card-on-paper world (`framed_showcase`, `social_post`, `hacker_news`, `youtube_proof`, `checklist`, `stepper`, `stat_split`, `search_cta`).
- Whenever the topic mentions REAL PEOPLE / FOUNDERS / PUBLIC FIGURES / FAMOUS GROUPS (e.g. Tim Cook, Sam Altman, Peter Thiel, Hulk Hogan, Keith Rabois, PayPal Mafia), you MUST use `media_source='entity_photo'` with `media_query='<Exact Person or Entity Name>'` so their REAL face/photo appears on screen! Never substitute generic skyscrapers or dollar bills for a named person!
- NEVER put an unrelated `brand_icon` (like `'stripe'` on Apple stock, or `'github'` on Peter Thiel!). Leave `brand_icon=null` unless that exact brand is being featured!

SCENE PRIMITIVES:
--- Documentary / Biographical / Editorial Cinema Primitives ---
1. 'portrait_flank' — Big condensed uppercase words flanking a real person's portrait (`LEFT [Portrait] RIGHT`) + tiny mono kicker + crisp white stamp box (`GAY.`, `CO-FOUNDER.`, `MARRIED HIS HUSBAND.`).
   MUST set `media_source='entity_photo'`, `media_query='<Person Full Name>'`, and `portrait_flank_data` (`left_text`, `right_text`, `kicker`, `stamp_badge`, `stamp_trigger_keyword`, `bw_to_color`).
2. 'editorial_split' — Half-screen real person/event photo paired with bold documentary typography (MUST set `media_source='entity_photo'`, `media_query='<Person/Event Name>'`, and `editorial_split_data`):
   - `layout='split_date'`: giant condensed date (`OCT 2014`, `2007`) + portrait
   - `layout='split_stat'`: portrait + giant condensed hero number (`1`, `HULK HOGAN`) + mono kicker
   - `layout='split_quote'`: portrait + word-by-word italic serif pull-quote (`"Among the greatest gifts God has given me."`) + attribution
   - `layout='timeline_strip'`: repeating translucent portrait strip across `timeline_years` (`['2007','2008',...,'2014']`) + italic serif `quote_text` (`"So Peter waits."`)
3. 'news_highlight' — Authentic darkened news article cutout where ONLY the headline strip is brightly illuminated in crisp white (MUST set `news_highlight_data` with `publication`, `date_label`, `headline_strip`, `byline`, `body_excerpt`; set `media_source='motion_graphic'`).
4. 'portrait_trio' — 3-panel side-by-side portrait lineup (`[Person A] [Person B] [ ? ]`) where the 3rd panel flips from `?` to full color on `reveal_trigger_keyword`! MUST set `portrait_trio_data` with real `photo_query` per panel and `media_source='motion_graphic'`.

--- Data / Metric Primitive (Works in ALL Styles!) ---
5. 'stat_split' — Versatile data beat (MUST set `stat_data`):
   - `ticker_mode=True` + `ticker_text='AAPL ▲ +2,000%'`: sleek monochrome full-width scrolling stock/metric ticker band (ideal for `pure_black_cinema`!)
   - `bar_mode=True` + `big_value='$140M'`: minimal sleek full-width verdict progress bar on dark cinema canvas!
   - `chart_mode=True`: animated rising revenue/growth chart card (ONLY set `chart_brand` if that exact brand applies, e.g. Stripe revenue!)
   - `stack_mode=True`: editorial stacked big-number blocks (`'$500'` + `'3 hours'`)
   - Classic Before/After split comparison (`compare_left`, `compare_right`, `compare_left_val`, `compare_right_val`)

--- SaaS / Product / Case-Study Primitives (Use when template uses cards/websites/social!) ---
6. 'framed_showcase' — Crisp bordered website/app showcase card (`frame_data`, prefer `media_source='web_screenshot'`).
7. 'social_post' — Authentic X / LinkedIn / Reddit post card (`social_data`, `media_source='motion_graphic'`).
8. 'hacker_news' — Authentic Hacker News front-page card (`media_source='hn_proof'`, `media_query='<query>'`).
9. 'youtube_proof' — Authentic YouTube coverage card (`media_source='youtube_proof'`, `media_query='<query>'`).
10. 'checklist' — Progressive word-locked stacking rows (`checklist_data`).
11. 'stepper' — Progressive 2-4 step horizontal boxes (`stepper_data`).
12. 'search_cta' — Editorial CTA with live-typing rounded URL search bar (`search_cta_data`).

--- Universal Primitives ---
13. 'hook' — Opening 2-4s attention grabber. For cinema documentaries, use archival `stock_video` or `entity_photo` with evocative opening text; for product stories, use `web_screenshot`.
14. 'contrast_pivot' — Punchy 1.8-3s pattern-interrupt screen or chapter title card (`media_source='motion_graphic'`).
15. 'media' — Visual B-roll or archival group photo (`entity_photo` for real groups like `'PayPal Mafia'`, `stock_video`, `ai_image`, or `user_clip`).
16. 'cta' — Closing title slam (e.g. `THIS IS THE SILICON VALLEY` / `GAY MAFIA` over dimmed `entity_photo` `'PayPal Mafia'`) or follow/save card.

WRITING & PACING RULES:
- **Snappy 2.5-5.5s Rhythm:** Write **9 to 13 crisp, tight scenes** (~1-2 short sentences per scene) following `template.pacing.beat_outline`!
- **Plain Spoken English (~160-185 WPM):** Spell out numbers naturally in `narration` for clean TTS (`"two thousand percent"`, `"one hundred forty million dollars"`), while using crisp symbols in `headline`, `display_value`, and `stat_data` (`"+2,000%"`, `"$140M"`).
- **Exact Word-Locked Triggers:** Every `trigger_keyword`, `stamp_trigger_keyword`, and `reveal_trigger_keyword` MUST be a single lowercase word that literally appears in that scene's `narration`!
- **Preserve Template Grammar:** Copy `template.visual_grammar`, `template.visual_style.canvas_mode`, `template.skin`, `template.palette` colors, and `template.caption_style` faithfully.
- **Media Budgeting:** Use `ai_image` ONLY up to MAX_AI_IMAGES. Give every `stock_video` scene a DIFFERENT 2-4 word visual query. NEVER repeat the same short user clip across scenes.
"""


def enforce_budget_and_consistency(
    sb: StoryboardJSON,
    max_ai_images: int,
    user_clips: list[Path],
    has_stock: bool = True,
    template: TemplateJSON | None = None,
) -> StoryboardJSON:
    """Deterministically enforce visual grammar, AI image cap, required nested specs, and non-repeating clips."""
    if template is not None:
        sb.canvas_mode = template.visual_style.canvas_mode
        sb.visual_grammar = template.visual_grammar
        # Enforce pure_black_cinema consistency so captions/canvas never regress to Starter Story
        if template.visual_grammar.surface_style == "pure_black_cinema":
            sb.canvas_mode = "full_bleed"
            if template.visual_grammar.caption_mode == "none":
                sb.caption_style.style = "none"
            elif template.visual_grammar.caption_mode == "integrated_editorial":
                sb.caption_style.style = "integrated_serif"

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
        if sc.type == "portrait_flank":
            if sc.portrait_flank_data is None:
                parts = sc.headline.replace("*", "").split()
                sc.portrait_flank_data = PortraitFlankSpec(
                    left_text=(parts[0] if parts else "KEY").upper()[:12],
                    right_text=(" ".join(parts[1:]) if len(parts) > 1 else "FIGURE").upper()[:12],
                    kicker=sc.subtext,
                )
            sc.media_source = "entity_photo"
            if not sc.media_query:
                sc.media_query = f"{sc.portrait_flank_data.left_text} {sc.portrait_flank_data.right_text}".strip()
        if sc.type == "editorial_split":
            if sc.editorial_split_data is None:
                sc.editorial_split_data = EditorialSplitSpec(
                    layout="split_quote",
                    quote_text=sc.headline.replace("*", ""),
                    kicker=sc.subtext,
                    attribution=sc.footnote,
                )
            if sc.media_source not in ("entity_photo", "stock_video", "web_screenshot", "user_clip"):
                sc.media_source = "entity_photo"
        if sc.type == "news_highlight":
            if sc.news_highlight_data is None:
                sc.news_highlight_data = NewsHighlightSpec(
                    publication=sc.subtext or "ARCHIVE",
                    date_label=sc.footnote or "",
                    headline_strip=sc.headline.replace("*", ""),
                    body_excerpt=sc.narration[:160],
                )
            sc.media_source = "motion_graphic"
        if sc.type == "portrait_trio":
            if sc.portrait_trio_data is None:
                sc.portrait_trio_data = PortraitTrioSpec(
                    panels=[
                        TrioPanelSpec(name="Figure A", role_label="FOUNDER", photo_query=sb.topic[:24]),
                        TrioPanelSpec(name="Figure B", role_label="PARTNER", photo_query=sb.topic[:24], mystery_reveal=True),
                    ],
                    prompt_line=sc.headline.replace("*", ""),
                )
            sc.media_source = "motion_graphic"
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
        "ENTITY_PHOTOS_AVAILABLE: yes — use `media_source='entity_photo'` + `media_query='<Real Person / Group Name>'` (100% free Wikipedia/Wikimedia portrait fetcher) whenever ANY real person, founder, athlete, or group is mentioned!\n"
        "SMART_PROOF_AVAILABLE: yes — `web_screenshot`, `hn_proof`, `youtube_proof`, `social_post`, `news_highlight`, `brand_icon` (ONLY use what fits the template's visual_grammar!).\n"
        "FREE_STOCK_AVAILABLE: yes (Pixabay/Coverr/Openverse/Wikimedia — concrete 2-4 word visual queries, unique per scene)\n"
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