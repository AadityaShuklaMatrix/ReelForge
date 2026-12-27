import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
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

function parseNumeric(s?: string | null): { prefix: string; num: number; suffix: string } | null {
  if (!s) return null;
  const m = s.trim().match(/^([^0-9.-]*)([0-9][0-9,.]*)(.*)$/);
  if (!m) return null;
  const val = parseFloat(m[2].replace(/,/g, ""));
  if (Number.isNaN(val)) return null;
  return { prefix: m[1], num: val, suffix: m[3] };
}

export const StatSplitScene: React.FC<Props> = ({ scene, skin, palette, canvasMode, visualGrammar }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tokens = getSkinTokens(skin, palette);
  const stat = scene.stat_data || { big_value: "10X", label: scene.headline };
  const isCinema = visualGrammar?.surface_style === "pure_black_cinema";
  const isPaper = !isCinema && (canvasMode === "framed_paper" || tokens.bgIsLight);

  const slam = spring({ frame: Math.max(0, frame - 2), fps, config: { damping: 13, stiffness: 230, mass: 0.6 } });
  const secondIn = spring({
    frame: Math.max(0, frame - Math.round(scene.durationFrames * 0.34)),
    fps,
    config: { damping: 13, stiffness: 220, mass: 0.6 },
  });
  const barPct = interpolate(frame, [6, 36], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const accent = palette.accent_color || "#FFD60A";
  const accentInk = contrastTextOn(accent);

  // MODE 0A: Monochrome Cinema Scrolling Stock/Metric Ticker Band ("AAPL ▲ +2,000%")
  if (stat.ticker_mode) {
    const rawTicker = (stat.ticker_text || `${stat.big_value}  ${stat.label || ""}`).trim();
    const tickerStr = rawTicker.length > 22 ? rawTicker.split(/\s+/).slice(0, 3).join(" ") : rawTicker;
    const scrollX = -(frame * 6.5) % 680;
    return (
      <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
        <AbsoluteFill
          style={{
            padding: "240px 0 340px 0",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            gap: 36,
          }}
        >
          {(scene.subtext || stat.label) && (
            <div
              style={{
                fontFamily: "'RF_Mono', monospace",
                fontSize: 24,
                letterSpacing: 3.4,
                textTransform: "uppercase",
                color: "rgba(255,255,255,0.78)",
                textAlign: "center",
                padding: "0 72px",
                opacity: slam,
              }}
            >
              {scene.subtext || stat.label}
            </div>
          )}

          <div
            style={{
              width: "100%",
              position: "relative",
              borderTop: "1px solid rgba(255,255,255,0.26)",
              borderBottom: "1px solid rgba(255,255,255,0.26)",
              padding: "36px 0",
              overflow: "hidden",
              display: "flex",
              alignItems: "center",
            }}
          >
            <div
              style={{
                display: "flex",
                flexDirection: "row",
                whiteSpace: "nowrap",
                gap: 72,
                transform: `translateX(${scrollX}px)`,
                fontFamily: "'RF_Condensed', 'RF_Inter', sans-serif",
                fontSize: 88,
                letterSpacing: 2,
                color: "#FFFFFF",
              }}
            >
              {[0, 1, 2, 3, 4, 5].map((k) => (
                <span key={k}>{tickerStr}</span>
              ))}
            </div>
            {/* Subtle edge fade gradients so ticker scrolling looks intentional and cinema-grade */}
            <div
              style={{
                position: "absolute",
                inset: 0,
                pointerEvents: "none",
                background: "linear-gradient(90deg, #000000 0%, transparent 12%, transparent 88%, #000000 100%)",
              }}
            />
          </div>

          {(stat.label || scene.footnote) && (
            <div
              style={{
                fontFamily: "'RF_SerifItalic', 'RF_Serif', Georgia, serif",
                fontStyle: "italic",
                fontSize: 40,
                color: "rgba(255,255,255,0.88)",
                textAlign: "center",
                padding: "0 72px",
                opacity: slam,
              }}
            >
              {scene.footnote || stat.label}
            </div>
          )}
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  // MODE 0B: Minimal Cinema Verdict Progress Bar ("$140M" white bar on jet black)
  if (stat.bar_mode || (isCinema && !stat.chart_mode && !stat.stack_mode)) {
    const sweepPct = interpolate(frame, [4, 28], [16, 100], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    return (
      <AbsoluteFill style={{ background: "#000000", overflow: "hidden" }}>
        <AbsoluteFill
          style={{
            padding: "240px 104px 340px 64px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            gap: 22,
          }}
        >
          {(scene.subtext || scene.footnote) && (
            <div
              style={{
                fontFamily: "'RF_Mono', monospace",
                fontSize: 21,
                letterSpacing: 3.2,
                textTransform: "uppercase",
                color: "rgba(255,255,255,0.52)",
                opacity: slam,
              }}
            >
              {scene.subtext || scene.footnote}
            </div>
          )}

          {/* Sleek Monochrome Verdict Bar */}
          <div
            style={{
              width: "100%",
              height: 112,
              background: "rgba(255,255,255,0.08)",
              overflow: "hidden",
              position: "relative",
            }}
          >
            <div
              style={{
                width: `${sweepPct}%`,
                height: "100%",
                background: "linear-gradient(90deg, #D8D8D8 0%, #FFFFFF 100%)",
                display: "flex",
                alignItems: "center",
                paddingLeft: 28,
              }}
            >
              <span
                style={{
                  fontFamily: "'RF_Condensed', 'RF_Inter', sans-serif",
                  fontSize: 78,
                  color: "#0A0A0A",
                  letterSpacing: 1,
                }}
              >
                {stat.big_value}
              </span>
            </div>
          </div>

          {(stat.label || scene.headline) && (
            <div
              style={{
                marginTop: 8,
                fontFamily: "'RF_SerifItalic', 'RF_Serif', Georgia, serif",
                fontStyle: "italic",
                fontSize: 44,
                lineHeight: 1.28,
                color: "rgba(255,255,255,0.86)",
                opacity: slam,
              }}
            >
              {stat.label || scene.headline.replace(/\*/g, "")}
            </div>
          )}
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  // MODE A: Animated Stripe-Style Rising Revenue / Growth Chart Card!
  if (stat.chart_mode) {
    const prog = interpolate(frame, [6, Math.max(28, scene.durationFrames - 22)], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    const startP = parseNumeric(stat.chart_start_val || "$523");
    const endP = parseNumeric(stat.big_value || "$35,000");
    let displayCounter = stat.big_value;
    if (startP && endP) {
      // Smooth exponential growth curve matching SaaS MRR takeoff
      const eased = Math.pow(prog, 1.55);
      const cur = Math.round(startP.num + (endP.num - startP.num) * eased);
      displayCounter = `${endP.prefix}${cur.toLocaleString("en-US")}${endP.suffix}`;
    }

    const pts = [
      [0, 260],
      [90, 255],
      [180, 246],
      [270, 224],
      [360, 195],
      [450, 152],
      [540, 108],
      [630, 56],
      [720, 18],
    ];
    const lineD = pts.map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x} ${y}`).join(" ");
    const areaD = `${lineD} L 720 280 L 0 280 Z`;
    const clipW = Math.max(12, Math.round(720 * prog));

    return (
      <AbsoluteFill>
        <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />
        <AbsoluteFill
          style={{
            padding: "215px 96px 435px 72px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 26,
          }}
        >
          <div style={{ width: "100%", opacity: slam }}>
            <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={52} />
          </div>

          <div
            style={{
              width: "100%",
              background: "#FFFFFF",
              borderRadius: 22,
              border: `2px solid ${tokens.borderColor}`,
              boxShadow: tokens.cardShadow,
              padding: "32px 34px 26px 34px",
              display: "flex",
              flexDirection: "column",
              gap: 18,
              transform: `scale(${0.94 + 0.06 * slam})`,
              opacity: slam,
            }}
          >
            {/* Header row with real Brand Icon */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                <BrandIcon brand={stat.chart_brand || scene.brand_icon || "stripe"} size={38} />
                <div style={{ fontFamily: tokens.bodyFont, fontSize: 28, fontWeight: 600, color: "#475569" }}>
                  {stat.chart_subtitle || "Monthly revenue"}
                </div>
              </div>
              {stat.chart_date_range && (
                <div style={{ fontFamily: tokens.monoFont, fontSize: 20, color: "#94A3B8" }}>
                  {stat.chart_date_range}
                </div>
              )}
            </div>

            {/* Live Counting Hero Value */}
            <div
              style={{
                fontFamily: tokens.displayFont,
                fontSize: 84,
                fontWeight: 700,
                letterSpacing: -2,
                color: "#111827",
                lineHeight: 1.02,
              }}
            >
              {displayCounter}
            </div>

            {/* Animated Rising Chart */}
            <svg width="100%" height="280" viewBox="0 0 720 280" style={{ overflow: "visible" }}>
              <defs>
                <clipPath id="rfChartClip">
                  <rect x="0" y="0" width={clipW} height="280" />
                </clipPath>
                <linearGradient id="rfChartGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#635BFF" stopOpacity="0.24" />
                  <stop offset="100%" stopColor="#635BFF" stopOpacity="0.01" />
                </linearGradient>
              </defs>
              {/* Faint gridlines */}
              {[70, 140, 210].map((y) => (
                <line key={y} x1="0" y1={y} x2="720" y2={y} stroke="#E2E8F0" strokeWidth="1.5" strokeDasharray="6 6" />
              ))}
              <g clipPath="url(#rfChartClip)">
                <path d={areaD} fill="url(#rfChartGrad)" />
                <path d={lineD} fill="none" stroke="#635BFF" strokeWidth="5.5" strokeLinecap="round" strokeLinejoin="round" />
              </g>
            </svg>

            <div style={{ fontFamily: tokens.monoFont, fontSize: 18, color: "#94A3B8", textAlign: "center", letterSpacing: 1.6 }}>
              {scene.footnote || "ILLUSTRATION"}
            </div>
          </div>
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  // MODE B: Editorial Stacked Big-Number Blocks (e.g. "$500" white card + "3 hours" peach card!)
  if (stat.stack_mode && stat.compare_left && stat.compare_right) {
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
          <div style={{ width: "100%", opacity: slam }}>
            <RichHeadline text={scene.headline} accentColor={accent} tokens={tokens} fontSize={52} />
          </div>

          <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 20, marginTop: 10 }}>
            <div
              style={{
                width: "100%",
                background: tokens.cardBg,
                borderRadius: 22,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                padding: "46px 36px",
                textAlign: "center",
                transform: `translateY(${(1 - slam) * 32}px)`,
                opacity: slam,
              }}
            >
              <div style={{ fontFamily: tokens.monoFont, fontSize: 22, letterSpacing: 1.8, color: tokens.mutedInk, textTransform: "uppercase" }}>
                {stat.compare_left}
              </div>
              <div style={{ fontFamily: tokens.displayFont, fontSize: 108, fontWeight: 700, color: tokens.inkColor, lineHeight: 1.05, marginTop: 8 }}>
                {stat.compare_left_val || stat.big_value}
              </div>
            </div>

            <div
              style={{
                width: "100%",
                background: accent,
                borderRadius: 22,
                border: `2px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                padding: "46px 36px",
                textAlign: "center",
                transform: `translateY(${(1 - secondIn) * 40}px) scale(${0.95 + 0.05 * secondIn})`,
                opacity: secondIn,
              }}
            >
              <div style={{ fontFamily: tokens.monoFont, fontSize: 22, letterSpacing: 1.8, color: accentInk, opacity: 0.78, textTransform: "uppercase" }}>
                {stat.compare_right}
              </div>
              <div style={{ fontFamily: tokens.displayFont, fontSize: 104, fontWeight: 700, color: accentInk, lineHeight: 1.05, marginTop: 8 }}>
                {stat.compare_right_val || "FAST"}
              </div>
            </div>
          </div>

          <EditorialFootnote text={scene.footnote} tokens={tokens} />
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  const hasCompare = Boolean(stat.compare_left && stat.compare_right);

  return (
    <AbsoluteFill>
      <MotionBackdrop skin={skin} palette={palette} canvasMode={canvasMode} />

      <AbsoluteFill
        style={{
          padding: "210px 96px 460px 72px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 26,
        }}
      >
        {scene.subtext && (
          <div
            style={{
              alignSelf: isPaper ? "center" : "flex-start",
              background: accent,
              color: accentInk,
              fontFamily: tokens.displayFont,
              fontSize: 26,
              fontWeight: 800,
              textTransform: "uppercase",
              letterSpacing: 1.2,
              padding: "8px 22px",
              borderRadius: 999,
              border: tokens.bgIsLight ? `2px solid ${tokens.borderColor}` : "none",
            }}
          >
            {scene.subtext}
          </div>
        )}

        {hasCompare ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
            <RichHeadline
              text={scene.headline}
              accentColor={accent}
              tokens={tokens}
              fontSize={52}
              align={isPaper ? "center" : "left"}
            />

            {/* Top / Before Card — FIXED light-mode contrast using tokens.cardBg & tokens.inkColor! */}
            <div
              style={{
                transform: `translateX(${(1 - slam) * -70}px)`,
                opacity: slam,
                background: tokens.cardBg,
                borderRadius: tokens.cardRadius,
                border: `${tokens.borderWidth}px solid ${tokens.borderColor}`,
                boxShadow: tokens.cardShadow,
                padding: "30px 32px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <div style={{ fontFamily: tokens.bodyFont, fontSize: 34, fontWeight: 700, color: tokens.mutedInk }}>
                {stat.compare_left}
              </div>
              <div style={{ fontFamily: tokens.displayFont, fontSize: 52, fontWeight: 700, color: tokens.inkColor }}>
                {stat.compare_left_val || "OLD"}
              </div>
            </div>

            {/* Bottom / After Winner Card */}
            <div
              style={{
                transform: `translateX(${(1 - secondIn) * 70}px) scale(${0.95 + 0.05 * secondIn})`,
                opacity: secondIn,
                background: accent,
                borderRadius: tokens.cardRadius,
                border: `${tokens.borderWidth}px solid ${tokens.bgIsLight ? tokens.borderColor : "#FFFFFF"}`,
                boxShadow: tokens.cardShadow,
                padding: "36px 32px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <div style={{ fontFamily: tokens.bodyFont, fontSize: 36, fontWeight: 800, color: accentInk }}>
                {stat.compare_right}
              </div>
              <div style={{ fontFamily: tokens.displayFont, fontSize: 60, fontWeight: 800, color: accentInk }}>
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
              transform: `scale(${0.82 + 0.18 * slam})`,
              opacity: slam,
              display: "flex",
              flexDirection: "column",
              gap: 22,
            }}
          >
            <div
              style={{
                fontFamily: tokens.displayFont,
                fontSize: stat.big_value.length > 6 ? 100 : 132,
                fontWeight: 800,
                lineHeight: 0.98,
                color: tokens.bgIsLight ? tokens.inkColor : accent,
              }}
            >
              {stat.big_value}
            </div>
            <div
              style={{
                fontFamily: tokens.bodyFont,
                fontSize: 38,
                fontWeight: 700,
                lineHeight: 1.22,
                color: tokens.mutedInk,
              }}
            >
              {stat.label || scene.headline.replace(/\*/g, "")}
            </div>
            <div
              style={{
                width: "100%",
                height: 14,
                borderRadius: 99,
                background: tokens.bgIsLight ? "#E2E8F0" : "rgba(255,255,255,0.12)",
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