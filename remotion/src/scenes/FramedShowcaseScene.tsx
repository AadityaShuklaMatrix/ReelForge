import React from "react";
import { AbsoluteFill, Img, interpolate, OffthreadVideo, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BrandIcon } from "../components/BrandIcons";
import { CalloutBadge } from "../components/CalloutBadge";
import { MotionBackdrop } from "../components/MotionBackdrop";
import { EditorialFootnote, RichHeadline } from "../components/RichHeadline";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CanvasModeType, CompiledScene, PaletteSpec, SkinType } from "../types";

interface Props {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
  canvasMode?: CanvasModeType;
}

export const FramedShowcaseScene: React.FC<Props> = ({ scene, skin, palette, canvasMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const isPaper = canvasMode === "framed_paper";

  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.65 } });
  const floatY = isPaper ? 0 : Math.sin(frame * 0.06) * 8;
  const glareX = interpolate(frame % 75, [0, 75], [-420, 1220]);

  const frameData = scene.frame_data || { frame_kind: "browser", url_or_source: "featured.app", badge: null };
  const pillBg = palette.accent_color || "#FFD60A";
  const pillFg = contrastTextOn(pillBg);

  const hasBlur = !isPaper && Boolean(scene.media.blurSrc);
  const hasMedia = scene.media.kind !== "none" && scene.media.src;

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />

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
          padding: isPaper ? "215px 96px 435px 72px" : "190px 104px 620px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: isPaper ? "flex-start" : "center",
          gap: 22,
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {!isPaper && (frameData.badge || scene.subtext) && (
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
          <RichHeadline
            text={scene.headline}
            accentColor={pillBg}
            tokens={tokens}
            color={hasBlur ? "#FFFFFF" : tokens.inkColor}
            fontSize={52}
            align={isPaper ? "center" : "left"}
          />
        </div>

        <div
          style={{
            position: "relative",
            width: "100%",
            borderRadius: tokens.cardRadius,
            border: `${tokens.borderWidth}px solid ${tokens.borderColor}`,
            background: tokens.isLight ? "#FFFFFF" : "#0F172A",
            boxShadow: tokens.cardShadow,
            overflow: "hidden",
            transform: `translateY(${(1 - pop) * 40 + floatY}px) scale(${0.92 + 0.08 * pop})`,
            opacity: pop,
          }}
        >
          {/* Chrome / Source Header Bar */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "14px 20px",
              background: tokens.isLight ? "#F8FAFC" : "#1E293B",
              borderBottom: `2px solid ${tokens.isLight ? "#E2E8F0" : "rgba(255,255,255,0.12)"}`,
            }}
          >
            <div style={{ width: 12, height: 12, borderRadius: 99, background: "#EF4444" }} />
            <div style={{ width: 12, height: 12, borderRadius: 99, background: "#F59E0B" }} />
            <div style={{ width: 12, height: 12, borderRadius: 99, background: "#22C55E" }} />
            <div
              style={{
                marginLeft: 10,
                flex: 1,
                background: tokens.isLight ? "#FFFFFF" : "rgba(0,0,0,0.35)",
                color: tokens.isLight ? "#334155" : "#E2E8F0",
                fontFamily: tokens.monoFont,
                fontSize: 21,
                fontWeight: 600,
                padding: "5px 14px",
                borderRadius: 10,
                border: tokens.isLight ? "1px solid #E2E8F0" : "none",
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {frameData.url_or_source}
            </div>
          </div>

          <div style={{ position: "relative", width: "100%", height: isPaper ? 470 : 490, overflow: "hidden" }}>
            {hasMedia && scene.media.kind === "video" && scene.media.src ? (
              <OffthreadVideo
                src={staticFile(scene.media.src)}
                muted
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
            ) : hasMedia && scene.media.kind === "image" && scene.media.src ? (
              <Img
                src={staticFile(scene.media.src)}
                style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "top" }}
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
                  background: isPaper ? "#111827" : `linear-gradient(145deg, ${palette.bg_primary}, ${palette.bg_secondary})`,
                }}
              >
                <div style={{ fontFamily: tokens.monoFont, fontSize: 30, fontWeight: 700, color: palette.accent_color }}>
                  {frameData.url_or_source}
                </div>
                <div style={{ fontFamily: tokens.bodyFont, fontSize: 34, fontWeight: 600, lineHeight: 1.35, color: "#FFFFFF" }}>
                  {scene.narration.length > 130 ? `${scene.narration.slice(0, 127)}…` : scene.narration}
                </div>
              </div>
            )}

            {!isPaper && (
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
            )}
          </div>
        </div>

        {(scene.proof_banner || (isPaper && frameData.badge)) && (
          <div
            style={{
              width: "100%",
              background: pillBg,
              color: pillFg,
              borderRadius: 16,
              border: `2px solid ${tokens.borderColor}`,
              boxShadow: tokens.cardShadow,
              padding: "20px 26px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 14,
              opacity: pop,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
              <BrandIcon brand={scene.brand_icon} logoSrc={scene.media.proofData?.brandLogoSrc} size={38} />
              <div style={{ fontFamily: tokens.displayFont, fontSize: 30, fontWeight: 700 }}>
                {scene.proof_banner || frameData.url_or_source}
              </div>
            </div>
            {frameData.badge && (
              <div style={{ fontFamily: tokens.monoFont, fontSize: 22, fontWeight: 700, opacity: 0.82 }}>
                {frameData.badge}
              </div>
            )}
          </div>
        )}

        <EditorialFootnote text={scene.footnote} tokens={tokens} />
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