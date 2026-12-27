import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { CompiledScene, PaletteSpec, SkinType, VisualGrammar } from "../types";

interface DocProps {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
  visualGrammar?: VisualGrammar;
}

const CONDENSED = "'RF_Condensed', 'RF_Inter', Impact, sans-serif";
const SERIF_ITALIC = "'RF_SerifItalic', 'RF_Serif', Georgia, serif";
const MONO = "'RF_Mono', monospace";

/**
 * 1. PORTRAIT FLANK — Signature cinema documentary person reveal:
 *    Tiny mono kicker above -> LEFT [Face-Centered Portrait] RIGHT -> B&W to Color flash + crisp white stamp box!
 */
export const PortraitFlankScene: React.FC<DocProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const data = scene.portrait_flank_data || {
    left_text: scene.headline.replace(/\*/g, "").split(" ")[0] || "KEY",
    right_text: scene.headline.replace(/\*/g, "").split(" ").slice(1).join(" ") || "FIGURE",
    bw_to_color: true,
  };

  const revealFrame = scene.calloutTriggerFrame ?? Math.round(scene.durationFrames * 0.42);
  const leftIn = spring({ frame, fps, config: { damping: 16, stiffness: 240, mass: 0.6 } });
  const photoIn = spring({ frame: Math.max(0, frame - 2), fps, config: { damping: 15, stiffness: 210, mass: 0.6 } });
  const rightIn = spring({ frame: Math.max(0, frame - 5), fps, config: { damping: 16, stiffness: 240, mass: 0.6 } });
  const stampPop = spring({
    frame: Math.max(0, frame - revealFrame),
    fps,
    config: { damping: 13, stiffness: 280, mass: 0.5 },
  });

  const isRevealed = frame >= revealFrame;
  const grayscalePct = data.bw_to_color === false
    ? 0
    : interpolate(frame, [revealFrame - 2, revealFrame + 8], [100, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
  const imgZoom = interpolate(frame, [0, scene.durationFrames], [1.0, 1.06], { extrapolateRight: "clamp" });

  const leftWord = (data.left_text || "").toUpperCase();
  const rightWord = (data.right_text || "").toUpperCase();
  const maxLen = Math.max(leftWord.length, rightWord.length);
  const nameFontSize = maxLen >= 8 ? 64 : maxLen >= 6 ? 78 : 94;

  return (
    <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          padding: "220px 104px 340px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: "center",
          gap: 28,
        }}
      >
        {(data.kicker || scene.subtext) && (
          <div
            style={{
              fontFamily: MONO,
              fontSize: 20,
              letterSpacing: 3.2,
              textTransform: "uppercase",
              color: "rgba(255,255,255,0.74)",
              textAlign: "center",
              opacity: photoIn,
            }}
          >
            {data.kicker || scene.subtext}
          </div>
        )}

        {/* Horizontal Flanking Row: LEFT [PORTRAIT] RIGHT */}
        <div
          style={{
            width: "100%",
            display: "flex",
            flexDirection: "row",
            alignItems: "center",
            justifyContent: "center",
            gap: 24,
          }}
        >
          <div
            style={{
              flex: "1 1 0",
              textAlign: "right",
              fontFamily: CONDENSED,
              fontSize: nameFontSize,
              lineHeight: 0.96,
              letterSpacing: 1,
              color: "#FFFFFF",
              transform: `translateX(${(1 - leftIn) * -36}px)`,
              opacity: leftIn,
            }}
          >
            {leftWord}
          </div>

          <div
            style={{
              width: 310,
              height: 410,
              flexShrink: 0,
              overflow: "hidden",
              background: "#121212",
              border: "1px solid rgba(255,255,255,0.14)",
              boxShadow: isRevealed
                ? "0 24px 64px rgba(255,255,255,0.10)"
                : "0 24px 64px rgba(0,0,0,0.8)",
              transform: `scale(${0.92 + 0.08 * photoIn})`,
              opacity: photoIn,
              position: "relative",
            }}
          >
            {scene.media.src ? (
              <Img
                src={staticFile(scene.media.src)}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: "50% 18%",
                  filter: `grayscale(${grayscalePct}%) contrast(1.08)`,
                  transform: `scale(${imgZoom})`,
                }}
              />
            ) : (
              <div
                style={{
                  width: "100%",
                  height: "100%",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontFamily: CONDENSED,
                  fontSize: 84,
                  color: "rgba(255,255,255,0.22)",
                }}
              >
                {(leftWord[0] || "") + (rightWord[0] || "")}
              </div>
            )}
          </div>

          <div
            style={{
              flex: "1 1 0",
              textAlign: "left",
              fontFamily: CONDENSED,
              fontSize: nameFontSize,
              lineHeight: 0.96,
              letterSpacing: 1,
              color: "#FFFFFF",
              transform: `translateX(${(1 - rightIn) * 36}px)`,
              opacity: rightIn,
            }}
          >
            {rightWord}
          </div>
        </div>

        {/* Crisp High-Contrast Documentary Stamp Box (e.g. GAY. / ALSO GAY. / MARRIED HIS HUSBAND.) */}
        {data.stamp_badge && (
          <div
            style={{
              marginTop: 4,
              background: "#FFFFFF",
              color: "#000000",
              fontFamily: CONDENSED,
              fontSize: data.stamp_badge.length > 14 ? 40 : 52,
              letterSpacing: 1.5,
              textTransform: "uppercase",
              padding: "8px 26px",
              transform: `scale(${0.65 + 0.35 * stampPop})`,
              opacity: isRevealed ? stampPop : 0,
            }}
          >
            {data.stamp_badge}
          </div>
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 2. EDITORIAL SPLIT — 4 high-craft cinema documentary layouts:
 *    - split_date: Giant condensed date ('OCT 2014', '2007') + B&W portrait
 *    - split_stat: Color portrait + giant condensed hero number/name ('1', 'HULK HOGAN') + mono kicker
 *    - split_quote: Archival portrait + word-by-word italic serif pull-quote + attribution
 *    - timeline_strip: Repeating grayscale portrait filmstrip with years ('2007..2014') + italic serif line
 */
export const EditorialSplitScene: React.FC<DocProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const data = scene.editorial_split_data || { layout: "split_quote" as const };
  const layout = data.layout || "split_quote";

  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 220, mass: 0.65 } });
  const textIn = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 210, mass: 0.6 } });
  const zoom = interpolate(frame, [0, scene.durationFrames], [1.0, 1.07], { extrapolateRight: "clamp" });

  // LAYOUT D: Repeating Portrait Filmstrip Timeline ("So Peter waits." across 2007..2014)
  if (layout === "timeline_strip") {
    const years =
      data.timeline_years && data.timeline_years.length >= 3
        ? data.timeline_years.slice(0, 8)
        : ["2007", "2008", "2009", "2010", "2011", "2012", "2013", "2014"];
    const activeCount = Math.max(
      1,
      Math.ceil(
        interpolate(frame, [0, Math.max(24, scene.durationFrames - 18)], [1, years.length], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      )
    );
    return (
      <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
        <AbsoluteFill
          style={{
            padding: "240px 88px 340px 56px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            gap: 28,
          }}
        >
          {data.kicker && (
            <div style={{ fontFamily: MONO, fontSize: 19, letterSpacing: 3, color: "rgba(255,255,255,0.5)", textTransform: "uppercase" }}>
              {data.kicker}
            </div>
          )}

          {/* Repeating Vertical Slice Filmstrip */}
          <div
            style={{
              width: "100%",
              height: 560,
              display: "flex",
              flexDirection: "row",
              gap: 6,
              position: "relative",
              overflow: "hidden",
            }}
          >
            {years.map((yr, idx) => {
              const shown = idx < activeCount;
              const sliceOpacity = shown ? interpolate(idx, [0, years.length - 1], [0.22, 0.92]) : 0.04;
              return (
                <div
                  key={`${yr}-${idx}`}
                  style={{
                    flex: "1 1 0",
                    height: "100%",
                    position: "relative",
                    overflow: "hidden",
                    background: "#0B0B0B",
                    borderRight: "1px solid rgba(255,255,255,0.08)",
                  }}
                >
                  {scene.media.src && (
                    <Img
                      src={staticFile(scene.media.src)}
                      style={{
                        width: "100%",
                        height: "100%",
                        objectFit: "cover",
                        objectPosition: "50% 20%",
                        filter: "grayscale(100%) contrast(1.15)",
                        opacity: sliceOpacity,
                      }}
                    />
                  )}
                  <div
                    style={{
                      position: "absolute",
                      bottom: 10,
                      left: 0,
                      right: 0,
                      textAlign: "center",
                      fontFamily: MONO,
                      fontSize: 16,
                      color: shown ? "rgba(255,255,255,0.75)" : "rgba(255,255,255,0.18)",
                    }}
                  >
                    {yr}
                  </div>
                </div>
              );
            })}

            {/* Center Dramatic Italic Serif Line */}
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                background: "radial-gradient(circle, rgba(0,0,0,0.45) 0%, rgba(0,0,0,0.1) 70%)",
              }}
            >
              <div
                style={{
                  fontFamily: SERIF_ITALIC,
                  fontStyle: "italic",
                  fontSize: 72,
                  color: "#FFFFFF",
                  textShadow: "0 6px 28px rgba(0,0,0,0.95)",
                  opacity: textIn,
                  transform: `translateY(${(1 - textIn) * 16}px)`,
                }}
              >
                {data.quote_text || scene.headline.replace(/\*/g, "")}
              </div>
            </div>
          </div>
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  // LAYOUT A/B/C: Editorial Vertical-Adapted Split (Hero Portrait + Giant Date/Stat OR Word-by-Word Italic Quote)
  const quoteWords = (data.quote_text || "").split(/\s+/).filter(Boolean);
  const revealedWordCount = quoteWords.length
    ? Math.max(
        1,
        Math.ceil(
          interpolate(frame, [2, Math.max(18, Math.round(scene.durationFrames * 0.55))], [1, quoteWords.length], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          })
        )
      )
    : 0;

  return (
    <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          padding: "215px 104px 330px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 32,
        }}
      >
        {(data.kicker || scene.subtext) && (
          <div
            style={{
              fontFamily: MONO,
              fontSize: 22,
              letterSpacing: 3,
              textTransform: "uppercase",
              color: "rgba(255,255,255,0.74)",
              opacity: enter,
            }}
          >
            {data.kicker || scene.subtext}
          </div>
        )}

        {/* Top / Main Split Row: Archival Photo + Giant Date/Stat OR Quote */}
        <div
          style={{
            width: "100%",
            display: "flex",
            flexDirection: layout === "split_date" ? "row-reverse" : "row",
            alignItems: "center",
            gap: 32,
          }}
        >
          {/* Portrait / Subject Photo */}
          <div
            style={{
              width: layout === "split_quote" ? 410 : 450,
              height: 540,
              flexShrink: 0,
              overflow: "hidden",
              background: "#111111",
              border: "1px solid rgba(255,255,255,0.12)",
              opacity: enter,
              transform: `scale(${0.95 + 0.05 * enter})`,
            }}
          >
            {scene.media.src && (
              <Img
                src={staticFile(scene.media.src)}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  objectPosition: "50% 18%",
                  filter: data.bw_photo ? "grayscale(100%) contrast(1.12)" : "contrast(1.04)",
                  transform: `scale(${zoom})`,
                }}
              />
            )}
          </div>

          {/* Right/Left Typography Panel */}
          <div
            style={{
              flex: "1 1 0",
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              gap: 20,
              opacity: textIn,
              transform: `translateY(${(1 - textIn) * 20}px)`,
            }}
          >
            {data.display_value && (
              <div
                style={{
                  fontFamily: CONDENSED,
                  fontSize:
                    data.display_value.length <= 2
                      ? 220
                      : data.display_value.length <= 5
                      ? 144
                      : data.display_value.length <= 9
                      ? 112
                      : 84,
                  lineHeight: 0.92,
                  color: "#FFFFFF",
                  textTransform: "uppercase",
                  letterSpacing: 1,
                }}
              >
                {data.display_value}
              </div>
            )}

            {data.quote_text && (
              <div
                style={{
                  fontFamily: SERIF_ITALIC,
                  fontStyle: "italic",
                  fontSize: data.quote_text.length > 52 ? 44 : 54,
                  lineHeight: 1.24,
                  color: "#FFFFFF",
                }}
              >
                {quoteWords.map((w, idx) => (
                  <span
                    key={`${w}-${idx}`}
                    style={{
                      opacity: idx < revealedWordCount ? 1 : 0.34,
                      marginRight: 10,
                      display: "inline-block",
                    }}
                  >
                    {w}
                  </span>
                ))}
              </div>
            )}

            {(data.attribution || scene.footnote) && (
              <div
                style={{
                  marginTop: 8,
                  fontFamily: MONO,
                  fontSize: 19,
                  letterSpacing: 2.2,
                  textTransform: "uppercase",
                  color: "rgba(255,255,255,0.68)",
                }}
              >
                {data.attribution || scene.footnote}
              </div>
            )}
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 3. NEWS HIGHLIGHT — Authentic darkened archival news article cutout
 *    with ONLY the headline strip brilliantly illuminated in crisp white!
 */
