import React from "react";
import { AbsoluteFill, Img, interpolate, OffthreadVideo, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CalloutBadge } from "../components/CalloutBadge";
import { MotionBackdrop } from "../components/MotionBackdrop";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CompiledScene, PaletteSpec, SkinType } from "../types";

interface Props {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
}

export const MediaScene: React.FC<Props> = ({ scene, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);

  const hasMedia = scene.media.kind !== "none" && scene.media.src;
  const zoom = interpolate(frame, [0, scene.durationFrames], [1.0, 1.1], { extrapolateRight: "clamp" });
  const panX = interpolate(frame, [0, scene.durationFrames], [-14, 14], { extrapolateRight: "clamp" });
  const cardIn = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.6 } });

  const pillBg = palette.accent_color || "#FFD60A";
  const pillFg = contrastTextOn(pillBg);

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} />

      {hasMedia && scene.media.kind === "video" && scene.media.src && (
        <AbsoluteFill>
          <OffthreadVideo
            src={staticFile(scene.media.src)}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <AbsoluteFill
            style={{
              background:
                "linear-gradient(180deg, rgba(6,10,20,0.68) 0%, rgba(6,10,20,0.08) 32%, rgba(6,10,20,0.12) 62%, rgba(6,10,20,0.82) 100%)",
            }}
          />
        </AbsoluteFill>
      )}

      {hasMedia && scene.media.kind === "image" && scene.media.src && (
        <AbsoluteFill style={{ transform: `scale(${zoom}) translateX(${panX}px)` }}>
          <Img
            src={staticFile(scene.media.src)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <AbsoluteFill
            style={{
              background:
                "linear-gradient(180deg, rgba(6,10,20,0.68) 0%, rgba(6,10,20,0.08) 32%, rgba(6,10,20,0.12) 62%, rgba(6,10,20,0.82) 100%)",
            }}
          />
        </AbsoluteFill>
      )}

      {/* If full-bleed media exists, keep a sleek top headline card so the visual breathes;
          if pure motion_graphic, render a bold editorial focal card in the upper-middle safe zone */}
      {hasMedia ? (
        <div
          style={{
            position: "absolute",
            top: 210,
            left: 64,
            right: 116,
            transform: `translateY(${(1 - cardIn) * -28}px)`,
            opacity: cardIn,
            display: "flex",
            flexDirection: "column",
            alignItems: "flex-start",
            gap: 12,
          }}
        >
          {scene.subtext && (
            <div
              style={{
                background: pillBg,
                color: pillFg,
                fontFamily: tokens.bodyFont,
                fontSize: 24,
                fontWeight: 800,
                textTransform: "uppercase",
                letterSpacing: 1.2,
                padding: "6px 18px",
                borderRadius: 999,
              }}
            >
              {scene.subtext}
            </div>
          )}
          <div
            style={{
              background: "rgba(10, 14, 26, 0.76)",
              border: `2px solid rgba(255,255,255,0.16)`,
              borderRadius: 20,
              padding: "16px 24px",
              fontFamily: tokens.displayFont,
              fontSize: 42,
              fontWeight: 900,
              lineHeight: 1.12,
              color: "#FFFFFF",
              boxShadow: "0 16px 40px rgba(0,0,0,0.45)",
            }}
          >
            {scene.headline}
          </div>
        </div>
      ) : (
        <AbsoluteFill
          style={{
            padding: "240px 110px 480px 70px",
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
          }}
        >
          <div
            style={{
              width: "100%",
              transform: `scale(${0.86 + 0.14 * cardIn})`,
              opacity: cardIn,
              background: tokens.cardBg,
              borderRadius: tokens.cardRadius,
              border: `${tokens.borderWidth}px solid ${tokens.borderColor}`,
              boxShadow: tokens.cardShadow,
              padding: "46px 40px",
              display: "flex",
              flexDirection: "column",
              gap: 20,
            }}
          >
            {scene.subtext && (
              <div
                style={{
                  alignSelf: "flex-start",
                  background: pillBg,
                  color: pillFg,
                  fontFamily: tokens.bodyFont,
                  fontSize: 26,
                  fontWeight: 900,
                  textTransform: "uppercase",
                  letterSpacing: 1.2,
                  padding: "8px 20px",
                  borderRadius: 999,
                }}
              >
                {scene.subtext}
              </div>
            )}
            <div
              style={{
                fontFamily: tokens.displayFont,
                fontSize: 64,
                fontWeight: 900,
                lineHeight: 1.1,
                color: tokens.isLight ? "#111827" : "#FFFFFF",
              }}
            >
              {scene.headline}
            </div>
          </div>
        </AbsoluteFill>
      )}

      {/* Word-locked Callout Pop Badge (offset cleanly below top header if full media) */}
      <div style={{ position: "absolute", inset: 0, transform: hasMedia ? "translateY(190px)" : "none" }}>
        <CalloutBadge
          callout={scene.callout}
          triggerFrame={scene.calloutTriggerFrame}
          skin={skin}
          palette={palette}
        />
      </div>
    </AbsoluteFill>
  );
};
