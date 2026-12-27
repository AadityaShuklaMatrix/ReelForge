import { PaletteSpec, SkinType } from "./types";

export interface SkinTokens {
  displayFont: string;
  bodyFont: string;
  cardRadius: number;
  borderWidth: number;
  borderColor: string;
  cardBg: string;
  cardShadow: string;
  isLight: boolean;
  bgIsLight: boolean;
  backdropPattern: "grid" | "sunburst" | "glow" | "dots";
  textStroke: string;
}

export function getSkinTokens(skin: SkinType, palette: PaletteSpec): SkinTokens {
  const bgIsLight = hexLuminance(palette.bg_primary) > 0.45;
  switch (skin) {
    case "comic_arcade":
      return {
        displayFont: "'RF_Display', 'RF_Bold', sans-serif",
        bodyFont: "'RF_Body', sans-serif",
        cardRadius: 28,
        borderWidth: 5,
        borderColor: "#111827",
        cardBg: "rgba(255, 255, 255, 0.96)",
        cardShadow: "10px 10px 0px #111827",
        isLight: true,
        bgIsLight,
        backdropPattern: "sunburst",
        textStroke: "3px #111827",
      };
    case "bold_viral":
      return {
        displayFont: "'RF_Bold', 'RF_Body', sans-serif",
        bodyFont: "'RF_Body', sans-serif",
        cardRadius: 24,
        borderWidth: 3,
        borderColor: palette.accent_color,
        cardBg: "rgba(15, 23, 42, 0.88)",
        cardShadow: `0 24px 60px rgba(0, 0, 0, 0.55), 0 0 0 1px rgba(255,255,255,0.08)`,
        isLight: false,
        bgIsLight,
        backdropPattern: "glow",
        textStroke: "2px rgba(0,0,0,0.85)",
      };
    case "sleek_promo":
      return {
        displayFont: "'RF_Body', sans-serif",
        bodyFont: "'RF_Body', sans-serif",
        cardRadius: 26,
        borderWidth: 2,
        borderColor: "rgba(255, 255, 255, 0.22)",
        cardBg: "rgba(18, 24, 38, 0.82)",
        cardShadow: "0 28px 70px rgba(0, 0, 0, 0.50)",
        isLight: false,
        bgIsLight,
        backdropPattern: "dots",
        textStroke: "0px transparent",
      };
    case "editorial":
    default:
      return {
        displayFont: "'RF_Bold', 'RF_Body', sans-serif",
        bodyFont: "'RF_Body', sans-serif",
        cardRadius: 20,
        borderWidth: 2,
        borderColor: "rgba(255, 255, 255, 0.16)",
        cardBg: "rgba(13, 18, 32, 0.88)",
        cardShadow: "0 24px 64px rgba(0, 0, 0, 0.55)",
        isLight: false,
        bgIsLight,
        backdropPattern: "grid",
        textStroke: "0px transparent",
      };
  }
}

export function hexLuminance(hex: string): number {
  const clean = hex.replace("#", "").trim();
  if (clean.length !== 6) return 0.2;
  const r = parseInt(clean.slice(0, 2), 16) / 255;
  const g = parseInt(clean.slice(2, 4), 16) / 255;
  const b = parseInt(clean.slice(4, 6), 16) / 255;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastTextOn(bgHex: string): string {
  return hexLuminance(bgHex) > 0.55 ? "#111827" : "#FFFFFF";
}
