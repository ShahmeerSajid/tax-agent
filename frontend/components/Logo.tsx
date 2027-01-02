/**
 * The Ratios brand lockup: the R monogram on the left, a thin mint divider,
 * then the "Ratios." wordmark (bold geometric type in deep forest green, with
 * an emerald full stop) and the line "Intelligence behind every taxed
 * dollar." in a muted grey-green. On phones only the monogram and the
 * wordmark show.
 *
 * With animated, the lockup assembles itself when it first appears: the
 * monogram's pieces come together, then the divider draws, the wordmark wipes
 * in and the subtitle fades up (the "brand-anim" styles in globals.css).
 *
 * LogoMark is the monogram on its own, used next to assistant answers.
 */

import { RatiosMark } from "./RatiosMark";

// The monogram alone, at any size.
export function LogoMark({ size = 30 }: { size?: number }) {
  return <RatiosMark size={size} />;
}

type LogoProps = { size?: "header" | "large"; animated?: boolean };

// The full lockup. "header" for the top bar, "large" for the sign-in page.
export function Logo({ size = "header", animated = false }: LogoProps) {
  const large = size === "large";
  return (
    <div className={`flex items-center ${large ? "gap-5" : "gap-3"} ${animated ? "brand-anim" : ""}`}>
      <RatiosMark size={large ? 76 : 38} />
      <span
        aria-hidden="true"
        className={`brand-divider hidden w-[1.5px] rounded-full bg-[#A7E3C2] sm:block ${large ? "h-16" : "h-8"}`}
      />
      <div className="flex flex-col">
        <span
          className={`brand-word font-display font-bold leading-none tracking-[-0.035em] text-forest ${large ? "text-[48px]" : "text-[24px]"}`}
        >
          Ratios<span className="text-[#2E9E5B]">.</span>
        </span>
        <span
          className={`brand-sub hidden font-display font-medium text-sage sm:block ${large ? "mt-2 text-[17px]" : "mt-1 text-[12px]"}`}
        >
          Intelligence behind every taxed dollar.
        </span>
      </div>
    </div>
  );
}
