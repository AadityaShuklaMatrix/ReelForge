import { PaletteSpec, SkinType } from "./types";

export interface SkinTokens {
  displayFont: string;
  bodyFont: string;
  serifFont: string;
  monoFont: string;
  cardRadius: number;
  borderWidth: number;
  borderColor: string;
  cardBg: string;
  cardShadow: string;
  inkColor: string;
  mutedInk: string;
  isLight: boolean;
  bgIsLight: boolean;
  backdropPattern: "grid" | "sunburst" | "glow" | "dots";
  textStroke: string;
}

export function hexLuminance(hex: string): number {
  const clean = (hex || "").replace("#", "").trim();
  if (clean.length !== 6) return 0.2;
  const r = parseInt(clean.slice(0, 2), 16) / 255;
  const g = parseInt(clean.slice(2, 4), 16) / 255;
  const b = parseInt(clean.slice(4, 6), 16) / 255;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastTextOn(bgHex: string): string {
  return hexLuminance(bgHex) > 0.52 ? "#1A1A1A" : "#FFFFFF";
}

export function getSkinTokens(skin: SkinType, palette: PaletteSpec): SkinTokens {
  const bgIsLight = hexLuminance(palette.bg_primary) > 0.45;
  switch (skin) {
    case "comic_arcade":
      return {
        displayFont: "'RF_Display', 'RF_Bold', sans-serif",
        bodyFont: "'RF_Body', sans-serif",
        serifFont: "'RF_Serif', Georgia, serif",
        monoFont: "'RF_Mono', monospace",
        cardRadius: 28,
        borderWidth: 5,
        borderColor: "#111827",
        cardBg: "rgba(255, 255, 255, 0.96)",
        cardShadow: "10px 10px 0px #111827",
        inkColor: "#111827",
        mutedInk: "#475569",
        isLight: true,
        bgIsLight,
        backdropPattern: "sunburst",
        textStroke: "3px #111827",
      };
    case "bold_viral":
      return {
        displayFont: "'RF_Bold', 'RF_Inter', sans-serif",
        bodyFont: "'RF_Inter', 'RF_Body', sans-serif",
        serifFont: "'RF_Serif', Georgia, serif",
        monoFont: "'RF_Mono', monospace",
        cardRadius: 24,
        borderWidth: 3,
        borderColor: palette.accent_color,
        cardBg: bgIsLight ? "#FFFFFF" : "rgba(15, 23, 42, 0.88)",
        cardShadow: bgIsLight
          ? "0 16px 40px rgba(15, 23, 42, 0.12)"
          : "0 24px 60px rgba(0, 0, 0, 0.55), 0 0 0 1px rgba(255,255,255,0.08)",
        inkColor: bgIsLight ? "#111827" : "#FFFFFF",
        mutedInk: bgIsLight ? "#475569" : "#CBD5E1",
        isLight: bgIsLight,
        bgIsLight,
        backdropPattern: "glow",
        textStroke: bgIsLight ? "0px transparent" : "2px rgba(0,0,0,0.85)",
      };
    case "sleek_promo":
      return {
        displayFont: "'RF_Inter', sans-serif",
        bodyFont: "'RF_Inter', sans-serif",
        serifFont: "'RF_Serif', Georgia, serif",
        monoFont: "'RF_Mono', monospace",
        cardRadius: 24,
        borderWidth: 2,
        borderColor: bgIsLight ? "rgba(15, 23, 42, 0.16)" : "rgba(255, 255, 255, 0.22)",
        cardBg: bgIsLight ? "#FFFFFF" : "rgba(18, 24, 38, 0.86)",
        cardShadow: bgIsLight
          ? "0 18px 46px rgba(15, 23, 42, 0.10)"
          : "0 28px 70px rgba(0, 0, 0, 0.50)",
        inkColor: bgIsLight ? "#111827" : "#FFFFFF",
        mutedInk: bgIsLight ? "#475569" : "#94A3B8",
        isLight: bgIsLight,
        bgIsLight,
        backdropPattern: "dots",
        textStroke: "0px transparent",
      };
    case "editorial":
    default:
      return {
        displayFont: "'RF_Inter', sans-serif",
        bodyFont: "'RF_Inter', sans-serif",
        serifFont: "'RF_Serif', Georgia, serif",
        monoFont: "'RF_Mono', monospace",
        cardRadius: 20,
        borderWidth: 2,
        borderColor: bgIsLight ? "rgba(26, 26, 26, 0.28)" : "rgba(255, 255, 255, 0.18)",
        cardBg: bgIsLight ? "#FFFFFF" : "rgba(13, 18, 32, 0.90)",
        cardShadow: bgIsLight
          ? "0 14px 36px rgba(26, 26, 26, 0.08)"
          : "0 24px 64px rgba(0, 0, 0, 0.55)",
        inkColor: bgIsLight ? "#1A1A1A" : "#FFFFFF",
        mutedInk: bgIsLight ? "#57534E" : "#CBD5E1",
        isLight: bgIsLight,
        bgIsLight,
        backdropPattern: "grid",
        textStroke: "0px transparent",
      };
  }
}