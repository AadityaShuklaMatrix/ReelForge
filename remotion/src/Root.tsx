import React from "react";
import { Composition } from "remotion";
import { ReelComposition } from "./ReelComposition";
import { ReelRenderProps } from "./types";

const DEFAULT_PROPS: ReelRenderProps = {
  jobId: "preview_demo",
  title: "ReelForge Preview",
  topic: "Sample preview",
  skin: "editorial",
  palette: {
    bg_primary: "#0B1020",
    bg_secondary: "#182442",
    accent_color: "#FFD60A",
    text_color: "#FFFFFF",
    highlight_color: "#FFD60A",
  },
  captionStyle: {
    style: "karaoke_pill",
    position: "lower_third",
    highlight_color: "#FFD60A",
    max_words_per_chunk: 3,
  },
  transitionStyle: "whip_pan",
  fps: 30,
  totalFrames: 180,
  scenes: [
    {
      id: "hook",
      type: "hook",
      role: "hook",
      narration: "This is a live ReelForge preview.",
      headline: "REELFORGE LEGO ENGINE",
      subtext: "LIVE PREVIEW",
      emphasis_words: ["ReelForge"],
      media_source: "motion_graphic",
      startFrame: 0,
      durationFrames: 90,
      clipDurationSec: 3.0,
      calloutTriggerFrame: null,
      media: { kind: "none", src: null, blurSrc: null },
    },
    {
      id: "cta",
      type: "cta",
      role: "cta",
      narration: "Follow for more.",
      headline: "DROP YOUR TOPIC BELOW",
      subtext: "NEXT REEL",
      emphasis_words: ["Follow"],
      media_source: "motion_graphic",
      startFrame: 90,
      durationFrames: 90,
      clipDurationSec: 3.0,
      calloutTriggerFrame: null,
      media: { kind: "none", src: null, blurSrc: null },
    },
  ],
  captionChunks: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ReelForgeShort"
      component={ReelComposition as unknown as React.FC<Record<string, unknown>>}
      width={1080}
      height={1920}
      fps={30}
      durationInFrames={180}
      defaultProps={DEFAULT_PROPS as unknown as Record<string, unknown>}
      calculateMetadata={({ props }) => {
        const p = props as unknown as ReelRenderProps;
        return {
          durationInFrames: Math.max(30, Number(p.totalFrames) || 180),
          fps: Number(p.fps) || 30,
          width: 1080,
          height: 1920,
        };
      }}
    />
  );
};
