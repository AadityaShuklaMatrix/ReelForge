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

export const CalloutBadge: React.FC<Props> = ({ callout, triggerFrame, skin, palette }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!callout || triggerFrame === null || frame < triggerFrame) return null;

  const local = frame - triggerFrame;
  const maxLife = 68;
  if (local > maxLife) return null;

  const pop = spring({
    frame: local,
    fps,
    config: { damping: 11, stiffness: 280, mass: 0.55 },
  });
  const fadeOut = local > maxLife - 10 ? Math.max(0, (maxLife - local) / 10) : 1;
  const tokens = getSkinTokens(skin, palette);
  const bg = callout.badge_color || palette.accent_color || "#FFD60A";
  const fg = contrastTextOn(bg);

  return (
    <div
      style={{
        position: "absolute",
        top: 220,
        left: 64,
        zIndex: 40,
        transform: `scale(${0.4 + 0.6 * pop}) rotate(-2deg)`,
        opacity: fadeOut,
        background: bg,
        color: fg,
        fontFamily: tokens.displayFont,
        fontSize: 34,
        fontWeight: 900,
        letterSpacing: 1,
        textTransform: "uppercase",
        padding: "12px 26px",
        borderRadius: 18,
        border: `${Math.max(2, tokens.borderWidth)}px solid ${tokens.isLight ? "#111827" : "#FFFFFF"}`,
        boxShadow: tokens.isLight ? "6px 6px 0 #111827" : "0 14px 30px rgba(0,0,0,0.45)",
      }}
    >
      {callout.label}
    </div>
  );
};
