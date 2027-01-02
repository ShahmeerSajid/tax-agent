"use client";

/**
 * The landing page: a light mint background with soft emerald glows, a faint
 * grid near the edges, the Canada map and a line-drawn maple leaf in the top
 * right (wide screens only); then the badge with the emerald
 * Canadian flag, the headline ("Tax Intelligence" in green), the subtitle,
 * the big question box, the four example cards and a small trust row.
 *
 * Its parts fade up one after another (the "fi" and d1…d7 styles in
 * globals.css). When it comes back after "New chat", afterSlide waits for
 * the slide to finish before fading in. This is pure CSS, so the page still
 * shows if JavaScript is slow, and people with "reduce motion" see no animation.
 */

import { useRef, useState } from "react";
import type { SignedInUser } from "@/lib/types";
import { CanadaFlag, MapleLeafOutline } from "./CanadaFlag";
import { Composer } from "./Composer";
import { SuggestionCards } from "./SuggestionCards";

type Props = {
  user: SignedInUser;
  onAsk: (question: string) => void;
  afterSlide: boolean;
};

const TRUST = ["Official tax data", "Deterministic calculations", "Source-backed answers"];

// The whole landing page. Keeps what is typed in the question box.
export function Landing({ user, onAsk, afterSlide }: Props) {
  const [question, setQuestion] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // A card fills the question box and puts the cursor in it.
  const pick = (text: string) => {
    setQuestion(text);
    inputRef.current?.focus();
  };

  return (
    <div className={`landing-bg flex min-h-full flex-col ${afterSlide ? "after-slide" : ""}`}>
      <MapleLeafOutline className="leaf-deco fi d2" />
      <main className="relative mx-auto flex w-full max-w-[1160px] flex-1 flex-col items-center gap-9 px-6 pb-8 pt-16 sm:pt-[76px]">
        <div className="hero-veil flex max-w-[860px] flex-col items-center gap-5 text-center">
          <span className="fi d1 inline-flex items-center gap-2.5 rounded-full border border-brand-line bg-white/85 py-1.5 pl-2 pr-3.5 text-[13px] font-medium text-brand-dark shadow-[0_1px_2px_rgba(10,37,64,0.04)]">
            <CanadaFlag width={26} />
            Powered by official Canadian tax data
          </span>
          <h1 className="fi d2 text-balance text-[clamp(40px,5.4vw,64px)] font-bold leading-[1.04] tracking-[-0.038em] text-ink">
            Canadian Income <span className="text-brand">Tax Intelligence</span>.
          </h1>
          <p className="fi d3 max-w-[640px] text-balance text-lg leading-relaxed text-body">
            AI-powered income tax insights, precise calculations, and financial scenarios backed by official Canadian
            tax data.
          </p>
        </div>

        <div className="fi d4 w-full max-w-[780px]">
          <Composer
            large
            value={question}
            onChange={setQuestion}
            onSubmit={() => onAsk(question.trim())}
            placeholder="How much will I take home on a $90,000 salary in Ontario?"
            label="Ask a tax question"
            inputRef={inputRef}
          />
        </div>

        <div className="fi d5 w-full">
          <SuggestionCards onPick={pick} />
        </div>

        <ul className="fi d6 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-[13px] font-medium text-muted" aria-label="Why Ratios">
          {TRUST.map((item, index) => (
            <li key={item} className="flex items-center gap-5">
              {index > 0 && <span aria-hidden="true" className="size-1 rounded-full bg-[#B7DCCB]" />}
              <span className="flex items-center gap-1.5">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#047857" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M20 6 9 17l-5-5" />
                </svg>
                {item}
              </span>
            </li>
          ))}
        </ul>
      </main>

      <footer className="fi d7 relative px-6 pb-7 pt-3 text-center">
        {!user && (
          <p className="mb-2 text-[13px] text-body">
            You can ask questions without an account. Sign in to save your chat history.
          </p>
        )}
        <p className="mx-auto max-w-[640px] text-xs leading-relaxed text-muted">
          Ratios provides general tax information and estimates for informational purposes only. It is not a
          substitute for professional tax advice.
        </p>
      </footer>
    </div>
  );
}