export const NewsHighlightScene: React.FC<DocProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const data = scene.news_highlight_data || {
    publication: scene.subtext || "ARCHIVE",
    date_label: scene.footnote || "",
    headline_strip: scene.headline.replace(/\*/g, ""),
    body_excerpt: scene.narration,
  };

  const cardIn = spring({ frame, fps, config: { damping: 16, stiffness: 210, mass: 0.65 } });
  const highlightSweep = interpolate(frame, [4, 22], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const drift = interpolate(frame, [0, scene.durationFrames], [0, -14], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          padding: "230px 104px 340px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 24,
        }}
      >
        {/* Top Archival Source Stamp */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontFamily: MONO,
            fontSize: 19,
            letterSpacing: 2.6,
            textTransform: "uppercase",
            color: "rgba(255,255,255,0.48)",
            opacity: cardIn,
          }}
        >
          <span>{data.publication}</span>
          <span>{data.date_label}</span>
        </div>

        {/* Dimmed Article Sheet with Bright Lit Headline Cutout */}
        <div
          style={{
            width: "100%",
            background: "#121212",
            border: "1px solid rgba(255,255,255,0.10)",
            padding: "40px 36px 48px 36px",
            display: "flex",
            flexDirection: "column",
            gap: 24,
            transform: `translateY(${(1 - cardIn) * 28 + drift}px)`,
            opacity: cardIn,
            boxShadow: "0 30px 90px rgba(0,0,0,0.9)",
          }}
        >
          {/* Illuminated White Headline Strip */}
          <div
            style={{
              position: "relative",
              background: "#F4F4F4",
              padding: "20px 24px",
              boxShadow: "0 0 42px rgba(255,255,255,0.22)",
              clipPath: `inset(0 ${Math.max(0, 100 - highlightSweep)}% 0 0)`,
            }}
          >
            <div
              style={{
                fontFamily: "'RF_Inter', sans-serif",
                fontSize: data.headline_strip.length > 38 ? 42 : 50,
                fontWeight: 700,
                lineHeight: 1.12,
                letterSpacing: -0.8,
                color: "#0A0A0A",
              }}
            >
              {data.headline_strip}
            </div>
          </div>

          {/* Dimmed Byline */}
          {data.byline && (
            <div
              style={{
                fontFamily: MONO,
                fontSize: 20,
                color: "rgba(255,255,255,0.30)",
                borderBottom: "1px solid rgba(255,255,255,0.08)",
                paddingBottom: 16,
              }}
            >
              {data.byline}
            </div>
          )}

          {/* Dimmed Authentic Body Paragraph */}
          <div
            style={{
              fontFamily: "'RF_Serif', Georgia, serif",
              fontSize: 32,
              lineHeight: 1.48,
              color: "rgba(255,255,255,0.24)",
            }}
          >
            {data.body_excerpt}
          </div>

          {/* Faint Extra Column Lines for Newspaper Realism */}
          <div style={{ display: "flex", flexDirection: "column", gap: 12, opacity: 0.12 }}>
            <div style={{ height: 14, width: "92%", background: "#FFFFFF", borderRadius: 2 }} />
            <div style={{ height: 14, width: "78%", background: "#FFFFFF", borderRadius: 2 }} />
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 4. PORTRAIT TRIO — 3-Panel Mystery Reveal:
 *    [Person A (B&W)] [Person B (B&W)] [ ? ]  -->  flips on spoken trigger word to [Person C (Full Color)]!
 */
