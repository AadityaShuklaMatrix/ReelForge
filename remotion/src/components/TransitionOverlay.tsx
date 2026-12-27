import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { TransitionType } from "../types";

interface Props {
  boundaryFrames: number[];
  style: TransitionType;
  accentColor: string;
}

export const TransitionOverlay: React.FC<Props> = ({ boundaryFrames, style, accentColor }) => {
  const frame = useCurrentFrame();
  if (style === "hard_cut") return null;

  const nearest = boundaryFrames.find((bf) => Math.abs(frame - bf) <= 3);
  if (nearest === undefined) return null;

  const delta = frame - nearest; // -3 .. +3
  const strength = interpolate(Math.abs(delta), [0, 3], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  if (style === "flash") {
    return (
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          zIndex: 80,
          background: "#FFFFFF",
          opacity: strength * 0.55,
        }}
      />
    );
  }

  if (style === "whip_pan") {
    const xPos = interpolate(delta, [-3, 3], [-1080, 1080]);
    return (
      <AbsoluteFill style={{ pointerEvents: "none", zIndex: 80, overflow: "hidden" }}>
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            width: 340,
            transform: `translateX(${xPos + 370}px) skewX(-14deg)`,
            background: `linear-gradient(90deg, transparent, ${accentColor}cc, #FFFFFFee, transparent)`,
            opacity: strength * 0.72,
          }}
        />
      </AbsoluteFill>
    );
  }

  // zoom_punch: crisp radial flash vignette
  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        zIndex: 80,
        background: `radial-gradient(circle, transparent 42%, ${accentColor}66 100%)`,
        opacity: strength * 0.65,
      }}
    />
  );
};
