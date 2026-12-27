import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { CalloutBadge } from "../components/CalloutBadge";
import { MotionBackdrop } from "../components/MotionBackdrop";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CompiledScene, PaletteSpec, SkinType } from "../types";

interface Props {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
}

export const StatSplitScene: React.FC<Props> = ({ scene, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const stat = scene.stat_data || { big_value: "10X", label: scene.headline };

  const slam = spring({ frame: Math.max(0, frame - 2), fps, config: { damping: 11, stiffness: 250, mass: 0.6 } });
  const rightIn = spring({ frame: Math.max(0, frame - 10), fps, config: { damping: 13, stiffness: 220, mass: 0.6 } });
  const barPct = interpolate(frame, [6, 30], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const accent = palette.accent_color || "#FFD60A";
  const accentInk = contrastTextOn(accent);
  const hasCompare = Boolean(stat.compare_left && stat.compare_right);

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} />

      <AbsoluteFill
        style={{
          padding: "200px 104px 540px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 28,
        }}
      >
        {scene.subtext && (
          <div
            style={{
              alignSelf: "flex-start",
              background: accent,
              color: accentInk,
              fontFamily: tokens.displayFont,
              fontSize: 28,
              fontWeight: 900,
              textTransform: "uppercase",
              letterSpacing: 1.2,
              padding: "8px 22px",
              borderRadius: 999,
              border: tokens.isLight ? "3px solid #111827" : "none",
            }}
          >
            {scene.subtext}
          </div>
        )}

        {hasCompare ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
            <div
              style={{
                fontFamily: tokens.displayFont,
                fontSize: 52,
                fontWeight: 900,
                lineHeight: 1.1,
                color: tokens.bgIsLight ? "#111827" : "#FFFFFF",
                textShadow: tokens.bgIsLight ? "none" : "0 6px 20px rgba(0,0,0,0.5)",
              }}
            >
              {scene.headline}
            </div>

            {/* Top / Before Card */}
            <div
              style={{
                transform: `translateX(${(1 - slam) * -80}px)`,
                opacity: slam,
                background: tokens.isLight ? "#F8FAFC" : "rgba(255,255,255,0.08)",
                borderRadius: tokens.cardRadius,
                border: `${tokens.borderWidth}px solid ${tokens.isLight ? "#111827" : "rgba(255,255,255,0.18)"}`,
                padding: "30px 32px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <div style={{ fontFamily: tokens.bodyFont, fontSize: 34, fontWeight: 800, color: tokens.isLight ? "#475569" : "#CBD5E1" }}>
                {stat.compare_left}
              </div>
              <div style={{ fontFamily: tokens.displayFont, fontSize: 54, fontWeight: 900, color: tokens.isLight ? "#111827" : "#FFFFFF" }}>
                {stat.compare_left_val || "OLD"}
              </div>
            </div>

            {/* Bottom / After Winner Card */}
            <div
              style={{
                transform: `translateX(${(1 - rightIn) * 80}px) scale(${0.95 + 0.05 * rightIn})`,
                opacity: rightIn,
                background: accent,
                borderRadius: tokens.cardRadius,
                border: `${tokens.borderWidth}px solid ${tokens.isLight ? "#111827" : "#FFFFFF"}`,
                boxShadow: tokens.cardShadow,
                padding: "36px 32px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <div style={{ fontFamily: tokens.bodyFont, fontSize: 36, fontWeight: 900, color: accentInk }}>
                {stat.compare_right}
              </div>
              <div style={{ fontFamily: tokens.displayFont, fontSize: 64, fontWeight: 900, color: accentInk }}>
                {stat.compare_right_val || stat.big_value}
              </div>
            </div>
          </div>
        ) : (
          <div
            style={{
              background: tokens.cardBg,
              borderRadius: tokens.cardRadius,
              border: `${tokens.borderWidth}px solid ${tokens.borderColor}`,
              boxShadow: tokens.cardShadow,
              padding: "52px 42px",
              transform: `scale(${0.75 + 0.25 * slam})`,
              opacity: slam,
              display: "flex",
              flexDirection: "column",
              gap: 22,
            }}
          >
            <div
              style={{
                fontFamily: tokens.displayFont,
                fontSize: stat.big_value.length > 6 ? 104 : 138,
                fontWeight: 900,
                lineHeight: 0.98,
                color: accent,
                textShadow: tokens.isLight ? "5px 5px 0 #111827" : `0 12px 36px ${accent}55`,
              }}
            >
              {stat.big_value}
            </div>
            <div
              style={{
                fontFamily: tokens.bodyFont,
                fontSize: 40,
                fontWeight: 800,
                lineHeight: 1.2,
                color: tokens.bgIsLight ? "#111827" : "#FFFFFF",
                textShadow: tokens.bgIsLight ? "none" : "0 6px 20px rgba(0,0,0,0.5)",
              }}
            >
              {stat.label || scene.headline}
            </div>
            <div
              style={{
                width: "100%",
                height: 16,
                borderRadius: 99,
                background: tokens.isLight ? "#E2E8F0" : "rgba(255,255,255,0.12)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: `${barPct}%`,
                  height: "100%",
                  borderRadius: 99,
                  background: accent,
                }}
              />
            </div>
          </div>
        )}
      </AbsoluteFill>

      <CalloutBadge
        callout={scene.callout}
        triggerFrame={scene.calloutTriggerFrame}
        skin={skin}
        palette={palette}
      />
    </AbsoluteFill>
  );
};
