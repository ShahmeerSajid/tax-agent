/**
 * The Ratios "R" monogram, drawn as a scalable SVG: a deep forest-green R
 * made of folded ribbons (a lighter emerald bowl at the top right, a mint
 * ribbon sweeping up from the lower left), a white maple leaf cut out of the
 * upper part, and three white rising bars cut out of the lower part.
 *
 * Each piece has its own class (rm-base, rm-bowl, rm-swoosh, rm-bar,
 * rm-leaf), so the "brand-anim" styles in globals.css can assemble the logo
 * piece by piece when the page first opens. The leaf's size and position sit
 * on a wrapping group, so the animation (which turns the leaf around its own
 * centre) can never move it out of place. Every copy gets its own ids for
 * its colour gradients, so several logos can be on one page.
 */

import { useId } from "react";

const R_SHAPE = "M0 5 Q0 0 5 0 L66 0 C84 0 97 13 97 30 C97 45 87 56 70 58 L54 48 L100 100 L0 100 Z";
const LEAF =
  "M50 2 L56 15 L63 11 L60 36 L70 27 L74 33 L95 26 L88 44 L94 50 L70 62 L74 70 L54 70 L53 88 L47 88 L46 70 L26 70 L30 62 L6 50 L12 44 L5 26 L26 33 L30 27 L40 36 L37 11 L44 15 Z";

// The monogram at any size (width and height are the same).
export function RatiosMark({ size = 36 }: { size?: number }) {
  const id = useId().replace(/:/g, "");
  const ref = (name: string) => `url(#${name}-${id})`;

  return (
    <svg width={size} height={size} viewBox="-2 -2 104 104" aria-hidden="true" className="ratios-mark flex-none overflow-visible">
      <defs>
        <linearGradient id={`base-${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#1f6b40" />
          <stop offset="1" stopColor="#0f3d24" />
        </linearGradient>
        <linearGradient id={`bowl-${id}`} x1="0.2" y1="0" x2="1" y2="0.8">
          <stop offset="0" stopColor="#3f9a63" />
          <stop offset="0.55" stopColor="#2a7a4b" />
          <stop offset="1" stopColor="#175633" />
        </linearGradient>
        <linearGradient id={`mint-${id}`} x1="0" y1="1" x2="0.9" y2="0.2">
          <stop offset="0" stopColor="#8fe9b4" />
          <stop offset="0.6" stopColor="#5cc98a" />
          <stop offset="1" stopColor="#2f9a5c" />
        </linearGradient>
        <linearGradient id={`shine-${id}`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#c9f7da" />
          <stop offset="1" stopColor="#7fd9a3" />
        </linearGradient>
        <clipPath id={`clip-${id}`}>
          <path d={R_SHAPE} />
        </clipPath>
      </defs>

      <g clipPath={ref("clip")}>
        <rect className="rm-base" x="0" y="0" width="100" height="100" fill={ref("base")} />
        <g className="rm-bowl">
          <path d="M40 0 L66 0 C84 0 97 13 97 30 C97 45 87 56 70 58 L54 48 C66 46 74 38 74 28 C74 16 64 8 50 8 Z" fill={ref("bowl")} />
          <path d="M50 8 C64 8 74 16 74 28 C74 38 66 46 54 48 L60 52 C74 48 82 40 82 28 C82 14 70 4 54 4 Z" fill="#0f3d24" opacity="0.22" />
        </g>
        <g className="rm-swoosh">
          <path d="M0 70 C16 58 34 50 53 47 L62 56 L48 100 L0 100 Z" fill={ref("mint")} />
          <path d="M0 70 C16 58 34 50 53 47 L56 50 C37 53 19 61 0 74 Z" fill={ref("shine")} opacity="0.9" />
        </g>
        <path className="rm-base" d="M53 47 L100 100 L62 100 L46 58 Z" fill="#0f3d24" opacity="0.25" />
      </g>

      <g fill="#ffffff">
        <rect className="rm-bar rm-bar1" x="11" y="85" width="7" height="15" />
        <rect className="rm-bar rm-bar2" x="22" y="76" width="7" height="24" />
        <rect className="rm-bar rm-bar3" x="33" y="66" width="7" height="34" />
      </g>
      <g transform="translate(22 7) scale(0.39)">
        <path className="rm-leaf" d={LEAF} fill="#ffffff" />
      </g>
    </svg>
  );
}
