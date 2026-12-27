"""Deterministic unit tests for ReelForge Phase 1 core logic (zero API calls)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runner.audio import build_caption_chunks
from runner.gemini_client import summarize_usage
from runner.models import (
    AudioProfile,
    BeatOutlineItem,
    CaptionStyle,
    HookStrategy,
    PacingProfile,
    PaletteSpec,
    SceneSpec,
    StatDataSpec,
    StoryboardJSON,
    TemplateJSON,
    VisualStyle,
)
from runner.plan import enforce_budget_and_consistency


def make_sample_storyboard() -> StoryboardJSON:
    return StoryboardJSON(
        job_id="test_job",
        template_id="sample_tpl",
        topic="Why Nvidia beat Intel",
        title="How Nvidia Beat Intel",
        post_caption="Intel missed the biggest shift in tech.",
        hashtags=["#nvidia", "#tech"],
        skin="editorial",
        palette=PaletteSpec(
            bg_primary="#0B1020",
            bg_secondary="#182442",
            accent_color="#FFD60A",
            text_color="#FFFFFF",
            highlight_color="#FFD60A",
        ),
        caption_style=CaptionStyle(),
        transition_style="whip_pan",
        audio=AudioProfile(),
        scenes=[
            SceneSpec(
                id="hook",
                type="hook",
                role="hook",
                narration="Everyone thought Intel was untouchable.",
                headline="INTEL WAS UNTOUCHABLE",
                media_source="ai_image",
                media_query="dark glowing microchip",
            ),
            SceneSpec(
                id="scene_1",
                type="media",
                role="setup",
                narration="Then GPUs took over artificial intelligence.",
                headline="THE GPU SHIFT",
                media_source="ai_image",
                media_query="futuristic data center",
            ),
            SceneSpec(
                id="scene_2",
                type="media",
                role="point",
                narration="Nvidia built CUDA years before anyone cared.",
                headline="THE CUDA MOAT",
                media_source="ai_image",
                media_query="glowing code matrix",
            ),
            SceneSpec(
                id="scene_3",
                type="stat_split",
                role="proof",
                narration="Today Nvidia is worth three trillion dollars.",
                headline="MARKET CAP",
                media_source="ai_image",
                media_query="rising gold graph",
                stat_data=StatDataSpec(big_value="$3T", label="MARKET VALUE"),
            ),
            SceneSpec(
                id="cta",
                type="cta",
                role="cta",
                narration="Follow for more tech stories.",
                headline="FOLLOW FOR MORE",
                media_source="motion_graphic",
            ),
        ],
    )


def test_ai_image_cap_enforced() -> None:
    sb = make_sample_storyboard()
    out = enforce_budget_and_consistency(sb, max_ai_images=2, user_clips=[], has_stock=False)
    ai_count = sum(1 for s in out.scenes if s.media_source == "ai_image")
    assert ai_count == 2, f"Expected max 2 ai_images, got {ai_count}"


def test_user_clip_assignment_no_blind_repeat() -> None:
    sb = make_sample_storyboard()
    sb.scenes[1].media_source = "user_clip"
    sb.scenes[1].media_query = "gameplay_clip.mp4"
    sb.scenes[2].media_source = "user_clip"
    sb.scenes[2].media_query = "gameplay_clip.mp4"
    out = enforce_budget_and_consistency(
        sb, max_ai_images=1, user_clips=[Path("gameplay_clip.mp4")], has_stock=True
    )
    user_scenes = [s for s in out.scenes if s.media_source == "user_clip"]
    assert len(user_scenes) == 1, f"Single clip should not blindly repeat, got {len(user_scenes)}"
    assert user_scenes[0].media_query == "gameplay_clip.mp4"


def test_usage_summary_cost() -> None:
    rec = summarize_usage(
        "plan",
        "gemini-3.5-flash-lite",
        {"total_input_tokens": 4000, "total_output_tokens": 1000, "total_tokens": 5000},
    )
    assert rec["total_tokens"] == 5000
    assert abs(rec["est_paid_usd"] - 0.0037) < 1e-6


def test_caption_chunks_no_overlaps_or_bleed() -> None:
    scenes_meta = [
        {"id": "hook", "startFrame": 0, "durationFrames": 90},
        {"id": "cta", "startFrame": 90, "durationFrames": 60},
    ]
    words_by_scene = {
        "hook": [
            {"text": "Everyone", "startSec": 0.1, "endSec": 0.4},
            {"text": "thought", "startSec": 0.42, "endSec": 0.7},
            {"text": "Intel", "startSec": 0.72, "endSec": 1.0},
            {"text": "was", "startSec": 1.02, "endSec": 1.2},
            {"text": "unstoppable.", "startSec": 1.22, "endSec": 1.8},
        ],
        "cta": [
            {"text": "Follow", "startSec": 0.1, "endSec": 0.5},
            {"text": "now!", "startSec": 0.52, "endSec": 0.9},
        ],
    }
    chunks = build_caption_chunks(scenes_meta, words_by_scene, max_words=3, max_chars=20)
    assert len(chunks) >= 2
    prev_end = -1
    for ch in chunks:
        assert ch["startFrame"] > prev_end
        assert len(ch["words"]) <= 3
        prev_end = ch["endFrame"]


def test_template_roundtrip() -> None:
    tpl = TemplateJSON(
        id="sample_tpl",
        name="Sample Editorial",
        category="storytelling",
        skin="editorial",
        summary="Fast paced tech storyteller.",
        hook_strategy=HookStrategy(
            opening_visual="Bold title over dark backdrop",
            spoken_formula="Everyone thought X, until Y happened.",
        ),
        pacing=PacingProfile(
            beat_outline=[
                BeatOutlineItem(role="hook", target_sec=3.0, preferred_scene_type="hook"),
                BeatOutlineItem(role="point", target_sec=8.0, preferred_scene_type="media"),
                BeatOutlineItem(role="cta", target_sec=3.0, preferred_scene_type="cta"),
            ]
        ),
        visual_style=VisualStyle(),
        caption_style=CaptionStyle(),
        audio_profile=AudioProfile(),
    )
    loaded = TemplateJSON.model_validate_json(tpl.model_dump_json())
    assert loaded.id == "sample_tpl"


def test_editorial_proof_scene_defaults() -> None:
    sb = make_sample_storyboard()
    sb.canvas_mode = "framed_paper"
    sb.scenes.extend([
        SceneSpec(id="chk", type="checklist", role="point", narration="Not an app. Not clever.", headline="It isn't *clever*"),
        SceneSpec(id="xpost", type="social_post", role="proof", narration="He posted on X.", headline="Posted on *X*"),
        SceneSpec(id="hn", type="hacker_news", role="proof", narration="Then Hacker News.", headline="Then *Hacker News*"),
        SceneSpec(id="yt", type="youtube_proof", role="proof", narration="Then YouTubers covered it.", headline="Then *YouTubers*"),
        SceneSpec(id="step", type="stepper", role="point", narration="Find, copy, paste.", headline="How it *works*"),
        SceneSpec(id="piv", type="contrast_pivot", role="twist", narration="So how does it make money?", headline="How does it *make money*?"),
        SceneSpec(id="scta", type="search_cta", role="cta", narration="Go to cursor.directory.", headline="Go *here*"),
    ])
    out = enforce_budget_and_consistency(sb, max_ai_images=0, user_clips=[], has_stock=True)
    by_id = {s.id: s for s in out.scenes}
    assert by_id["chk"].checklist_data is not None
    assert by_id["xpost"].social_data is not None
    assert by_id["hn"].media_source == "hn_proof"
    assert by_id["yt"].media_source == "youtube_proof"
    assert by_id["step"].stepper_data is not None
    assert by_id["piv"].media_source == "motion_graphic"
    assert by_id["scta"].search_cta_data is not None


if __name__ == "__main__":
    test_ai_image_cap_enforced()
    test_user_clip_assignment_no_blind_repeat()
    test_usage_summary_cost()
    test_caption_chunks_no_overlaps_or_bleed()
    test_template_roundtrip()
    test_editorial_proof_scene_defaults()
    print("ALL 6 CORE TESTS PASSED!")
