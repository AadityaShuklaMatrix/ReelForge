import React from "react";
import { Img, staticFile } from "remotion";

interface BrandIconProps {
  brand?: string | null;
  logoSrc?: string | null;
  size?: number;
}

/**
 * Pixel-sharp official vector brand marks (0ms offline) with automatic fallback
 * to dynamically fetched website favicons / Simple Icons SVGs via logoSrc.
 */
export const BrandIcon: React.FC<BrandIconProps> = ({ brand, logoSrc, size = 44 }) => {
  const key = (brand || "").toLowerCase().trim().replace(/[^a-z0-9]/g, "");

  if (key === "x" || key === "twitter") {
    return (
      <svg width={size} height={size} viewBox="0 0 24 24" fill="none">
        <path
          d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"
          fill="#111827"
        />
      </svg>
    );
  }

  if (key === "hackernews" || key === "hn") {
    return (
      <div
        style={{
          width: size,
          height: size,
          borderRadius: Math.round(size * 0.2),
          background: "#FF6600",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#FFFFFF",
          fontFamily: "'RF_Inter', sans-serif",
          fontWeight: 900,
          fontSize: Math.round(size * 0.62),
          lineHeight: 1,
          flexShrink: 0,
        }}
      >
        Y
      </div>
    );
  }

  if (key === "youtube" || key === "yt") {
    return (
      <svg width={Math.round(size * 1.28)} height={size} viewBox="0 0 36 26" fill="none">
        <rect width="36" height="26" rx="7" fill="#FF0000" />
        <polygon points="14.5,8 14.5,18 24,13" fill="#FFFFFF" />
      </svg>
    );
  }

  if (key === "stripe") {
    return (
      <div
        style={{
          width: size,
          height: size,
          borderRadius: Math.round(size * 0.24),
          background: "#635BFF",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#FFFFFF",
          fontFamily: "'RF_Inter', sans-serif",
          fontWeight: 900,
          fontSize: Math.round(size * 0.62),
          lineHeight: 1,
          flexShrink: 0,
        }}
      >
        S
      </div>
    );
  }

  if (key === "cursor" || key === "cursordirectory") {
    return (
      <div
        style={{
          width: size,
          height: size,
          borderRadius: Math.round(size * 0.22),
          background: "#111827",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          flexShrink: 0,
        }}
      >
        <svg width={Math.round(size * 0.68)} height={Math.round(size * 0.68)} viewBox="0 0 24 24" fill="none">
          <polygon points="12,2 21,7 21,17 12,22 3,17 3,7" stroke="#FFFFFF" strokeWidth="1.8" fill="rgba(255,255,255,0.12)" />
          <polygon points="12,2 21,7 12,12 3,7" fill="#FFFFFF" />
          <line x1="12" y1="12" x2="12" y2="22" stroke="#FFFFFF" strokeWidth="1.8" />
        </svg>
      </div>
    );
  }

  if (key === "github") {
    return (
      <svg width={size} height={size} viewBox="0 0 24 24" fill="#111827">
        <path d="M12 1.5C6.2 1.5 1.5 6.2 1.5 12c0 4.6 3 8.5 7.2 9.9.5.1.7-.2.7-.5v-1.8c-2.9.6-3.5-1.4-3.5-1.4-.5-1.2-1.2-1.5-1.2-1.5-1-.7.1-.7.1-.7 1.1.1 1.6 1.1 1.6 1.1 1 1.6 2.5 1.2 3.1.9.1-.7.4-1.2.7-1.4-2.3-.3-4.8-1.2-4.8-5.2 0-1.1.4-2.1 1.1-2.8-.1-.3-.5-1.3.1-2.8 0 0 .9-.3 2.9 1.1a10 10 0 0 1 5.3 0c2-1.4 2.9-1.1 2.9-1.1.6 1.5.2 2.5.1 2.8.7.7 1.1 1.7 1.1 2.8 0 4-2.5 4.9-4.8 5.2.4.3.7 1 .7 2v2.9c0 .3.2.6.7.5 4.2-1.4 7.2-5.3 7.2-9.9 0-5.8-4.7-10.5-10.5-10.5Z" />
      </svg>
    );
  }

  if (key === "reddit") {
    return (
      <div
        style={{
          width: size,
          height: size,
          borderRadius: 999,
          background: "#FF4500",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#FFFFFF",
          fontFamily: "'RF_Inter', sans-serif",
          fontWeight: 900,
          fontSize: Math.round(size * 0.56),
          flexShrink: 0,
        }}
      >
        r/
      </div>
    );
  }

  if (key === "linkedin") {
    return (
      <div
        style={{
          width: size,
          height: size,
          borderRadius: Math.round(size * 0.2),
          background: "#0A66C2",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#FFFFFF",
          fontFamily: "'RF_Inter', sans-serif",
          fontWeight: 900,
          fontSize: Math.round(size * 0.56),
          flexShrink: 0,
        }}
      >
        in
      </div>
    );
  }

  if (logoSrc) {
    return (
      <Img
        src={staticFile(logoSrc)}
        style={{
          width: size,
          height: size,
          borderRadius: Math.round(size * 0.22),
          objectFit: "contain",
          flexShrink: 0,
        }}
      />
    );
  }

  if (!brand) return null;
  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: Math.round(size * 0.22),
        background: "#1A1A1A",
        color: "#FFFFFF",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "'RF_Inter', sans-serif",
        fontWeight: 800,
        fontSize: Math.round(size * 0.52),
        flexShrink: 0,
      }}
    >
      {brand.trim().slice(0, 1).toUpperCase()}
    </div>
  );
};