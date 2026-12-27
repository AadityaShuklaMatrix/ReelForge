import React from "react";
import { AbsoluteFill, Img, interpolate, OffthreadVideo, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BrandIcon } from "../components/BrandIcons";
import { CalloutBadge } from "../components/CalloutBadge";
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

export const MediaScene: React.FC<Props> = ({ scene, skin, palette, canvasMode, visualGrammar }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const isCinema = visualGrammar?.surface_style === "pure_black_cinema";
  const isPaper = !isCinema && canvasMode === "framed_paper";

  const hasMedia = scene.media.kind !== "none" && scene.media.src;
  const zoom = interpolate(frame, [0, scene.durationFrames], [1.0, 1.08], { extrapolateRight: "clamp" });
  const panX = interpolate(frame, [0, scene.durationFrames], [-12, 12], { extrapolateRight: "clamp" });
  const cardIn = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.6 } });

  const pillBg = palette.accent_color || "#FFD60A";
  const pillFg = contrastTextOn(pillBg);

  // Pure Black Cinema Documentary Photo/Archival Scene (e.g. "The PayPal Mafia" B&W group photo + italic serif title)
  if (isCinema) {
    const isBw = visualGrammar?.photo_treatment === "monochrome" || visualGrammar?.photo_treatment === "bw_to_color";
    return (
      <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
        <AbsoluteFill
          style={{
            padding: "220px 88px 340px 56px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            gap: 28,
          }}
        >
          {scene.subtext && (
            <div
              style={{
                fontFamily: "'RF_Mono', monospace",
                fontSize: 20,
                letterSpacing: 3.2,
                textTransform: "uppercase",
                color: "rgba(255,255,255,0.52)",
                opacity: cardIn,
              }}
            >
              {scene.subtext}
            </div>
          )}

          {hasMedia && scene.media.src && (
            <div
              style={{
                width: "100%",
                height: 600,
                overflow: "hidden",
                background: "#111111",
                border: "1px solid rgba(255,255,255,0.12)",
                opacity: cardIn,
              }}
            >
              {scene.media.kind === "video" ? (
                <OffthreadVideo
                  src={staticFile(scene.media.src)}
                  muted
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "cover",
                    filter: isBw ? "grayscale(100%) contrast(1.12)" : "contrast(1.04)",
                  }}
                />
              ) : (
                <Img
                  src={staticFile(scene.media.src)}
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "cover",
                    objectPosition: "50% 20%",
                    filter: isBw ? "grayscale(100%) contrast(1.12)" : "contrast(1.04)",
                    transform: `scale(${zoom})`,
                  }}
                />
              )}
            </div>
          )}

          <div
            style={{
              fontFamily: "'RF_SerifItalic', 'RF_Serif', Georgia, serif",
              fontStyle: "italic",
              fontSize: 60,
              lineHeight: 1.18,
              color: "#FFFFFF",
              textAlign: "center",
              textShadow: "0 4px 20px rgba(0,0,0,0.9)",
              opacity: cardIn,
            }}
          >
            {scene.headline.replace(/\*/g, "")}
          </div>

          {scene.footnote && (
            <div
              style={{
                fontFamily: "'RF_Mono', monospace",
                fontSize: 18,
                letterSpacing: 2.6,
                textTransform: "uppercase",
                color: "rgba(255,255,255,0.44)",
              }}
            >
              {scene.footnote}
            </div>
          )}
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  // Unified Editorial Framed-Paper Mode: NEVER break the grid-paper canvas with dark full-bleed B-roll!
  if (isPaper) {
    return (
      <AbsoluteFill>
        <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
        <AbsoluteFill
          style={{
            padding: "215px 96px 435px 72px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 24,
          }}
        >
          <div style={{ width: "100%", opacity: cardIn, transform: `translateY(${(1 - cardIn) * 18}px)` }}>
            <RichHeadline text={scene.headline} accentColor={pillBg} tokens={tokens} fontSize={52} />
          </div>

          {hasMedia && scene.media.src ? (
            <div
              style={{
                width: "100%",
                height: 540,
                borderRadius: 22,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                overflow: "hidden",
                background: "#111827",
                transform: `scale(${0.94 + 0.06 * cardIn})`,
                opacity: cardIn,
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
                    transform: `scale(${zoom})`,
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
                padding: "48px 38px",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                textAlign: "center",
                gap: 20,
                transform: `scale(${0.92 + 0.08 * cardIn})`,
                opacity: cardIn,
              }}
            >
              <BrandIcon brand={scene.brand_icon} logoSrc={scene.media.proofData?.brandLogoSrc} size={68} />
              <div style={{ fontFamily: tokens.displayFont, fontSize: 42, fontWeight: 700, lineHeight: 1.24, color: tokens.inkColor }}>
                {scene.subtext || scene.narration.slice(0, 95)}
              </div>
            </div>
          )}

          {scene.proof_banner && (
            <div
              style={{
                width: "100%",
                background: pillBg,
                color: pillFg,
                borderRadius: 18,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                padding: "22px 28px",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                gap: 16,
                fontFamily: tokens.displayFont,
                fontSize: 34,
                fontWeight: 700,
                opacity: cardIn,
              }}
            >
              <BrandIcon brand={scene.brand_icon} logoSrc={scene.media.proofData?.brandLogoSrc} size={38} />
              <span>{scene.proof_banner}</span>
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
  }

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />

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
              border: "2px solid rgba(255,255,255,0.16)",
              borderRadius: 20,
              padding: "16px 24px",
              boxShadow: "0 16px 40px rgba(0,0,0,0.45)",
            }}
          >
            <RichHeadline text={scene.headline} accentColor={pillBg} tokens={tokens} color="#FFFFFF" fontSize={42} align="left" />
          </div>
        </div>
      ) : (
        <AbsoluteFill
          style={{
            padding: "210px 104px 660px 64px",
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
            <RichHeadline text={scene.headline} accentColor={pillBg} tokens={tokens} fontSize={60} align="left" />
          </div>
        </AbsoluteFill>
      )}

      <CalloutBadge
        callout={scene.callout}
        triggerFrame={scene.calloutTriggerFrame}
        skin={skin}
        palette={palette}
      />
    </AbsoluteFill>
  );
};