"""
Core data contracts for ReelForge.
- TemplateJSON: compact reusable style/pacing blueprint extracted once per reference Reel.
- StoryboardJSON: concrete scene playlist for a specific topic, driving media, proof, TTS, and Remotion.
"""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

CategoryType = Literal["storytelling", "top_list", "raw_clip_edit", "product_promo", "commentary"]
SkinType = Literal["editorial", "bold_viral", "comic_arcade", "sleek_promo"]
CanvasModeType = Literal["full_bleed", "framed_paper"]
HookPatternType = Literal["question", "bold_claim", "myth_bust", "curiosity_gap", "pattern_interrupt"]
SceneType = Literal[
    "hook",
    "media",
    "framed_showcase",
    "stat_split",
    "cta",
    "checklist",
    "social_post",
    "hacker_news",
    "youtube_proof",
    "stepper",
    "contrast_pivot",
    "search_cta",
]
BeatRoleType = Literal["hook", "setup", "point", "proof", "twist", "cta"]
TransitionType = Literal["whip_pan", "zoom_punch", "flash", "hard_cut"]
MediaSourceType = Literal[
    "motion_graphic",
    "stock_video",
    "ai_image",
    "user_clip",
    "web_screenshot",
    "hn_proof",
    "youtube_proof",
]
CaptionStyleKind = Literal[
    "karaoke_pill",
    "box_pop",
    "bold_outline",
    "clean_minimal",
    "minimal_dark_pill",
]
CaptionPosition = Literal["lower_third", "center"]
VoiceNameType = Literal["Puck", "Kore", "Charon", "Fenrir", "Aoede"]
MusicMoodType = Literal["none", "upbeat", "dramatic", "chill", "tech"]
SfxIntensityType = Literal["subtle", "punchy", "arcade"]
FrameKindType = Literal["browser", "phone", "news_card", "quote_card"]
SocialPlatformType = Literal["x", "linkedin", "reddit"]


# ---------- TemplateJSON (Analyze Once -> Reuse Forever) ----------

class HookStrategy(BaseModel):
    pattern: HookPatternType = "curiosity_gap"
    duration_sec: float = Field(default=2.8, ge=1.2, le=6.0)
    opening_visual: str = Field(description="Concise description of how the first 2-3 seconds visually hook viewers.")
    spoken_formula: str = Field(description="Short reusable opening sentence template, e.g. 'Stop doing X — try this instead.'")


class BeatOutlineItem(BaseModel):
    role: BeatRoleType
    target_sec: float = Field(ge=1.5, le=18.0)
    preferred_scene_type: SceneType
    visual_note: str = Field(default="", description="Short visual pacing cue for this beat.")


class PacingProfile(BaseModel):
    target_duration_sec: int = Field(default=35, ge=12, le=85)
    avg_cut_interval_sec: float = Field(default=2.6, ge=0.8, le=8.0)
    words_per_minute: int = Field(default=165, ge=115, le=215)
    beat_outline: list[BeatOutlineItem] = Field(min_length=3, max_length=14)


class VisualStyle(BaseModel):
    bg_primary: str = Field(default="#0B1020", description="Hex color for primary background.")
    bg_secondary: str = Field(default="#16213E", description="Hex color for secondary gradient/surface.")
    accent_color: str = Field(default="#FFD60A", description="Hex color for badges, borders, and highlights.")
    text_color: str = Field(default="#FFFFFF", description="Hex color for main on-screen typography.")
    transition_style: TransitionType = "whip_pan"
    default_media_mode: MediaSourceType = "stock_video"
    canvas_mode: CanvasModeType = Field(
        default="full_bleed",
        description="Use 'framed_paper' for unified grid-paper/card-first editorial styles where visuals sit inside crisp bordered cards; 'full_bleed' for dark cinematic/viral videos.",
    )


class CaptionStyle(BaseModel):
    style: CaptionStyleKind = "karaoke_pill"
    position: CaptionPosition = "lower_third"
    highlight_color: str = "#FFD60A"
    max_words_per_chunk: int = Field(default=3, ge=1, le=4)


