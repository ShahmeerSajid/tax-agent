/**
 * Canadian symbols in Ratios emerald, both decorative (screen readers skip them):
 * - CanadaFlag: a small stylized flag, with the two side bands and a
 *   simplified maple leaf in green on a pale mint centre. Each flag gets its
 *   own id for its rounded corners, so several flags can be on one page.
 * - MapleLeafOutline: a large maple leaf drawn only in thin green lines (an
 *   outer outline and a fainter inner one), for the landing page's top right.
 */

import { useId } from "react";

export const LEAF =
  "M50 2 L56 15 L63 11 L60 36 L70 27 L74 33 L95 26 L88 44 L94 50 L70 62 L74 70 L54 70 L53 88 L47 88 L46 70 L26 70 L30 62 L6 50 L12 44 L5 26 L26 33 L30 27 L40 36 L37 11 L44 15 Z";

// The large line-drawn maple leaf. Its lines stay thin at any size
// (non-scaling stroke), and it is tilted slightly for a lighter feel.
export function MapleLeafOutline({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="-6 -6 112 112" aria-hidden="true" className={className}>
      <g transform="rotate(12 50 50)" fill="none" stroke="#047857" strokeLinejoin="round" strokeLinecap="round">
        <path d={LEAF} strokeWidth="1.6" strokeOpacity="0.42" vectorEffect="non-scaling-stroke" />
        <path d={LEAF} transform="translate(50 47) scale(0.84) translate(-50 -47)" strokeWidth="1" strokeOpacity="0.22" vectorEffect="non-scaling-stroke" />
      </g>
    </svg>
  );
}

// The flag, drawn at any width (the height is half the width).
export function CanadaFlag({ width = 24 }: { width?: number }) {
  const clipId = `flag-${useId().replace(/:/g, "")}`;
  return (
    <svg width={width} height={width / 2} viewBox="0 0 96 48" aria-hidden="true" className="flex-none">
      <defs>
        <clipPath id={clipId}>
          <rect width="96" height="48" rx="7" />
        </clipPath>
      </defs>
      <g clipPath={`url(#${clipId})`}>
        <rect width="96" height="48" fill="#ECFDF5" />
        <rect width="24" height="48" fill="#047857" />
        <rect x="72" width="24" height="48" fill="#047857" />
        <path d={LEAF} transform="translate(33 10) scale(0.3)" fill="#047857" />
      </g>
      <rect x="0.75" y="0.75" width="94.5" height="46.5" rx="6.5" fill="none" stroke="#B7DCCB" strokeWidth="1.5" />
    </svg>
  );
}
