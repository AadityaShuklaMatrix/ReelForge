import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { MotionBackdrop } from "../components/MotionBackdrop";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CompiledScene, PaletteSpec, SkinType } from "../types";

interface Props {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
}

export const CtaOutroScene: React.FC<Props> = ({ scene, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);

  const cardIn = spring({ frame, fps, config: { damping: 12, stiffness: 230, mass: 0.6 } });
  const pulse = 1 + Math.sin(frame * 0.22) * 0.035;

  const accent = palette.accent_color || "#FFD60A";
  const accentInk = contrastTextOn(accent);

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} />

      <AbsoluteFill
        style={{
          padding: "240px 104px 480px 64px",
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
              fontSize: 64,
              fontWeight: 900,
              lineHeight: 1.08,
              color: tokens.isLight ? "#111827" : "#FFFFFF",
            }}
          >
            {scene.headline}
          </div>

          <div style={{ display: "flex", gap: 18, marginTop: 8 }}>
            <div
              style={{
                transform: `scale(${pulse})`,
                background: accent,
                color: accentInk,
                fontFamily: tokens.displayFont,
                fontSize: 32,
                fontWeight: 900,
                padding: "16px 32px",
                borderRadius: 18,
                border: tokens.isLight ? "4px solid #111827" : "none",
                boxShadow: tokens.isLight ? "6px 6px 0 #111827" : "0 12px 26px rgba(0,0,0,0.4)",
              }}
            >
              FOLLOW
            </div>
            <div
              style={{
                background: tokens.isLight ? "#111827" : "rgba(255,255,255,0.14)",
                color: "#FFFFFF",
                fontFamily: tokens.displayFont,
                fontSize: 32,
                fontWeight: 900,
                padding: "16px 32px",
                borderRadius: 18,
                border: `2px solid rgba(255,255,255,0.22)`,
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
