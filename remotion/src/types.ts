export type SkinType = "editorial" | "bold_viral" | "comic_arcade" | "sleek_promo";
export type SceneType = "hook" | "media" | "framed_showcase" | "stat_split" | "cta";
export type TransitionType = "whip_pan" | "zoom_punch" | "flash" | "hard_cut";
export type CaptionStyleKind = "karaoke_pill" | "box_pop" | "bold_outline" | "clean_minimal";
export type CaptionPosition = "lower_third" | "center";

export interface PaletteSpec {
  bg_primary: string;
  bg_secondary: string;
  accent_color: string;
  text_color: string;
  highlight_color: string;
}

export interface CaptionStyleSpec {
  style: CaptionStyleKind;
  position: CaptionPosition;
  highlight_color: string;
  max_words_per_chunk: number;
}

export interface CalloutSpec {
  label: string;
  trigger_keyword: string;
  badge_color: string;
}

export interface StatDataSpec {
  big_value: string;
  label: string;
  compare_left?: string | null;
  compare_right?: string | null;
  compare_left_val?: string | null;
  compare_right_val?: string | null;
}

export interface FrameDataSpec {
  frame_kind: "browser" | "phone" | "news_card" | "quote_card";
  url_or_source: string;
  badge?: string | null;
}

export interface StagedMedia {
  kind: "video" | "image" | "none";
  src: string | null;
  blurSrc: string | null;
}

export interface CompiledScene {
  id: string;
  type: SceneType;
  role: string;
  narration: string;
  headline: string;
  subtext?: string | null;
  emphasis_words: string[];
  media_source: string;
  callout?: CalloutSpec | null;
  stat_data?: StatDataSpec | null;
  frame_data?: FrameDataSpec | null;
  startFrame: number;
  durationFrames: number;
  clipDurationSec: number;
  calloutTriggerFrame: number | null;
  media: StagedMedia;
}

export interface CaptionWord {
  text: string;
  startFrame: number;
  endFrame: number;
}

export interface CaptionChunk {
  sceneId: string;
  startFrame: number;
  endFrame: number;
  words: CaptionWord[];
}

export interface ReelRenderProps {
  jobId: string;
  title: string;
  topic: string;
  skin: SkinType;
  palette: PaletteSpec;
  captionStyle: CaptionStyleSpec;
  transitionStyle: TransitionType;
  fps: number;
  totalFrames: number;
  scenes: CompiledScene[];
  captionChunks: CaptionChunk[];
}