class AudioProfile(BaseModel):
    voice_name: VoiceNameType = "Puck"
    voice_style: str = Field(
        default="Energetic, clear, conversational creator delivery with crisp pauses.",
        description="Short tone/energy instruction passed to Gemini TTS.",
    )
    voice_tempo: float = Field(default=1.12, ge=0.95, le=1.30)
    music_mood: MusicMoodType = "none"
    sfx_intensity: SfxIntensityType = "punchy"


class TemplateJSON(BaseModel):
    id: str = Field(description="Lowercase snake_case slug uniquely identifying this template.")
    name: str = Field(description="Short human-friendly template name.")
    category: CategoryType
    skin: SkinType
    summary: str = Field(description="One-sentence plain-English description of this Reel's style.")
    hook_strategy: HookStrategy
    pacing: PacingProfile
    visual_style: VisualStyle
    caption_style: CaptionStyle
    audio_profile: AudioProfile
    user_focus_notes: str = ""


# ---------- StoryboardJSON (Generated per Topic -> Drives Remotion) ----------

class PaletteSpec(BaseModel):
    bg_primary: str
    bg_secondary: str
    accent_color: str
    text_color: str
    highlight_color: str


class CalloutSpec(BaseModel):
    label: str = Field(description="Short 2-4 word pop badge, e.g. '3X FASTER' or 'CTRL + SHIFT + T'.")
    trigger_keyword: str = Field(description="Single lowercase word from this scene's narration that triggers the pop.")
    badge_color: str = "#FFD60A"


class StatDataSpec(BaseModel):
    big_value: str = Field(description="Short hero metric, e.g. '$35K', '94%', '10X'.")
    label: str = Field(description="Short explanation under the metric, max 35 chars.")
    compare_left: str | None = Field(default=None, description="Optional top/left card label.")
    compare_right: str | None = Field(default=None, description="Optional bottom/right card label.")
    compare_left_val: str | None = Field(default=None, description="Optional top/left value.")
    compare_right_val: str | None = Field(default=None, description="Optional bottom/right value.")
    chart_mode: bool = Field(default=False, description="Render an animated rising Stripe-style revenue/growth chart card.")
    chart_brand: str | None = Field(default=None, description="Optional brand icon for chart header, e.g. 'stripe', 'x', 'youtube'.")
    chart_subtitle: str | None = Field(default=None, description="Small header label on chart, e.g. 'Monthly revenue'.")
    chart_date_range: str | None = Field(default=None, description="Optional small date label, e.g. 'Aug 2024 to Sept 2025'.")
    chart_start_val: str | None = Field(default=None, description="Starting counter value on chart, e.g. '$523'.")
    stack_mode: bool = Field(default=False, description="Render editorial stacked big-number blocks (e.g. '$500' white card + '3 hours' accent card).")


class FrameDataSpec(BaseModel):
    frame_kind: FrameKindType = "browser"
    url_or_source: str = Field(description="Short URL or source label shown in the frame header.")
    badge: str | None = Field(default=None, description="Optional small corner pill or bottom label, e.g. 'Aug 2024' or 'LIVE DEMO'.")


class ChecklistItemSpec(BaseModel):
    label: str = Field(description="Short row text, e.g. 'An app', 'You learn something', 'Viktor'.")
    badge: str | None = Field(default=None, description="Optional right-aligned status tag, e.g. 'No', 'Design', 'Code'.")
    trigger_keyword: str = Field(default="", description="Single lowercase spoken word in narration that reveals this row.")
    highlight: bool = Field(default=False, description="Accent-fill this row when revealed.")


class ChecklistDataSpec(BaseModel):
    hero_banner: str | None = Field(default=None, description="Optional large accent banner card above rows, e.g. 'Just start.'")
    numbered: bool = Field(default=False, description="Show circular 1, 2, 3 badges on rows.")
    items: list[ChecklistItemSpec] = Field(min_length=2, max_length=4)


class SocialPostSpec(BaseModel):
    platform: SocialPlatformType = "x"
    author_name: str = Field(description="Display name on the post card, e.g. 'Pontus Abrahamsson'.")
    handle: str = Field(description="Social handle, e.g. '@pontusab'.")
    body_lines: list[str] = Field(min_length=1, max_length=5, description="Short lines/bullets of the post.")
    highlight_banner: str | None = Field(default=None, description="Optional peach/accent metric strip at bottom, e.g. '1.1M views in 48 hours'.")
    attach_url: str | None = Field(default=None, description="Optional real website URL to screenshot and embed inside the post card, e.g. 'cursor.directory'.")


