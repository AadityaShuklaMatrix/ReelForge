import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { getSkinTokens } from "../skins";
import { CanvasModeType, PaletteSpec, SkinType, VisualGrammar } from "../types";

interface Props {
  skin: SkinType;
  palette: PaletteSpec;
  canvasMode?: CanvasModeType;
  visualGrammar?: VisualGrammar;
}

export const MotionBackdrop: React.FC<Props> = ({ skin, palette, canvasMode, visualGrammar }) => {
  const frame = useCurrentFrame();
  const tokens = getSkinTokens(skin, palette);
  if (visualGrammar?.surface_style === "pure_black_cinema") {
    return <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }} />;
  }
  const isPaper =
    visualGrammar?.surface_style === "warm_grid_paper" ||
    canvasMode === "framed_paper" ||
    (skin === "editorial" && tokens.bgIsLight);
  const driftX = Math.sin(frame * 0.025) * 32;
  const driftY = Math.cos(frame * 0.02) * 24;
  const rotDeg = (frame * 0.25) % 360;

  if (isPaper) {
    return (
      <AbsoluteFill
        style={{
          background: palette.bg_primary || "#F7F4EF",
          overflow: "hidden",
        }}
      >
        {/* Clean editorial graph-paper grid */}
        <svg width="1080" height="1920" style={{ position: "absolute", inset: 0, opacity: 0.065 }}>
          <defs>
            <pattern id="rfPaperGrid" width="56" height="56" patternUnits="userSpaceOnUse">
              <path d="M 56 0 L 0 0 0 56" fill="none" stroke="#1A1A1A" strokeWidth="1.2" />
            </pattern>
          </defs>
          <rect width="1080" height="1920" fill="url(#rfPaperGrid)" />
        </svg>
        {/* Subtle warm paper vignette */}
        <AbsoluteFill
          style={{
            background:
              "radial-gradient(circle at 50% 42%, transparent 55%, rgba(26,22,16,0.045) 100%)",
          }}
        />
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(155deg, ${palette.bg_primary} 0%, ${palette.bg_secondary} 100%)`,
        overflow: "hidden",
      }}
    >
      {/* Subtle ambient glow orbs */}
      <div
        style={{
          position: "absolute",
          width: 780,
          height: 780,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${palette.accent_color}2e 0%, transparent 68%)`,
          top: -160 + driftY,
          left: -140 + driftX,
        }}
      />
      <div
        style={{
          position: "absolute",
          width: 720,
          height: 720,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${palette.highlight_color}22 0%, transparent 68%)`,
          bottom: -140 - driftY,
          right: -120 - driftX,
        }}
      />

      {tokens.backdropPattern === "sunburst" && (
        <svg
          width={1800}
          height={1800}
          viewBox="-900 -900 1800 1800"
          style={{
            position: "absolute",
            left: 540 - 900,
            top: 960 - 900,
            transform: `rotate(${rotDeg}deg)`,
            opacity: 0.14,
          }}
        >
          {Array.from({ length: 18 }).map((_, i) => {
            const a1 = (i * 20 * Math.PI) / 180;
            const a2 = ((i * 20 + 9) * Math.PI) / 180;
            const x1 = Math.cos(a1) * 1400;
            const y1 = Math.sin(a1) * 1400;
            const x2 = Math.cos(a2) * 1400;
            const y2 = Math.sin(a2) * 1400;
            return (
              <polygon
                key={i}
                points={`0,0 ${x1.toFixed(1)},${y1.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`}
                fill={palette.accent_color}
              />
            );
          })}
        </svg>
      )}

      {tokens.backdropPattern === "grid" && (
        <svg width="1080" height="1920" style={{ position: "absolute", inset: 0, opacity: 0.08 }}>
          <defs>
            <pattern id="rfGrid" width="72" height="72" patternUnits="userSpaceOnUse">
              <path d="M 72 0 L 0 0 0 72" fill="none" stroke={tokens.bgIsLight ? "#1A1A1A" : "#FFFFFF"} strokeWidth="1.5" />
            </pattern>
          </defs>
          <rect width="1080" height="1920" fill="url(#rfGrid)" />
        </svg>
      )}

      {tokens.backdropPattern === "dots" && (
        <svg width="1080" height="1920" style={{ position: "absolute", inset: 0, opacity: 0.12 }}>
          <defs>
            <pattern id="rfDots" width="48" height="48" patternUnits="userSpaceOnUse">
              <circle cx="24" cy="24" r="2.2" fill={tokens.bgIsLight ? "#1A1A1A" : "#FFFFFF"} />
            </pattern>
          </defs>
          <rect width="1080" height="1920" fill="url(#rfDots)" />
        </svg>
      )}
    </AbsoluteFill>
  );
};