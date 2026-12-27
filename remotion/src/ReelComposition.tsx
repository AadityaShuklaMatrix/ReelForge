import React from "react";
import { AbsoluteFill, Sequence, staticFile } from "remotion";
import { CaptionsOverlay } from "./components/CaptionsOverlay";
import { TransitionOverlay } from "./components/TransitionOverlay";
import { CtaOutroScene } from "./scenes/CtaOutroScene";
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
  `}</style>
);

const renderScene = (scene: CompiledScene, props: ReelRenderProps) => {
  switch (scene.type) {
    case "hook":
      return <HookScene scene={scene} skin={props.skin} palette={props.palette} />;
    case "framed_showcase":
      return <FramedShowcaseScene scene={scene} skin={props.skin} palette={props.palette} />;
    case "stat_split":
      return <StatSplitScene scene={scene} skin={props.skin} palette={props.palette} />;
    case "cta":
      return <CtaOutroScene scene={scene} skin={props.skin} palette={props.palette} />;
    case "media":
    default:
      return <MediaScene scene={scene} skin={props.skin} palette={props.palette} />;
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
