import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { MotionBackdrop } from "../components/MotionBackdrop";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CompiledScene, PaletteSpec, SkinType, VisualGrammar } from "../types";

interface Props {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
  visualGrammar?: VisualGrammar;
}

export const CtaOutroScene: React.FC<Props> = ({ scene, skin, palette, visualGrammar }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const isCinema = visualGrammar?.surface_style === "pure_black_cinema";

  const cardIn = spring({ frame, fps, config: { damping: 12, stiffness: 230, mass: 0.6 } });
  const pulse = 1 + Math.sin(frame * 0.22) * 0.035;
  const bgZoom = interpolate(frame, [0, scene.durationFrames], [1.0, 1.08], { extrapolateRight: "clamp" });

  const accent = palette.accent_color || "#FFD60A";
  const accentInk = contrastTextOn(accent);

  // Pure Black Cinema Closing Title Slam (e.g. "THIS IS THE SILICON VALLEY" / "GAY MAFIA" over dimmed archival photo)
  if (isCinema) {
    const cleanHeadline = scene.headline.replace(/\*/g, "").toUpperCase();
    return (
      <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
        {scene.media.src && (
          <AbsoluteFill style={{ transform: `scale(${bgZoom})` }}>
            <Img
              src={staticFile(scene.media.src)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "50% 25%",
                filter: "grayscale(100%) contrast(1.15) brightness(0.26)",
              }}
            />
          </AbsoluteFill>
        )}

        <AbsoluteFill
          style={{
            padding: "220px 104px 360px 64px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            textAlign: "center",
            gap: 20,
          }}
        >
          {scene.subtext && (
            <div
              style={{
                fontFamily: "'RF_Mono', monospace",
                fontSize: 24,
                letterSpacing: 4.5,
                textTransform: "uppercase",
                color: "rgba(255,255,255,0.72)",
                opacity: cardIn,
              }}
            >
              {scene.subtext}
            </div>
          )}

          <div
            style={{
              fontFamily: "'RF_Condensed', 'RF_Inter', Impact, sans-serif",
              fontSize: cleanHeadline.length > 18 ? 116 : 158,
              lineHeight: 0.94,
              letterSpacing: 2,
              color: "#FFFFFF",
              textShadow: "0 12px 48px rgba(0,0,0,0.95)",
              transform: `scale(${0.86 + 0.14 * cardIn})`,
              opacity: cardIn,
            }}
          >
            {cleanHeadline}
          </div>

          {scene.footnote && (
            <div
              style={{
                marginTop: 18,
                fontFamily: "'RF_Mono', monospace",
                fontSize: 20,
                letterSpacing: 3,
                textTransform: "uppercase",
                color: "rgba(255,255,255,0.45)",
                opacity: cardIn,
              }}
            >
              {scene.footnote}
            </div>
          )}
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} />

      <AbsoluteFill
        style={{
          padding: "200px 104px 540px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: "center",
          gap: 32,
          textAlign: "center",
        }}
      >
        <div
          style={{
            width: "100%",
            background: tokens.cardBg,
            borderRadius: tokens.cardRadius,
            border: `${tokens.borderWidth}px solid ${tokens.borderColor}`,
            boxShadow: tokens.cardShadow,
            padding: "52px 38px",
            transform: `scale(${0.84 + 0.16 * cardIn})`,
            opacity: cardIn,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 28,
          }}
        >
          {scene.subtext && (
            <div
              style={{
                background: accent,
                color: accentInk,
                fontFamily: tokens.displayFont,
                fontSize: 28,
                fontWeight: 900,
                textTransform: "uppercase",
                letterSpacing: 1.4,
                padding: "8px 24px",
                borderRadius: 999,
              }}
            >
              {scene.subtext}
            </div>
          )}

          <div
            style={{
              fontFamily: tokens.displayFont,
              fontSize: 60,
              fontWeight: 800,
              lineHeight: 1.08,
              color: tokens.inkColor,
            }}
          >
            {scene.headline.replace(/\*/g, "")}
          </div>

          <div style={{ display: "flex", gap: 18, marginTop: 8 }}>
            <div
              style={{
                transform: `scale(${pulse})`,
                background: accent,
                color: accentInk,
                fontFamily: tokens.displayFont,
                fontSize: 30,
                fontWeight: 800,
                padding: "16px 32px",
                borderRadius: 18,
                border: tokens.isLight ? `2px solid ${tokens.borderColor}` : "none",
                boxShadow: tokens.cardShadow,
              }}
            >
              FOLLOW
            </div>
            <div
              style={{
                background: tokens.isLight ? "#1A1A1A" : "rgba(255,255,255,0.14)",
                color: "#FFFFFF",
                fontFamily: tokens.displayFont,
                fontSize: 30,
                fontWeight: 800,
                padding: "16px 32px",
                borderRadius: 18,
                border: "2px solid rgba(255,255,255,0.22)",
              }}
            >
              SAVE & SHARE
            </div>
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
