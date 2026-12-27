import React from "react";
import { AbsoluteFill, Img, interpolate, OffthreadVideo, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CompiledScene, PaletteSpec, SkinType } from "../types";
import { MotionBackdrop } from "../components/MotionBackdrop";

interface Props {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
}

export const HookScene: React.FC<Props> = ({ scene, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);

  const badgePop = spring({ frame, fps, config: { damping: 12, stiffness: 260, mass: 0.55 } });
  const titlePop = spring({ frame: Math.max(0, frame - 3), fps, config: { damping: 13, stiffness: 220, mass: 0.65 } });
  const barWidth = interpolate(frame, [6, 24], [0, 260], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bgScale = interpolate(frame, [0, scene.durationFrames], [1.0, 1.09], { extrapolateRight: "clamp" });

  const hasMedia = scene.media.kind !== "none" && scene.media.src;
  const pillBg = palette.accent_color || "#FFD60A";
  const pillFg = contrastTextOn(pillBg);
  const titleInk = hasMedia ? "#FFFFFF" : tokens.isLight ? "#111827" : palette.text_color || "#FFFFFF";

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} />

      {hasMedia && scene.media.kind === "video" && scene.media.src && (
        <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
          <OffthreadVideo
            src={staticFile(scene.media.src)}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <AbsoluteFill
            style={{
              background: "linear-gradient(180deg, rgba(8,12,24,0.72) 0%, rgba(8,12,24,0.45) 48%, rgba(8,12,24,0.86) 100%)",
            }}
          />
        </AbsoluteFill>
      )}

      {hasMedia && scene.media.kind === "image" && scene.media.src && (
        <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
          <Img
            src={staticFile(scene.media.src)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <AbsoluteFill
            style={{
              background: "linear-gradient(180deg, rgba(8,12,24,0.72) 0%, rgba(8,12,24,0.45) 48%, rgba(8,12,24,0.86) 100%)",
            }}
          />
        </AbsoluteFill>
      )}

      {/* Centered Hook Stack strictly inside safe zone (top >= 220, bottom >= 460) */}
      <AbsoluteFill
        style={{
          padding: "240px 104px 480px 72px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: "flex-start",
          gap: 28,
        }}
      >
        {scene.subtext && (
          <div
            style={{
              transform: `scale(${0.6 + 0.4 * badgePop})`,
              background: pillBg,
              color: pillFg,
              fontFamily: tokens.displayFont,
              fontSize: 30,
              fontWeight: 900,
              letterSpacing: 1.5,
              textTransform: "uppercase",
              padding: "10px 24px",
              borderRadius: 999,
              border: tokens.isLight ? "4px solid #111827" : "none",
              boxShadow: tokens.isLight ? "6px 6px 0 #111827" : "0 12px 28px rgba(0,0,0,0.4)",
            }}
          >
            {scene.subtext}
          </div>
        )}

        <div
          style={{
            transform: `translateY(${(1 - titlePop) * 44}px) scale(${0.92 + 0.08 * titlePop})`,
            opacity: titlePop,
            fontFamily: tokens.displayFont,
            fontSize: scene.headline.length > 32 ? 72 : 84,
            fontWeight: 900,
            lineHeight: 1.06,
            color: titleInk,
            textShadow: hasMedia || !tokens.isLight ? "0 10px 32px rgba(0,0,0,0.65)" : "4px 4px 0 rgba(255,255,255,0.6)",
            maxWidth: "100%",
            wordBreak: "break-word",
          }}
        >
          {scene.headline}
        </div>

        <div
          style={{
            width: barWidth,
            height: 10,
            borderRadius: 99,
            background: pillBg,
            boxShadow: `0 0 24px ${pillBg}88`,
          }}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
