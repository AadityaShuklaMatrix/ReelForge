import React from "react";
import { AbsoluteFill, Img, interpolate, OffthreadVideo, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BrandIcon } from "../components/BrandIcons";
import { MotionBackdrop } from "../components/MotionBackdrop";
import { EditorialFootnote, RichHeadline } from "../components/RichHeadline";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CanvasModeType, CompiledScene, PaletteSpec, SkinType, VisualGrammar } from "../types";

interface Props {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
  canvasMode?: CanvasModeType;
  visualGrammar?: VisualGrammar;
}

export const HookScene: React.FC<Props> = ({ scene, skin, palette, canvasMode, visualGrammar }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const isCinema = visualGrammar?.surface_style === "pure_black_cinema";
  const isPaper = !isCinema && canvasMode === "framed_paper";

  const badgePop = spring({ frame, fps, config: { damping: 12, stiffness: 260, mass: 0.55 } });
  const titlePop = spring({ frame: Math.max(0, frame - 2), fps, config: { damping: 13, stiffness: 220, mass: 0.65 } });
  const barWidth = interpolate(frame, [6, 24], [0, 260], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bgScale = interpolate(frame, [0, scene.durationFrames], [1.0, 1.07], { extrapolateRight: "clamp" });

  const hasMedia = scene.media.kind !== "none" && scene.media.src;
  const pillBg = palette.accent_color || "#FFD60A";
  const pillFg = contrastTextOn(pillBg);
  const titleInk = hasMedia && !isPaper ? "#FFFFFF" : tokens.inkColor;

  // Pure Black Cinema Documentary Hook: Archival B&W visual + clean editorial serif/condensed opening!
  if (isCinema) {
    return (
      <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
        {hasMedia && scene.media.src && (
          <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
            {scene.media.kind === "video" ? (
              <OffthreadVideo
                src={staticFile(scene.media.src)}
                muted
                style={{ width: "100%", height: "100%", objectFit: "cover", filter: "grayscale(100%) contrast(1.12) brightness(0.62)" }}
              />
            ) : (
              <Img
                src={staticFile(scene.media.src)}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: "50% 20%",
                  filter: "grayscale(100%) contrast(1.12) brightness(0.62)",
                }}
              />
            )}
            <AbsoluteFill
              style={{
                background: "linear-gradient(180deg, rgba(0,0,0,0.68) 0%, rgba(0,0,0,0.22) 45%, rgba(0,0,0,0.88) 100%)",
              }}
            />
          </AbsoluteFill>
        )}

        <AbsoluteFill
          style={{
            padding: "240px 104px 380px 64px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            textAlign: "center",
            gap: 24,
          }}
        >
          {scene.subtext && (
            <div
              style={{
                fontFamily: "'RF_Mono', monospace",
                fontSize: 20,
                letterSpacing: 3.4,
                textTransform: "uppercase",
                color: "rgba(255,255,255,0.62)",
                opacity: badgePop,
              }}
            >
              {scene.subtext}
            </div>
          )}
          <div
            style={{
              fontFamily: "'RF_SerifItalic', 'RF_Serif', Georgia, serif",
              fontStyle: "italic",
              fontSize: scene.headline.length > 34 ? 64 : 78,
              lineHeight: 1.16,
              color: "#FFFFFF",
              textShadow: "0 8px 34px rgba(0,0,0,0.92)",
              transform: `translateY(${(1 - titlePop) * 24}px)`,
              opacity: titlePop,
            }}
          >
            {scene.headline.replace(/\*/g, "")}
          </div>
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  // Editorial Framed-Paper Hook: Top inline-highlighted headline + crisp bordered hero card + brand footer pill!
  if (isPaper) {
    return (
      <AbsoluteFill>
        <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
        <AbsoluteFill
          style={{
            padding: "215px 96px 435px 72px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "flex-start",
            alignItems: "center",
            gap: 24,
          }}
        >
          <div style={{ width: "100%", opacity: titlePop, transform: `translateY(${(1 - titlePop) * 18}px)` }}>
            <RichHeadline text={scene.headline} accentColor={pillBg} tokens={tokens} fontSize={54} />
          </div>

          {hasMedia && scene.media.src ? (
            <div
              style={{
                width: "100%",
                height: 520,
                borderRadius: 22,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                overflow: "hidden",
                background: "#111827",
                transform: `scale(${0.93 + 0.07 * titlePop})`,
                opacity: titlePop,
              }}
            >
              {scene.media.kind === "video" ? (
                <OffthreadVideo
                  src={staticFile(scene.media.src)}
                  muted
                  style={{ width: "100%", height: "100%", objectFit: "cover" }}
                />
              ) : (
                <Img
                  src={staticFile(scene.media.src)}
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "cover",
                    objectPosition: "top",
                    transform: `scale(${bgScale})`,
                  }}
                />
              )}
            </div>
          ) : (
            <div
              style={{
                width: "100%",
                background: tokens.cardBg,
                borderRadius: 22,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                padding: "56px 40px",
                textAlign: "center",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 20,
                transform: `scale(${0.92 + 0.08 * titlePop})`,
                opacity: titlePop,
              }}
            >
              <BrandIcon brand={scene.brand_icon} logoSrc={scene.media.proofData?.brandLogoSrc} size={76} />
              {scene.subtext && (
                <div style={{ fontFamily: tokens.displayFont, fontSize: 48, fontWeight: 700, color: tokens.inkColor }}>
                  {scene.subtext}
                </div>
              )}
            </div>
          )}

          {(scene.proof_banner || scene.subtext) && (
            <div
              style={{
                width: "100%",
                background: "#FFFFFF",
                borderRadius: 18,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                padding: "20px 26px",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 16,
                transform: `translateY(${(1 - badgePop) * 20}px)`,
                opacity: badgePop,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
                <BrandIcon brand={scene.brand_icon} logoSrc={scene.media.proofData?.brandLogoSrc} size={46} />
                <div style={{ fontFamily: tokens.displayFont, fontSize: 32, fontWeight: 700, color: "#111827" }}>
                  {scene.proof_banner || scene.subtext}
                </div>
              </div>
              {scene.proof_banner && scene.subtext && (
                <div style={{ fontFamily: tokens.monoFont, fontSize: 22, color: "#64748B", fontWeight: 600 }}>
                  {scene.subtext}
                </div>
              )}
            </div>
          )}

          <EditorialFootnote text={scene.footnote} tokens={tokens} />
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />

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
            maxWidth: "100%",
          }}
        >
          <RichHeadline
            text={scene.headline}
            accentColor={pillBg}
            tokens={tokens}
            color={titleInk}
            fontSize={scene.headline.length > 32 ? 68 : 80}
            align="left"
          />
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