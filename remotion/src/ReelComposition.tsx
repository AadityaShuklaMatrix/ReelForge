import React from "react";
import { AbsoluteFill, Sequence, staticFile } from "remotion";
import { CaptionsOverlay } from "./components/CaptionsOverlay";
import { TransitionOverlay } from "./components/TransitionOverlay";
import { CtaOutroScene } from "./scenes/CtaOutroScene";
import {
  EditorialSplitScene,
  NewsHighlightScene,
  PortraitFlankScene,
  PortraitTrioScene,
} from "./scenes/DocumentaryScenes";
import {
  ChecklistScene,
  ContrastPivotScene,
  HackerNewsScene,
  SearchCtaScene,
  SocialPostScene,
  StepperScene,
  YouTubeProofScene,
} from "./scenes/EditorialCards";
import { FramedShowcaseScene } from "./scenes/FramedShowcaseScene";
import { HookScene } from "./scenes/HookScene";
import { MediaScene } from "./scenes/MediaScene";
import { StatSplitScene } from "./scenes/StatSplitScene";
import { CompiledScene, ReelRenderProps } from "./types";

const FontStyles: React.FC = () => (
  <style>{`
    @font-face {
      font-family: 'RF_Display';
      src: url('${staticFile("fonts/LuckiestGuy-Regular.ttf")}') format('truetype');
      font-weight: 400 900;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Bold';
      src: url('${staticFile("fonts/LilitaOne-Regular.ttf")}') format('truetype');
      font-weight: 400 900;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Body';
      src: url('${staticFile("fonts/Fredoka-Bold.ttf")}') format('truetype');
      font-weight: 400 900;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Inter';
      src: url('${staticFile("fonts/Inter-400.woff2")}') format('woff2');
      font-weight: 400 500;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Inter';
      src: url('${staticFile("fonts/Inter-700.woff2")}') format('woff2');
      font-weight: 600 900;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Serif';
      src: url('${staticFile("fonts/EBGaramond-400.woff2")}') format('woff2');
      font-weight: 400 500;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Serif';
      src: url('${staticFile("fonts/EBGaramond-700.woff2")}') format('woff2');
      font-weight: 600 900;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Mono';
      src: url('${staticFile("fonts/JetBrainsMono-400.woff2")}') format('woff2');
      font-weight: 400 500;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Mono';
      src: url('${staticFile("fonts/JetBrainsMono-700.woff2")}') format('woff2');
      font-weight: 600 900;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_Condensed';
      src: url('${staticFile("fonts/Anton-Regular.ttf")}') format('truetype');
      font-weight: 400 900;
      font-style: normal;
    }
    @font-face {
      font-family: 'RF_SerifItalic';
      src: url('${staticFile("fonts/EBGaramond-Italic.ttf")}') format('truetype');
      font-weight: 400 700;
      font-style: italic;
    }
  `}</style>
);

const renderScene = (scene: CompiledScene, props: ReelRenderProps) => {
  const common = {
    scene,
    skin: props.skin,
    palette: props.palette,
    canvasMode: props.canvasMode,
    visualGrammar: props.visualGrammar,
  };
  switch (scene.type) {
    case "hook":
      return <HookScene {...common} />;
    case "framed_showcase":
      return <FramedShowcaseScene {...common} />;
    case "stat_split":
      return <StatSplitScene {...common} />;
    case "checklist":
      return <ChecklistScene {...common} />;
    case "social_post":
      return <SocialPostScene {...common} />;
    case "hacker_news":
      return <HackerNewsScene {...common} />;
    case "youtube_proof":
      return <YouTubeProofScene {...common} />;
    case "stepper":
      return <StepperScene {...common} />;
    case "contrast_pivot":
      return <ContrastPivotScene {...common} />;
    case "search_cta":
      return <SearchCtaScene {...common} />;
    case "portrait_flank":
      return <PortraitFlankScene {...common} />;
    case "editorial_split":
      return <EditorialSplitScene {...common} />;
    case "news_highlight":
      return <NewsHighlightScene {...common} />;
    case "portrait_trio":
      return <PortraitTrioScene {...common} />;
    case "cta":
      return <CtaOutroScene scene={scene} skin={props.skin} palette={props.palette} visualGrammar={props.visualGrammar} />;
    case "media":
    default:
      return <MediaScene {...common} />;
  }
};

export const ReelComposition: React.FC<ReelRenderProps> = (props) => {
  const boundaryFrames = props.scenes.slice(1).map((s) => s.startFrame);
  const emphasisByScene: Record<string, string[]> = {};
  for (const s of props.scenes) {
    emphasisByScene[s.id] = s.emphasis_words || [];
  }

  return (
    <AbsoluteFill style={{ background: props.palette.bg_primary, overflow: "hidden" }}>
      <FontStyles />

      {props.scenes.map((scene) => (
        <Sequence
          key={scene.id}
          from={scene.startFrame}
          durationInFrames={scene.durationFrames}
          name={scene.id}
        >
          {renderScene(scene, props)}
        </Sequence>
      ))}

      <TransitionOverlay
        boundaryFrames={boundaryFrames}
        style={props.transitionStyle}
        accentColor={props.palette.accent_color}
      />

      <CaptionsOverlay
        chunks={props.captionChunks}
        captionStyle={props.captionStyle}
        skin={props.skin}
        palette={props.palette}
        emphasisByScene={emphasisByScene}
      />
    </AbsoluteFill>
  );
};