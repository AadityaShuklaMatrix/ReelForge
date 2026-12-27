import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { getSkinTokens } from "../skins";
import { PaletteSpec, SkinType } from "../types";

interface Props {
  skin: SkinType;
  palette: PaletteSpec;
}

export const MotionBackdrop: React.FC<Props> = ({ skin, palette }) => {
  const frame = useCurrentFrame();
  const tokens = getSkinTokens(skin, palette);
  const driftX = Math.sin(frame * 0.025) * 32;
  const driftY = Math.cos(frame * 0.02) * 24;
  const rotDeg = (frame * 0.25) % 360;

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

      {/* Lightweight SVG pattern — fast in headless Chromium (no heavy CSS filters) */}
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
              <path d="M 72 0 L 0 0 0 72" fill="none" stroke="#FFFFFF" strokeWidth="1.5" />
            </pattern>
          </defs>
          <rect width="1080" height="1920" fill="url(#rfGrid)" />
        </svg>
      )}

      {tokens.backdropPattern === "dots" && (
        <svg width="1080" height="1920" style={{ position: "absolute", inset: 0, opacity: 0.12 }}>
          <defs>
            <pattern id="rfDots" width="48" height="48" patternUnits="userSpaceOnUse">
              <circle cx="24" cy="24" r="2.2" fill="#FFFFFF" />
            </pattern>
          </defs>
          <rect width="1080" height="1920" fill="url(#rfDots)" />
        </svg>
      )}
    </AbsoluteFill>
  );
};