class StepperItemSpec(BaseModel):
    step_num: int = Field(ge=1, le=4)
    title: str = Field(description="Short 1-2 word step label, e.g. 'Find', 'Copy', 'Paste'.")
    trigger_keyword: str = Field(default="", description="Single lowercase spoken word in narration that reveals this step.")
    highlight: bool = Field(default=False, description="Accent-fill the final/active step box.")


class StepperDataSpec(BaseModel):
    steps: list[StepperItemSpec] = Field(min_length=2, max_length=4)


class SearchCtaSpec(BaseModel):
    url_to_type: str = Field(description="Domain or URL typed live into the search bar, e.g. 'cursor.directory'.")
    guide_badge_num: str | None = Field(default=None, description="Optional hero number on accent footer, e.g. '37'.")
    guide_badge_text: str | None = Field(default=None, description="Optional short CTA line beside the number.")


class SceneSpec(BaseModel):
    id: str = Field(description="Unique snake_case scene id like 'hook', 'scene_1', 'cta'.")
    type: SceneType
    role: BeatRoleType
    narration: str = Field(description="Spoken voiceover line for this scene. Spell out numbers naturally.")
    voice_style: str | None = Field(default=None, description="Optional TTS style override for this scene.")
    headline: str = Field(description="Punchy on-screen header (<= 46 chars). Wrap 1-3 key words in *asterisks* for inline accent highlight (e.g. 'Built in *3 hours*').")
    subtext: str | None = Field(default=None, description="Short badge or kicker line (<= 34 chars).")
    footnote: str | None = Field(default=None, description="Optional tiny monospace editorial caption below the card, e.g. 'SOURCE: STARTER STORY'.")
    brand_icon: str | None = Field(default=None, description="Optional real brand logo key or domain, e.g. 'x', 'stripe', 'cursor', 'hackernews', 'youtube', 'github', 'cursor.directory'.")
    emphasis_words: list[str] = Field(default_factory=list, description="1-3 key words to emphasize in captions.")
    media_source: MediaSourceType = "motion_graphic"
    media_query: str | None = Field(
        default=None,
        description="For web_screenshot: domain/URL (e.g. 'cursor.directory'). For hn_proof/youtube_proof: search query. For stock_video: 2-4 word visual query. For ai_image: 9:16 art prompt. For user_clip: filename.",
    )
    proof_banner: str | None = Field(default=None, description="Optional crisp accent footer pill below a media/proof card, e.g. 'Cursor Directory · 3 hours' or '1,973 people on it'.")
    callout: CalloutSpec | None = None
    stat_data: StatDataSpec | None = None
    frame_data: FrameDataSpec | None = None
    checklist_data: ChecklistDataSpec | None = None
    social_data: SocialPostSpec | None = None
    stepper_data: StepperDataSpec | None = None
    search_cta_data: SearchCtaSpec | None = None


class StoryboardJSON(BaseModel):
    job_id: str
    template_id: str
    topic: str
    title: str
    post_caption: str = Field(description="Ready-to-post Instagram/YouTube caption text.")
    hashtags: list[str] = Field(default_factory=list)
    skin: SkinType
    canvas_mode: CanvasModeType = "full_bleed"
    palette: PaletteSpec
    caption_style: CaptionStyle
    transition_style: TransitionType
    audio: AudioProfile
    scenes: list[SceneSpec] = Field(min_length=3, max_length=14)


def export_json_schemas(out_dir: str) -> None:
    """Write strict JSON Schema files for documentation and cross-language validation."""
    import json
    from pathlib import Path

    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    (p / "template.schema.json").write_text(
        json.dumps(TemplateJSON.model_json_schema(), indent=2), encoding="utf-8"
    )
    (p / "storyboard.schema.json").write_text(
        json.dumps(StoryboardJSON.model_json_schema(), indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    from pathlib import Path

    export_json_schemas(str(Path(__file__).resolve().parents[1] / "schemas"))
    print("Exported schemas/template.schema.json and schemas/storyboard.schema.json")