export const PortraitTrioScene: React.FC<DocProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const data = scene.portrait_trio_data || {
    panels: [],
    prompt_line: scene.headline.replace(/\*/g, ""),
  };
  const trioPhotos = scene.media.proofData?.trioPhotos || [];
  const revealFrame = scene.calloutTriggerFrame ?? Math.round(scene.durationFrames * 0.54);
  const isRevealed = frame >= revealFrame;
  const revealPop = spring({
    frame: Math.max(0, frame - revealFrame),
    fps,
    config: { damping: 13, stiffness: 260, mass: 0.55 },
  });

  return (
    <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          padding: "240px 96px 340px 64px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: "center",
          gap: 38,
        }}
      >
        {/* 3-Panel Horizontal Strip */}
        <div
          style={{
            width: "100%",
            display: "flex",
            flexDirection: "row",
            gap: 14,
            justifyContent: "center",
          }}
        >
          {data.panels.map((panel, idx) => {
            const pIn = spring({
              frame: Math.max(0, frame - idx * 4),
              fps,
              config: { damping: 16, stiffness: 220, mass: 0.6 },
            });
            const src = trioPhotos[idx] || null;
            const showMystery = panel.mystery_reveal && !isRevealed;
            const isColorReveal = panel.mystery_reveal && isRevealed;

            return (
              <div
                key={`${panel.name}-${idx}`}
                style={{
                  flex: "1 1 0",
                  display: "flex",
                  flexDirection: "column",
                  gap: 12,
                  opacity: pIn,
                  transform: `translateY(${(1 - pIn) * 24}px)`,
                }}
              >
                <div
                  style={{
                    width: "100%",
                    height: 430,
                    background: showMystery ? "#0B0B0B" : "#151515",
                    border: isColorReveal
                      ? "2px solid rgba(255,255,255,0.65)"
                      : "1px solid rgba(255,255,255,0.14)",
                    overflow: "hidden",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    transform: isColorReveal ? `scale(${0.92 + 0.08 * revealPop})` : "none",
                  }}
                >
                  {showMystery ? (
                    <div
                      style={{
                        fontFamily: "'RF_Serif', Georgia, serif",
                        fontSize: 120,
                        color: "rgba(255,255,255,0.45)",
                      }}
                    >
                      ?
                    </div>
                  ) : src ? (
                    <Img
                      src={staticFile(src)}
                      style={{
                        width: "100%",
                        height: "100%",
                        objectFit: "cover",
                        objectPosition: "50% 18%",
                        filter: isColorReveal ? "contrast(1.06)" : "grayscale(100%) brightness(0.76) contrast(1.12)",
                      }}
                    />
                  ) : (
                    <div style={{ fontFamily: CONDENSED, fontSize: 44, color: "rgba(255,255,255,0.35)", textAlign: "center", padding: 12 }}>
                      {panel.name}
                    </div>
                  )}
                </div>

                <div
                  style={{
                    fontFamily: MONO,
                    fontSize: 15,
                    letterSpacing: 1.6,
                    textTransform: "uppercase",
                    color: isColorReveal ? "#FFFFFF" : "rgba(255,255,255,0.44)",
                    textAlign: "left",
                    opacity: showMystery ? 0 : 1,
                  }}
                >
                  {panel.role_label || panel.name}
                </div>
              </div>
            );
          })}
        </div>

        {/* Italic Serif Prompt + Dramatic Name Reveal */}
        <div
          style={{
            width: "100%",
            textAlign: "center",
            fontFamily: SERIF_ITALIC,
            fontStyle: "italic",
            fontSize: 46,
            lineHeight: 1.3,
            color: "rgba(255,255,255,0.82)",
          }}
        >
          <span>{data.prompt_line} </span>
          {data.reveal_name && isRevealed && (
            <span
              style={{
                color: "#FFFFFF",
                fontWeight: 700,
                opacity: revealPop,
                display: "inline-block",
                transform: `translateY(${(1 - revealPop) * 10}px)`,
              }}
            >
              {data.reveal_name}
            </span>
          )}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
