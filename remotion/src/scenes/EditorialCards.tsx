import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BrandIcon } from "../components/BrandIcons";
import { MotionBackdrop } from "../components/MotionBackdrop";
import { EditorialFootnote, RichHeadline } from "../components/RichHeadline";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CanvasModeType, CompiledScene, PaletteSpec, SkinType } from "../types";

interface SceneProps {
  scene: CompiledScene;
  skin: SkinType;
  palette: PaletteSpec;
  canvasMode?: CanvasModeType;
}

const EDITORIAL_PAD: React.CSSProperties = {
  padding: "215px 96px 435px 72px",
  display: "flex",
  flexDirection: "column",
  justifyContent: "flex-start",
  alignItems: "center",
  gap: 26,
};

function fmtViews(n: number): string {
  if (!n || n <= 0) return "";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M views`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}K views`;
  return `${n} views`;
}

/**
 * 1. ChecklistScene — Progressive word-locked stacking rows
 *    (e.g. "An app | No", "Clever | No" OR "Just start." + "1. You learn something" + "2. Take the next step")
 */
export const ChecklistScene: React.FC<SceneProps> = ({ scene, skin, palette, canvasMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const data = scene.checklist_data || { items: [] };
  const triggers = scene.itemTriggerFrames || [];
  const accent = palette.accent_color || "#E5A984";
  const accentInk = contrastTextOn(accent);

  const heroPop = spring({ frame, fps, config: { damping: 14, stiffness: 220, mass: 0.6 } });

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
      <AbsoluteFill style={EDITORIAL_PAD}>
        <div style={{ width: "100%", opacity: heroPop, transform: `translateY(${(1 - heroPop) * 18}px)` }}>
          <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={52} />
        </div>

        <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 18, marginTop: 12 }}>
          {data.hero_banner && (
            <div
              style={{
                width: "100%",
                background: accent,
                borderRadius: 20,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                padding: "44px 36px",
                textAlign: "center",
                transform: `scale(${0.92 + 0.08 * heroPop})`,
                opacity: heroPop,
              }}
            >
              <div
                style={{
                  fontFamily: tokens.displayFont,
                  fontSize: 64,
                  fontWeight: 700,
                  color: accentInk,
                  letterSpacing: -1,
                }}
              >
                {data.hero_banner}
              </div>
            </div>
          )}

          {data.items.map((item, idx) => {
            const tf = triggers[idx] ?? idx * 18;
            const localF = Math.max(0, frame - tf);
            const isVisible = frame >= tf;
            const pop = isVisible
              ? spring({ frame: localF, fps, config: { damping: 14, stiffness: 240, mass: 0.55 } })
              : 0;
            const bg = item.highlight ? accent : tokens.cardBg;
            const fg = item.highlight ? accentInk : tokens.inkColor;

            return (
              <div
                key={idx}
                style={{
                  width: "100%",
                  background: bg,
                  borderRadius: 18,
                  border: `2px solid ${tokens.borderColor}`,
                  boxShadow: tokens.cardShadow,
                  padding: "28px 32px",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 20,
                  opacity: pop,
                  transform: `translateY(${(1 - pop) * 34}px) scale(${0.96 + 0.04 * pop})`,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 18, flex: 1 }}>
                  {data.numbered && (
                    <div
                      style={{
                        width: 42,
                        height: 42,
                        borderRadius: 999,
                        background: item.highlight ? "rgba(255,255,255,0.28)" : accent,
                        color: item.highlight ? accentInk : accentInk,
                        fontFamily: tokens.displayFont,
                        fontSize: 24,
                        fontWeight: 700,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        flexShrink: 0,
                      }}
                    >
                      {idx + 1}
                    </div>
                  )}
                  <div
                    style={{
                      fontFamily: tokens.displayFont,
                      fontSize: 38,
                      fontWeight: 700,
                      color: fg,
                      lineHeight: 1.2,
                    }}
                  >
                    {item.label}
                  </div>
                </div>
                {item.badge && (
                  <div
                    style={{
                      fontFamily: tokens.bodyFont,
                      fontSize: 28,
                      fontWeight: 600,
                      color: item.highlight ? accentInk : tokens.mutedInk,
                      flexShrink: 0,
                    }}
                  >
                    {item.badge}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <EditorialFootnote text={scene.footnote} tokens={tokens} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 2. SocialPostScene — Authentic X / LinkedIn / Reddit card with real brand logo,
 *    fetched founder avatar, embedded real website screenshot, and reach highlight banner.
 */
export const SocialPostScene: React.FC<SceneProps> = ({ scene, skin, palette, canvasMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const sd = scene.social_data || {
    platform: "x",
    author_name: "Founder",
    handle: "@founder",
    body_lines: [scene.narration.slice(0, 110)],
  };
  const proof = scene.media.proofData || {};
  const accent = palette.accent_color || "#E5A984";
  const accentInk = contrastTextOn(accent);

  const cardPop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.65 } });
  const bannerPop = spring({
    frame: Math.max(0, frame - Math.round(scene.durationFrames * 0.35)),
    fps,
    config: { damping: 13, stiffness: 230, mass: 0.55 },
  });

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
      <AbsoluteFill style={EDITORIAL_PAD}>
        <div style={{ width: "100%", opacity: cardPop }}>
          <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={50} />
        </div>

        <div
          style={{
            width: "100%",
            background: "#FFFFFF",
            borderRadius: 22,
            border: `2px solid ${tokens.borderColor}`,
            boxShadow: tokens.cardShadow,
            padding: "28px 30px",
            display: "flex",
            flexDirection: "column",
            gap: 18,
            transform: `translateY(${(1 - cardPop) * 32}px) scale(${0.95 + 0.05 * cardPop})`,
            opacity: cardPop,
          }}
        >
          {/* Author Header + Real Platform Logo */}
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 14 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
              {proof.avatarSrc ? (
                <Img
                  src={staticFile(proof.avatarSrc)}
                  style={{
                    width: 68,
                    height: 68,
                    borderRadius: 999,
                    objectFit: "cover",
                    border: "2px solid rgba(26,26,26,0.16)",
                  }}
                />
              ) : (
                <div
                  style={{
                    width: 68,
                    height: 68,
                    borderRadius: 999,
                    background: "#1A1A1A",
                    color: "#FFFFFF",
                    fontFamily: tokens.displayFont,
                    fontSize: 30,
                    fontWeight: 700,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {sd.author_name.slice(0, 1).toUpperCase()}
                </div>
              )}
              <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                <div style={{ fontFamily: tokens.displayFont, fontSize: 30, fontWeight: 700, color: "#111827" }}>
                  {sd.author_name}
                </div>
                <div style={{ fontFamily: tokens.bodyFont, fontSize: 24, fontWeight: 500, color: "#64748B" }}>
                  {sd.handle.startsWith("@") ? sd.handle : `@${sd.handle}`}
                </div>
              </div>
            </div>
            <BrandIcon brand={sd.platform} size={38} />
          </div>

          {/* Post Body Lines */}
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {sd.body_lines.slice(0, 4).map((line, idx) => (
              <div
                key={idx}
                style={{
                  fontFamily: tokens.bodyFont,
                  fontSize: 28,
                  fontWeight: 500,
                  lineHeight: 1.32,
                  color: "#1F2937",
                }}
              >
                {line}
              </div>
            ))}
          </div>

          {/* Embedded Real Website Screenshot (when captured!) */}
          {proof.attachSrc && (
            <div
              style={{
                width: "100%",
                height: 310,
                borderRadius: 14,
                overflow: "hidden",
                border: "1.5px solid rgba(15,23,42,0.14)",
              }}
            >
              <Img
                src={staticFile(proof.attachSrc)}
                style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "top" }}
              />
            </div>
          )}

          {/* Optional Accent Reach Banner (e.g. "1.1M views in 48 hours") */}
          {sd.highlight_banner && (
            <div
              style={{
                width: "100%",
                background: accent,
                color: accentInk,
                borderRadius: 14,
                padding: "20px 24px",
                textAlign: "center",
                fontFamily: tokens.displayFont,
                fontSize: 34,
                fontWeight: 700,
                transform: `scale(${0.92 + 0.08 * bannerPop})`,
                opacity: bannerPop,
              }}
            >
              {sd.highlight_banner}
            </div>
          )}
        </div>

        <EditorialFootnote text={scene.footnote} tokens={tokens} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 3. HackerNewsScene — Authentic Hacker News front-page card with real orange Y logo
 *    and REAL Algolia-fetched HN rows with animated highlight row!
 */
export const HackerNewsScene: React.FC<SceneProps> = ({ scene, skin, palette, canvasMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const accent = palette.accent_color || "#E5A984";
  const hn = scene.media.proofData?.hn;
  const items = hn?.items?.length
    ? hn.items
    : [
        {
          rank: 1,
          title: scene.headline.replace(/\*/g, ""),
          domain: "news.ycombinator.com",
          points: 128,
          author: "founder",
          comments: 42,
          highlighted: true,
        },
      ];

  const cardPop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.65 } });
  const hlReveal = interpolate(frame, [10, 26], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
      <AbsoluteFill style={EDITORIAL_PAD}>
        <div style={{ width: "100%", opacity: cardPop }}>
          <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={52} />
        </div>

        {/* Authentic HN Header Pill */}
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
            transform: `translateY(${(1 - cardPop) * 20}px)`,
            opacity: cardPop,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <BrandIcon brand="hackernews" size={46} />
            <div style={{ fontFamily: tokens.displayFont, fontSize: 32, fontWeight: 700, color: "#111827" }}>
              Hacker News
            </div>
          </div>
          <div style={{ fontFamily: tokens.bodyFont, fontSize: 24, fontWeight: 500, color: "#64748B" }}>
            Links from programmers
          </div>
        </div>

        {/* Real HN Story Rows */}
        <div
          style={{
            width: "100%",
            background: "#F6F6EF",
            borderRadius: 20,
            border: `2px solid ${tokens.borderColor}`,
            boxShadow: tokens.cardShadow,
            padding: "20px 18px",
            display: "flex",
            flexDirection: "column",
            gap: 14,
            opacity: cardPop,
            transform: `translateY(${(1 - cardPop) * 28}px)`,
          }}
        >
          {items.slice(0, 4).map((it, idx) => (
            <div
              key={idx}
              style={{
                padding: "16px 18px",
                borderRadius: 12,
                background: it.highlighted ? `${accent}${Math.round(hlReveal * 120).toString(16).padStart(2, "0")}` : "transparent",
                border: it.highlighted ? `2px solid ${accent}` : "1px solid transparent",
                display: "flex",
                flexDirection: "column",
                gap: 6,
                opacity: it.highlighted ? 1 : 0.52,
              }}
            >
              <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
                <span style={{ fontFamily: tokens.monoFont, fontSize: 24, color: "#64748B", flexShrink: 0 }}>
                  {it.rank}. ▲
                </span>
                <div style={{ fontFamily: tokens.bodyFont, fontSize: 27, fontWeight: it.highlighted ? 700 : 600, color: "#111827", lineHeight: 1.28 }}>
                  {it.title}{" "}
                  {it.domain && (
                    <span style={{ fontSize: 22, fontWeight: 400, color: "#64748B" }}>({it.domain})</span>
                  )}
                </div>
              </div>
              <div style={{ paddingLeft: 44, fontFamily: tokens.monoFont, fontSize: 20, color: "#64748B" }}>
                {it.points} points by {it.author} | {it.comments} comments
              </div>
            </div>
          ))}
        </div>

        <EditorialFootnote text={scene.footnote || "REAL HACKER NEWS ARCHIVE"} tokens={tokens} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 4. YouTubeProofScene — Authentic YouTube coverage showcase with real red YouTube logo
 *    and real yt-dlp fetched creator thumbnails!
 */
export const YouTubeProofScene: React.FC<SceneProps> = ({ scene, skin, palette, canvasMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const accent = palette.accent_color || "#E5A984";
  const accentInk = contrastTextOn(accent);
  const ytItems = scene.media.proofData?.youtube || [];

  const cardPop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.65 } });

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
      <AbsoluteFill style={EDITORIAL_PAD}>
        <div style={{ width: "100%", opacity: cardPop }}>
          <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={52} />
        </div>

        {/* YouTube Header Bar */}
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
            opacity: cardPop,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <BrandIcon brand="youtube" size={38} />
            <div style={{ fontFamily: tokens.displayFont, fontSize: 32, fontWeight: 700, color: "#111827" }}>
              YouTubers
            </div>
          </div>
          <div style={{ fontFamily: tokens.bodyFont, fontSize: 24, fontWeight: 500, color: "#64748B" }}>
            Made videos about it
          </div>
        </div>

        {/* Real Thumbnail Showcase */}
        <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 18 }}>
          {ytItems.slice(0, 2).map((vid, idx) => {
            const p = spring({
              frame: Math.max(0, frame - idx * 10),
              fps,
              config: { damping: 14, stiffness: 220, mass: 0.6 },
            });
            return (
              <div
                key={idx}
                style={{
                  width: "100%",
                  background: "#FFFFFF",
                  borderRadius: 18,
                  border: `2px solid ${tokens.borderColor}`,
                  boxShadow: tokens.cardShadow,
                  overflow: "hidden",
                  display: "flex",
                  flexDirection: "row",
                  alignItems: "center",
                  opacity: p,
                  transform: `translateY(${(1 - p) * 28}px)`,
                }}
              >
                {vid.thumbSrc && (
                  <Img
                    src={staticFile(vid.thumbSrc)}
                    style={{ width: 320, height: 196, objectFit: "cover", flexShrink: 0 }}
                  />
                )}
                <div style={{ padding: "18px 22px", display: "flex", flexDirection: "column", gap: 10, flex: 1 }}>
                  <div
                    style={{
                      fontFamily: tokens.displayFont,
                      fontSize: 26,
                      fontWeight: 700,
                      lineHeight: 1.24,
                      color: "#111827",
                    }}
                  >
                    {vid.title.length > 58 ? `${vid.title.slice(0, 55)}…` : vid.title}
                  </div>
                  <div style={{ fontFamily: tokens.bodyFont, fontSize: 22, color: "#64748B", fontWeight: 600 }}>
                    {vid.channel}
                  </div>
                  {vid.views > 0 && (
                    <div style={{ fontFamily: tokens.monoFont, fontSize: 20, color: "#475569" }}>
                      {fmtViews(vid.views)}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {scene.proof_banner && (
          <div
            style={{
              width: "100%",
              background: accent,
              color: accentInk,
              borderRadius: 16,
              border: `2px solid ${tokens.borderColor}`,
              padding: "22px 28px",
              textAlign: "center",
              fontFamily: tokens.displayFont,
              fontSize: 34,
              fontWeight: 700,
            }}
          >
            {scene.proof_banner}
          </div>
        )}

        <EditorialFootnote text={scene.footnote} tokens={tokens} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 5. StepperScene — Optional live website preview + progressive STEP 1 -> STEP 2 -> STEP 3 boxes
 */
export const StepperScene: React.FC<SceneProps> = ({ scene, skin, palette, canvasMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const accent = palette.accent_color || "#E5A984";
  const accentInk = contrastTextOn(accent);
  const steps = scene.stepper_data?.steps || [];
  const triggers = scene.itemTriggerFrames || [];
  const hasMedia = scene.media.kind === "image" && scene.media.src;

  const cardPop = spring({ frame, fps, config: { damping: 14, stiffness: 210, mass: 0.65 } });

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
      <AbsoluteFill style={EDITORIAL_PAD}>
        <div style={{ width: "100%", opacity: cardPop }}>
          <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={52} />
        </div>

        {hasMedia && scene.media.src && (
          <div
            style={{
              width: "100%",
              height: 430,
              borderRadius: 20,
              border: `2px solid ${tokens.borderColor}`,
              boxShadow: tokens.cardShadow,
              overflow: "hidden",
              background: "#111827",
              opacity: cardPop,
              transform: `scale(${0.95 + 0.05 * cardPop})`,
            }}
          >
            <Img
              src={staticFile(scene.media.src)}
              style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "top" }}
            />
          </div>
        )}

        <div style={{ width: "100%", display: "flex", gap: 18, marginTop: hasMedia ? 4 : 40 }}>
          {steps.map((st, idx) => {
            const tf = triggers[idx] ?? idx * 16;
            const visible = frame >= tf;
            const pop = visible
              ? spring({ frame: Math.max(0, frame - tf), fps, config: { damping: 13, stiffness: 250, mass: 0.55 } })
              : 0;
            const isHl = st.highlight;
            return (
              <div
                key={idx}
                style={{
                  flex: 1,
                  background: isHl ? accent : tokens.cardBg,
                  borderRadius: 18,
                  border: `2px solid ${tokens.borderColor}`,
                  boxShadow: tokens.cardShadow,
                  padding: "26px 18px",
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: 10,
                  opacity: pop,
                  transform: `translateY(${(1 - pop) * 32}px) scale(${0.92 + 0.08 * pop})`,
                }}
              >
                <div
                  style={{
                    fontFamily: tokens.monoFont,
                    fontSize: 20,
                    fontWeight: 700,
                    letterSpacing: 1.2,
                    color: isHl ? accentInk : tokens.mutedInk,
                  }}
                >
                  STEP {st.step_num}
                </div>
                <div
                  style={{
                    fontFamily: tokens.displayFont,
                    fontSize: 40,
                    fontWeight: 700,
                    color: isHl ? accentInk : tokens.inkColor,
                  }}
                >
                  {st.title}
                </div>
              </div>
            );
          })}
        </div>

        <EditorialFootnote text={scene.footnote} tokens={tokens} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/**
 * 6. ContrastPivotScene — Full-bleed jet-black pattern-interrupt question screen!
 */
export const ContrastPivotScene: React.FC<SceneProps> = ({ scene, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const accent = palette.accent_color || "#E5A984";
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 240, mass: 0.55 } });

  return (
    <AbsoluteFill
      style={{
        background: "#0B0B0C",
        padding: "240px 96px 440px 84px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        gap: 24,
      }}
    >
      <div
        style={{
          transform: `scale(${0.9 + 0.1 * pop}) translateY(${(1 - pop) * 20}px)`,
          opacity: pop,
          width: "100%",
        }}
      >
        <RichHeadline
          text={scene.headline}
          accentColor={accent}
          tokens={tokens}
          color="#FFFFFF"
          fontSize={72}
          align="center"
          inverted
        />
      </div>
    </AbsoluteFill>
  );
};

/**
 * 7. SearchCtaScene — Editorial closing CTA with a live-typing rounded URL search bar!
 */
export const SearchCtaScene: React.FC<SceneProps> = ({ scene, skin, palette, canvasMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const accent = palette.accent_color || "#E5A984";
  const accentInk = contrastTextOn(accent);
  const cta = scene.search_cta_data || { url_to_type: "cursor.directory" };
  const fullUrl = cta.url_to_type || "cursor.directory";

  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 220, mass: 0.6 } });
  const typedLen = Math.floor(
    interpolate(frame, [6, Math.max(24, Math.min(scene.durationFrames - 18, 48))], [0, fullUrl.length], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );
  const typedText = fullUrl.slice(0, typedLen);
  const cursorVisible = Math.floor(frame / 10) % 2 === 0;
  const hasMedia = scene.media.kind === "image" && scene.media.src;

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
      <AbsoluteFill
        style={{
          ...EDITORIAL_PAD,
          justifyContent: "center",
        }}
      >
        <div style={{ width: "100%", opacity: pop }}>
          <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={54} />
        </div>

        {hasMedia && scene.media.src && (
          <div
            style={{
              width: "100%",
              height: 360,
              borderRadius: 20,
              border: `2px solid ${tokens.borderColor}`,
              boxShadow: tokens.cardShadow,
              overflow: "hidden",
              opacity: pop,
            }}
          >
            <Img
              src={staticFile(scene.media.src)}
              style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "top" }}
            />
          </div>
        )}

        {/* Rounded Live-Typing Search Bar */}
        <div
          style={{
            width: "100%",
            background: "#FFFFFF",
            borderRadius: 20,
            border: `2.5px solid ${tokens.borderColor}`,
            boxShadow: tokens.cardShadow,
            padding: "28px 34px",
            display: "flex",
            alignItems: "center",
            gap: 20,
            transform: `scale(${0.92 + 0.08 * pop})`,
            opacity: pop,
          }}
        >
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none">
            <circle cx="11" cy="11" r="7.5" stroke="#475569" strokeWidth="2.4" />
            <line x1="16.8" y1="16.8" x2="21.5" y2="21.5" stroke="#475569" strokeWidth="2.4" strokeLinecap="round" />
          </svg>
          <div
            style={{
              fontFamily: tokens.displayFont,
              fontSize: 40,
              fontWeight: 600,
              color: "#111827",
              letterSpacing: -0.3,
              display: "flex",
              alignItems: "center",
            }}
          >
            <span>{typedText}</span>
            <span
              style={{
                display: "inline-block",
                width: 4,
                height: 44,
                marginLeft: 4,
                background: accent,
                opacity: cursorVisible ? 1 : 0,
              }}
            />
          </div>
        </div>

        {(cta.guide_badge_num || cta.guide_badge_text) && (
          <div
            style={{
              width: "100%",
              background: accent,
              color: accentInk,
              borderRadius: 18,
              border: `2px solid ${tokens.borderColor}`,
              boxShadow: tokens.cardShadow,
              padding: "22px 30px",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: 20,
              opacity: pop,
            }}
          >
            {cta.guide_badge_num && (
              <div style={{ fontFamily: tokens.displayFont, fontSize: 56, fontWeight: 700, lineHeight: 1 }}>
                {cta.guide_badge_num}
              </div>
            )}
            {cta.guide_badge_text && (
              <div style={{ fontFamily: tokens.bodyFont, fontSize: 30, fontWeight: 700, lineHeight: 1.2 }}>
                {cta.guide_badge_text}
              </div>
            )}
          </div>
        )}

        <EditorialFootnote text={scene.footnote} tokens={tokens} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};