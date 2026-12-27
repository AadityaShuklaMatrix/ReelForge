import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { contrastTextOn, getSkinTokens } from "../skins";
import { CalloutSpec, PaletteSpec, SkinType } from "../types";

interface Props {
  callout?: CalloutSpec | null;
  triggerFrame: number | null;
  skin: SkinType;
  palette: PaletteSpec;
}

const SHORTCUT_KEY_RE = /^(CTRL|CMD|SHIFT|ALT|OPT|TAB|ESC|ENTER|WIN|SPACE|DEL|FN|F\d{1,2}|[A-Z0-9.])$/i;

function parseShortcutKeys(label: string): string[] | null {
  const clean = label.trim();
  if (!clean.includes("+")) return null;
  const parts = clean
    .split("+")
    .map((p) => p.trim().toUpperCase())
    .filter(Boolean);
  if (parts.length >= 2 && parts.length <= 4 && parts.every((p) => SHORTCUT_KEY_RE.test(p))) {
    return parts;
  }
  return null;
}

export const CalloutBadge: React.FC<Props> = ({ callout, triggerFrame, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!callout || triggerFrame === null || frame < triggerFrame) return null;

  const local = frame - triggerFrame;
  const maxLife = 86;
  if (local > maxLife) return null;

  const pop = spring({
    frame: local,
    fps,
    config: { damping: 11, stiffness: 290, mass: 0.55 },
  });
  const fadeOut = local > maxLife - 10 ? Math.max(0, (maxLife - local) / 10) : 1;
  const tokens = getSkinTokens(skin, palette);
  const bg = callout.badge_color || palette.accent_color || "#FFD60A";
  const fg = contrastTextOn(bg);
  const keys = parseShortcutKeys(callout.label);

  // Anchored dead-center in the focal zone (above captions at bottom: 300-370px, below headline/card)
  return (
    <div
      style={{
        position: "absolute",
        left: 56,
        right: 56,
        bottom: 525,
        zIndex: 45,
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        opacity: fadeOut,
        pointerEvents: "none",
      }}
    >
      {keys ? (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 14,
            padding: "18px 26px",
            borderRadius: 26,
            background: tokens.isLight ? "rgba(15, 23, 42, 0.94)" : "rgba(10, 14, 28, 0.94)",
            border: `4px solid ${bg}`,
            boxShadow: tokens.isLight ? "0 16px 0 #111827, 0 24px 48px rgba(0,0,0,0.35)" : "0 20px 50px rgba(0,0,0,0.65)",
            transform: `scale(${0.55 + 0.45 * pop}) translateY(${(1 - pop) * 28}px)`,
          }}
        >
          {keys.map((k, idx) => {
            const keyPop = spring({
              frame: Math.max(0, local - idx * 3),
              fps,
              config: { damping: 10, stiffness: 320, mass: 0.5 },
            });
            return (
              <React.Fragment key={`${k}-${idx}`}>
                {idx > 0 && (
                  <span
                    style={{
                      fontFamily: tokens.displayFont,
                      fontSize: 40,
                      fontWeight: 900,
                      color: bg,
                    }}
                  >
                    +
                  </span>
                )}
                <div
                  style={{
                    transform: `scale(${0.7 + 0.3 * keyPop})`,
                    background: bg,
                    color: fg,
                    fontFamily: tokens.displayFont,
                    fontSize: 42,
                    fontWeight: 900,
                    letterSpacing: 1.2,
                    padding: "12px 24px",
                    minWidth: 74,
                    textAlign: "center",
                    borderRadius: 16,
                    border: "3px solid #111827",
                    borderBottom: "9px solid #111827",
                    boxShadow: "inset 0 3px 0 rgba(255,255,255,0.45)",
                  }}
                >
                  {k}
                </div>
              </React.Fragment>
            );
          })}
        </div>
      ) : (
        <div
          style={{
            transform: `scale(${0.5 + 0.5 * pop}) translateY(${(1 - pop) * 24}px) rotate(-1.5deg)`,
            background: bg,
            color: fg,
            fontFamily: tokens.displayFont,
            fontSize: 44,
            fontWeight: 900,
            letterSpacing: 1.2,
            textTransform: "uppercase",
            padding: "16px 34px",
            borderRadius: 22,
            border: `${Math.max(3, tokens.borderWidth)}px solid ${tokens.isLight ? "#111827" : "#FFFFFF"}`,
            boxShadow: tokens.isLight ? "8px 8px 0 #111827" : "0 18px 40px rgba(0,0,0,0.55)",
            maxWidth: "100%",
            textAlign: "center",
          }}
        >
          {callout.label}
        </div>
      )}
    </div>
  );
};
