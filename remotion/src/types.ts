export type SkinType = "editorial" | "bold_viral" | "comic_arcade" | "sleek_promo";
export type CanvasModeType = "full_bleed" | "framed_paper";
export type SceneType =
  | "hook"
  | "media"
  | "framed_showcase"
  | "stat_split"
  | "cta"
  | "checklist"
  | "social_post"
  | "hacker_news"
  | "youtube_proof"
  | "stepper"
  | "contrast_pivot"
  | "search_cta";
export type TransitionType = "whip_pan" | "zoom_punch" | "flash" | "hard_cut";
export type CaptionStyleKind =
  | "karaoke_pill"
  | "box_pop"
  | "bold_outline"
  | "clean_minimal"
  | "minimal_dark_pill";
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
  chart_mode?: boolean;
  chart_brand?: string | null;
  chart_subtitle?: string | null;
  chart_date_range?: string | null;
  chart_start_val?: string | null;
  stack_mode?: boolean;
}

export interface FrameDataSpec {
  frame_kind: "browser" | "phone" | "news_card" | "quote_card";
  url_or_source: string;
  badge?: string | null;
}

export interface ChecklistItemSpec {
  label: string;
  badge?: string | null;
  trigger_keyword?: string;
  highlight?: boolean;
}

export interface ChecklistDataSpec {
  hero_banner?: string | null;
  numbered?: boolean;
  items: ChecklistItemSpec[];
}

export interface SocialPostSpec {
  platform: "x" | "linkedin" | "reddit";
  author_name: string;
  handle: string;
  body_lines: string[];
  highlight_banner?: string | null;
  attach_url?: string | null;
}

export interface StepperItemSpec {
  step_num: number;
  title: string;
  trigger_keyword?: string;
  highlight?: boolean;
}

export interface StepperDataSpec {
  steps: StepperItemSpec[];
}

export interface SearchCtaSpec {
  url_to_type: string;
  guide_badge_num?: string | null;
  guide_badge_text?: string | null;
}

export interface HnProofItem {
  rank: number;
  title: string;
  domain: string;
  points: number;
  author: string;
  comments: number;
  highlighted: boolean;
}

export interface YouTubeProofItem {
  title: string;
  channel: string;
  views: number;
  thumbSrc: string | null;
}

export interface ProofData {
  brandLogoSrc?: string | null;
  avatarSrc?: string | null;
  attachSrc?: string | null;
  hn?: {
    query: string;
    hero_title: string;
    hero_points: number;
    hero_comments: number;
    items: HnProofItem[];
  };
  youtube?: YouTubeProofItem[];
}

export interface StagedMedia {
  kind: "video" | "image" | "none";
  src: string | null;
  blurSrc: string | null;
  proofData?: ProofData;
}

export interface CompiledScene {
  id: string;
  type: SceneType;
  role: string;
  narration: string;
  headline: string;
  subtext?: string | null;
  footnote?: string | null;
  brand_icon?: string | null;
  proof_banner?: string | null;
  emphasis_words: string[];
  media_source: string;
  callout?: CalloutSpec | null;
  stat_data?: StatDataSpec | null;
  frame_data?: FrameDataSpec | null;
  checklist_data?: ChecklistDataSpec | null;
  social_data?: SocialPostSpec | null;
  stepper_data?: StepperDataSpec | null;
  search_cta_data?: SearchCtaSpec | null;
  startFrame: number;
  durationFrames: number;
  clipDurationSec: number;
  calloutTriggerFrame: number | null;
  itemTriggerFrames?: number[];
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
  canvasMode?: CanvasModeType;
  palette: PaletteSpec;
  captionStyle: CaptionStyleSpec;
  transitionStyle: TransitionType;
  fps: number;
  totalFrames: number;
  scenes: CompiledScene[];
  captionChunks: CaptionChunk[];
}