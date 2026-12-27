import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CaptionChunk, CaptionStyleSpec, PaletteSpec, SkinType } from "../types";

interface Props {
  chunks: CaptionChunk[];
  captionStyle: CaptionStyleSpec;
  skin: SkinType;
  palette: PaletteSpec;
  emphasisByScene: Record<string, string[]>;
}

export const CaptionsOverlay: React.FC<Props> = ({
  chunks,
  captionStyle,
  skin,
  palette,
  emphasisByScene,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);

  const activeChunk = chunks.find((c) => frame >= c.startFrame && frame <= c.endFrame);
  if (!activeChunk || captionStyle.style === "none") return null;

  const entryScale = spring({
    frame: frame - activeChunk.startFrame,
    fps,
    config: { damping: 14, stiffness: 260, mass: 0.55 },
  });

  // Cinema documentary integrated italic serif caption (no pill box, crisp white serif with soft drop shadow)
  if (captionStyle.style === "integrated_serif") {
    return (
      <AbsoluteFill style={{ pointerEvents: "none", zIndex: 50 }}>
        <div
          style={{
            position: "absolute",
            left: 64,
            right: 112,
            bottom: 300,
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            opacity: 0.85 + 0.15 * entryScale,
          }}
        >
          <div
            style={{
              display: "inline-flex",
              flexWrap: "wrap",
              justifyContent: "center",
              alignItems: "center",
              gap: 10,
              maxWidth: "92%",
              textShadow: "0 4px 18px rgba(0,0,0,0.95), 0 0 6px rgba(0,0,0,0.9)",
            }}
          >
            {activeChunk.words.map((w, idx) => {
              const isSpeaking = frame >= w.startFrame && frame <= w.endFrame;
              return (
                <span
                  key={`${w.text}-${idx}`}
                  style={{
                    fontFamily: "'RF_SerifItalic', 'RF_Serif', Georgia, serif",
                    fontStyle: "italic",
                    fontSize: 48,
                    fontWeight: isSpeaking ? 700 : 500,
                    lineHeight: 1.18,
                    color: isSpeaking ? "#FFFFFF" : "rgba(255,255,255,0.90)",
                    display: "inline-block",
                  }}
                >
                  {w.text}
                </span>
              );
            })}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  const emphasisSet = new Set(
    (emphasisByScene[activeChunk.sceneId] || []).map((w) => w.toLowerCase().replace(/[^a-z0-9]/g, ""))
  );
  const hlBg = captionStyle.highlight_color || palette.highlight_color || "#FFD60A";
  const hlInk = contrastTextOn(hlBg);

  // Sleek editorial minimal_dark_pill style (compact solid #1A1A1A pill with crisp white sans)
  if (captionStyle.style === "minimal_dark_pill") {
    return (
      <AbsoluteFill style={{ pointerEvents: "none", zIndex: 50 }}>
        <div
          style={{
            position: "absolute",
            left: 64,
            right: 112,
            bottom: 300,
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            transform: `scale(${0.96 + 0.04 * entryScale})`,
          }}
        >
          <div
            style={{
              display: "inline-flex",
              flexWrap: "wrap",
              justifyContent: "center",
              alignItems: "center",
              gap: 10,
              padding: "11px 24px",
              borderRadius: 12,
              background: "#1A1A1A",
              boxShadow: "0 10px 26px rgba(0,0,0,0.22)",
              maxWidth: "92%",
            }}
          >
            {activeChunk.words.map((w, idx) => {
              const isSpeaking = frame >= w.startFrame && frame <= w.endFrame;
              const norm = w.text.toLowerCase().replace(/[^a-z0-9]/g, "");
              const isEmphasis = emphasisSet.has(norm);
              return (
                <span
                  key={`${w.text}-${idx}`}
                  style={{
                    fontFamily: "'RF_Inter', sans-serif",
                    fontSize: 36,
                    fontWeight: isSpeaking || isEmphasis ? 700 : 600,
                    lineHeight: 1.15,
                    color: isSpeaking ? hlBg : "#FFFFFF",
                    display: "inline-block",
                  }}
                >
                  {w.text}
                </span>
              );
            })}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // Strictly respect 9:16 Reels/Shorts safe zones (bottom >= 290px, right >= 110px)
  const positionStyle: React.CSSProperties =
    captionStyle.position === "center"
      ? { bottom: 370, transform: `scale(${0.92 + 0.08 * entryScale})` }
      : { bottom: 300, transform: `scale(${0.92 + 0.08 * entryScale})` };

  return (
    <AbsoluteFill style={{ pointerEvents: "none", zIndex: 50 }}>
      <div
        style={{
          position: "absolute",
          left: 64,
          right: 112,
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          ...positionStyle,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            flexWrap: "wrap",
            justifyContent: "center",
            alignItems: "center",
            gap: 12,
            padding: captionStyle.style === "clean_minimal" ? "10px 20px" : "14px 24px",
            borderRadius: 24,
            background:
              captionStyle.style === "box_pop"
                ? "rgba(10, 14, 26, 0.88)"
                : captionStyle.style === "clean_minimal"
                ? "rgba(0, 0, 0, 0.58)"
                : "rgba(0, 0, 0, 0.42)",
            border:
              captionStyle.style === "box_pop"
                ? `3px solid ${hlBg}`
                : "1px solid rgba(255,255,255,0.12)",
            boxShadow: "0 14px 36px rgba(0,0,0,0.45)",
            maxWidth: "100%",
          }}
        >
          {activeChunk.words.map((w, idx) => {
            const isSpeaking = frame >= w.startFrame && frame <= w.endFrame;
            const norm = w.text.toLowerCase().replace(/[^a-z0-9]/g, "");
            const isEmphasis = emphasisSet.has(norm);
            const pop = isSpeaking
              ? spring({
                  frame: frame - w.startFrame,
                  fps,
                  config: { damping: 12, stiffness: 320, mass: 0.45 },
                })
              : 0;

            const isPill = captionStyle.style === "karaoke_pill" || captionStyle.style === "box_pop";
            return (
              <span
                key={`${w.text}-${idx}`}
                style={{
                  fontFamily: tokens.displayFont,
                  fontSize: isEmphasis ? 58 : 52,
                  fontWeight: 900,
                  lineHeight: 1.08,
                  letterSpacing: 0.5,
                  textTransform: captionStyle.style === "clean_minimal" ? "none" : "uppercase",
                  color: isSpeaking
                    ? isPill
                      ? hlInk
                      : hlBg
                    : isEmphasis
                    ? hlBg
                    : "#FFFFFF",
                  background: isSpeaking && isPill ? hlBg : "transparent",
                  padding: isSpeaking && isPill ? "4px 16px" : "4px 4px",
                  borderRadius: 14,
                  transform: `scale(${1 + (isSpeaking ? 0.1 * pop : 0)})`,
                  textShadow:
                    isSpeaking && isPill
                      ? "none"
                      : "0 4px 12px rgba(0,0,0,0.9), 0 0 2px rgba(0,0,0,0.95)",
                  WebkitTextStroke:
                    captionStyle.style === "bold_outline" ? "2px #000000" : undefined,
                  display: "inline-block",
                }}
              >
                {w.text}
              </span>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};