import React from "react";
import { contrastTextOn, SkinTokens } from "../skins";

interface RichHeadlineProps {
  text: string;
  accentColor: string;
  tokens: SkinTokens;
  color?: string;
  fontSize?: number;
  align?: "left" | "center";
  inverted?: boolean;
}

/**
 * Renders editorial headlines with inline *highlighted* phrases styled in crisp serif italic
 * on an accent highlighter pill (e.g., "Built in *3 hours*" or "So how does it *make money*?").
 */
export const RichHeadline: React.FC<RichHeadlineProps> = ({
  text,
  accentColor,
  tokens,
  color,
  fontSize = 54,
  align = "center",
  inverted = false,
}) => {
  const parts = text.split(/(\*[^*]+\*)/g).filter(Boolean);
  const ink = color || (inverted ? "#FFFFFF" : tokens.inkColor);
  const pillInk = contrastTextOn(accentColor);

  return (
    <div
      style={{
        fontFamily: tokens.displayFont,
        fontSize,
        fontWeight: 700,
        lineHeight: 1.24,
        letterSpacing: -0.6,
        color: ink,
        textAlign: align,
        wordBreak: "break-word",
      }}
    >
      {parts.map((part, idx) => {
        if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
          const inner = part.slice(1, -1);
          return (
            <span
              key={idx}
              style={{
                fontFamily: tokens.serifFont,
                fontStyle: "italic",
                fontWeight: 700,
                background: accentColor,
                color: pillInk,
                padding: "2px 16px 4px 14px",
                borderRadius: 12,
                display: "inline-block",
                marginLeft: 4,
                marginRight: 4,
                lineHeight: 1.12,
              }}
            >
              {inner}
            </span>
          );
        }
        return <span key={idx}>{part}</span>;
      })}
    </div>
  );
};

export const EditorialFootnote: React.FC<{ text?: string | null; tokens: SkinTokens }> = ({ text, tokens }) => {
  if (!text) return null;
  return (
    <div
      style={{
        fontFamily: tokens.monoFont,
        fontSize: 20,
        fontWeight: 500,
        letterSpacing: 1.4,
        textTransform: "uppercase",
        color: tokens.mutedInk,
        textAlign: "center",
        opacity: 0.78,
        marginTop: 4,
      }}
    >
      {text}
    </div>
  );
};