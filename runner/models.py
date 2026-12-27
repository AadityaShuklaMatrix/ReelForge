"""
Core data contracts for ReelForge.
- TemplateJSON: compact reusable style/pacing blueprint extracted once per reference Reel.
- StoryboardJSON: concrete scene playlist for a specific topic, driving media, TTS, and Remotion.
"""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

CategoryType = Literal["storytelling", "top_list", "raw_clip_edit", "product_promo", "commentary"]
SkinType = Literal["editorial", "bold_viral", "comic_arcade", "sleek_promo"]
HookPatternType = Literal["question", "bold_claim", "myth_bust", "curiosity_gap", "pattern_interrupt"]
SceneType = Literal["hook", "media", "framed_showcase", "stat_split", "cta"]
BeatRoleType = Literal["hook", "setup", "point", "proof", "twist", "cta"]
TransitionType = Literal["whip_pan", "zoom_punch", "flash", "hard_cut"]
MediaSourceType = Literal["motion_graphic", "stock_video", "ai_image", "user_clip"]
CaptionStyleKind = Literal["karaoke_pill", "box_pop", "bold_outline", "clean_minimal"]
CaptionPosition = Literal["lower_third", "center"]
VoiceNameType = Literal["Puck", "Kore", "Charon", "Fenrir", "Aoede"]
MusicMoodType = Literal["none", "upbeat", "dramatic", "chill", "tech"]
SfxIntensityType = Literal["subtle", "punchy", "arcade"]
FrameKindType = Literal["browser", "phone", "news_card", "quote_card"]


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
    target_duration_sec: int = Field(default=35, ge=12, le=65)
    avg_cut_interval_sec: float = Field(default=2.6, ge=0.8, le=8.0)
    words_per_minute: int = Field(default=165, ge=115, le=215)
    beat_outline: list[BeatOutlineItem] = Field(min_length=3, max_length=9)


class VisualStyle(BaseModel):
    bg_primary: str = Field(default="#0B1020", description="Hex color for primary background.")
    bg_secondary: str = Field(default="#16213E", description="Hex color for secondary gradient/surface.")
    accent_color: str = Field(default="#FFD60A", description="Hex color for badges, borders, and highlights.")
    text_color: str = Field(default="#FFFFFF", description="Hex color for main on-screen typography.")
    transition_style: TransitionType = "whip_pan"
    default_media_mode: MediaSourceType = "stock_video"


class CaptionStyle(BaseModel):
    style: CaptionStyleKind = "karaoke_pill"
    position: CaptionPosition = "lower_third"
    highlight_color: str = "#FFD60A"
    max_words_per_chunk: int = Field(default=3, ge=1, le=3)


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
    label: str = Field(description="Short 2-4 word pop badge, e.g. '3X FASTER' or 'FREE TOOL'.")
    trigger_keyword: str = Field(description="Single lowercase word from this scene's narration that triggers the pop.")
    badge_color: str = "#FFD60A"


class StatDataSpec(BaseModel):
    big_value: str = Field(description="Short hero metric, e.g. '$3.2T', '94%', '10X'.")
    label: str = Field(description="Short explanation under the metric, max 35 chars.")
    compare_left: str | None = Field(default=None, description="Optional left column label for split compare.")
    compare_right: str | None = Field(default=None, description="Optional right column label for split compare.")
    compare_left_val: str | None = Field(default=None, description="Optional left value.")
    compare_right_val: str | None = Field(default=None, description="Optional right value.")


class FrameDataSpec(BaseModel):
    frame_kind: FrameKindType = "browser"
    url_or_source: str = Field(description="Short URL or source label shown in the frame header.")
    badge: str | None = Field(default=None, description="Optional small corner pill, e.g. 'LIVE DEMO' or '#1 PICK'.")


class SceneSpec(BaseModel):
    id: str = Field(description="Unique snake_case scene id like 'hook', 'scene_1', 'cta'.")
    type: SceneType
    role: BeatRoleType
    narration: str = Field(description="Spoken voiceover line for this scene. Spell out numbers naturally.")
    voice_style: str | None = Field(default=None, description="Optional TTS style override for this scene.")
    headline: str = Field(description="Punchy on-screen title/caption header (<= 48 chars).")
    subtext: str | None = Field(default=None, description="Short badge or kicker line (<= 36 chars).")
    emphasis_words: list[str] = Field(default_factory=list, description="1-3 key words to emphasize in captions.")
    media_source: MediaSourceType = "motion_graphic"
    media_query: str | None = Field(
        default=None,
        description="For stock_video: 2-4 word search query. For ai_image: crisp vertical 9:16 art prompt. For user_clip: filename or index.",
    )
    callout: CalloutSpec | None = None
    stat_data: StatDataSpec | None = None
    frame_data: FrameDataSpec | None = None


class StoryboardJSON(BaseModel):
    job_id: str
    template_id: str
    topic: str
    title: str
    post_caption: str = Field(description="Ready-to-post Instagram/YouTube caption text.")
    hashtags: list[str] = Field(default_factory=list)
    skin: SkinType
    palette: PaletteSpec
    caption_style: CaptionStyle
    transition_style: TransitionType
    audio: AudioProfile
    scenes: list[SceneSpec] = Field(min_length=3, max_length=9)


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
