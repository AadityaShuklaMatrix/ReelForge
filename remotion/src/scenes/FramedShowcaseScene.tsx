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

export const FramedShowcaseScene: React.FC<Props> = ({ scene, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);

  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.65 } });
  const floatY = Math.sin(frame * 0.06) * 8;
  const glareX = interpolate(frame % 75, [0, 75], [-420, 1220]);

  const frameData = scene.frame_data || { frame_kind: "browser", url_or_source: "featured.app", badge: null };
  const pillBg = palette.accent_color || "#FFD60A";
  const pillFg = contrastTextOn(pillBg);

  const hasBlur = Boolean(scene.media.blurSrc);
  const hasMedia = scene.media.kind !== "none" && scene.media.src;

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} />

      {/* Pre-baked blurred backdrop (zero live CSS blur cost!) */}
      {hasBlur && scene.media.blurSrc && scene.media.kind === "video" && (
        <AbsoluteFill style={{ opacity: 0.45 }}>
          <OffthreadVideo
            src={staticFile(scene.media.blurSrc)}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <AbsoluteFill style={{ background: "rgba(8,12,24,0.52)" }} />
        </AbsoluteFill>
      )}
      {hasBlur && scene.media.blurSrc && scene.media.kind === "image" && (
        <AbsoluteFill style={{ opacity: 0.45 }}>
          <Img
            src={staticFile(scene.media.blurSrc)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <AbsoluteFill style={{ background: "rgba(8,12,24,0.52)" }} />
        </AbsoluteFill>
      )}

      <AbsoluteFill
        style={{
          padding: "190px 104px 620px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 20,
        }}
      >
        {/* Scene Header */}
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {(frameData.badge || scene.subtext) && (
            <div
              style={{
                alignSelf: "flex-start",
                background: pillBg,
                color: pillFg,
                fontFamily: tokens.displayFont,
                fontSize: 26,
                fontWeight: 900,
                textTransform: "uppercase",
                letterSpacing: 1.2,
                padding: "8px 20px",
                borderRadius: 999,
                border: tokens.isLight ? "3px solid #111827" : "none",
              }}
            >
              {frameData.badge || scene.subtext}
            </div>
          )}
          <div
            style={{
              fontFamily: tokens.displayFont,
              fontSize: 54,
              fontWeight: 900,
              lineHeight: 1.08,
              color: tokens.bgIsLight && !hasBlur ? "#111827" : "#FFFFFF",
              textShadow: tokens.bgIsLight && !hasBlur ? "none" : "0 6px 20px rgba(0,0,0,0.55)",
            }}
          >
            {scene.headline}
          </div>
        </div>

        {/* Sleek Floating Browser / News / Quote Frame */}
        <div
          style={{
            position: "relative",
            width: "100%",
            borderRadius: tokens.cardRadius,
            border: `${tokens.borderWidth}px solid ${tokens.borderColor}`,
            background: tokens.isLight ? "#FFFFFF" : "#0F172A",
            boxShadow: tokens.cardShadow,
            overflow: "hidden",
            transform: `translateY(${(1 - pop) * 55 + floatY}px) scale(${0.9 + 0.1 * pop})`,
            opacity: pop,
          }}
        >
          {/* Chrome / Source Header Bar */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "16px 22px",
              background: tokens.isLight ? "#F1F5F9" : "#1E293B",
              borderBottom: `2px solid ${tokens.isLight ? "#CBD5E1" : "rgba(255,255,255,0.12)"}`,
            }}
          >
            <div style={{ width: 14, height: 14, borderRadius: 99, background: "#EF4444" }} />
            <div style={{ width: 14, height: 14, borderRadius: 99, background: "#F59E0B" }} />
            <div style={{ width: 14, height: 14, borderRadius: 99, background: "#22C55E" }} />
            <div
              style={{
                marginLeft: 12,
                flex: 1,
                background: tokens.isLight ? "#FFFFFF" : "rgba(0,0,0,0.35)",
                color: tokens.isLight ? "#334155" : "#E2E8F0",
                fontFamily: tokens.bodyFont,
                fontSize: 22,
                fontWeight: 700,
                padding: "6px 16px",
                borderRadius: 10,
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {frameData.url_or_source}
            </div>
          </div>

          {/* Inner Content Window */}
          <div style={{ position: "relative", width: "100%", height: 490, overflow: "hidden" }}>
            {hasMedia && scene.media.kind === "video" && scene.media.src ? (
              <OffthreadVideo
                src={staticFile(scene.media.src)}
                muted
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
            ) : hasMedia && scene.media.kind === "image" && scene.media.src ? (
              <Img
                src={staticFile(scene.media.src)}
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
            ) : (
              <div
                style={{
                  width: "100%",
                  height: "100%",
                  padding: "44px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                  gap: 20,
                  background: `linear-gradient(145deg, ${palette.bg_primary}, ${palette.bg_secondary})`,
                }}
              >
                <div
                  style={{
                    fontFamily: tokens.displayFont,
                    fontSize: 44,
                    fontWeight: 900,
                    color: palette.accent_color,
                    textTransform: "uppercase",
                  }}
                >
                  {frameData.frame_kind === "quote_card" ? "“KEY INSIGHT”" : frameData.url_or_source}
                </div>
                <div
                  style={{
                    fontFamily: tokens.bodyFont,
                    fontSize: 36,
                    fontWeight: 700,
                    lineHeight: 1.32,
                    color: "#FFFFFF",
                  }}
                >
                  {scene.narration.length > 130 ? `${scene.narration.slice(0, 127)}…` : scene.narration}
                </div>
              </div>
            )}

            {/* Subtle animated glass glare sweep */}
            <div
              style={{
                position: "absolute",
                top: 0,
                bottom: 0,
                width: 180,
                transform: `translateX(${glareX}px) skewX(-18deg)`,
                background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.16), transparent)",
                pointerEvents: "none",
              }}
            />
          </div>
        </div>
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
