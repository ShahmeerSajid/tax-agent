"use client";

/**
 * The tax year picker in the header. It shows the chosen year; clicking it
 * opens a small list where only finalized years can be picked. Draft years
 * (still being checked by the agents) are shown greyed out as "Being verified".
 * The years come from FastAPI's /tax-years, so nothing is hard-coded here.
 *
 * It closes when you pick a year, click outside it, or press Escape, and it
 * works with the keyboard (Tab, Enter, Escape).
 */

import { useEffect, useRef, useState } from "react";

type Props = {
  years: number[];
  drafts: number[];
  value: number;
  onChange?: (year: number) => void;
};

// The picker button and its list of years.
export function YearSelect({ years, drafts, value, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState(value);
  const boxRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  // While the list is open, a click anywhere outside it, or the Escape key,
  // closes it (Escape also puts keyboard focus back on the button).
  useEffect(() => {
    if (!open) return;
    const onClick = (event: MouseEvent) => {
      if (!boxRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  // Picks a year, closes the list and tells the parent page.
  const choose = (year: number) => {
    setSelected(year);
    setOpen(false);
    onChange?.(year);
    buttonRef.current?.focus();
  };

  return (
    <div ref={boxRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen(!open)}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="flex min-h-11 items-center gap-2.5 rounded-[10px] border border-line bg-white px-3.5 text-ink transition hover:border-[#C9D3DD] hover:shadow-sm"
      >
        <span className="text-[13px] text-muted">Tax year</span>
        <span className="text-sm font-semibold tabular-nums">{selected}</span>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#596779" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="m6 9 6 6 6-6" />
        </svg>
      </button>

      {open && (
        <div
          role="listbox"
          aria-label="Tax year"
          className="absolute right-0 top-[calc(100%+8px)] z-20 w-64 rounded-xl border border-line bg-white p-1.5 shadow-[0_16px_40px_-12px_rgba(10,37,64,0.22)]"
        >
          {years.map((year) => (
            <button
              key={year}
              type="button"
              role="option"
              aria-selected={year === selected}
              onClick={() => choose(year)}
              className={`flex min-h-11 w-full items-center justify-between rounded-lg px-3 text-sm ${
                year === selected ? "bg-brand-soft font-semibold text-brand-dark" : "text-ink hover:bg-canvas"
              }`}
            >
              {year}
              {year === selected && (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#047857" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M20 6 9 17l-5-5" />
                </svg>
              )}
            </button>
          ))}
          {drafts.map((year) => (
            <div
              key={year}
              role="option"
              aria-selected={false}
              aria-disabled="true"
              className="flex min-h-11 items-center justify-between px-3 text-sm text-faint"
            >
              {year}
              <span className="rounded-full bg-[#F3F5F8] px-2 py-0.5 text-xs text-muted">Being verified</span>
            </div>
          ))}
          <p className="mx-3 mb-2 mt-1 text-xs leading-relaxed text-muted">
            Only finalized tax years can be selected.
          </p>
        </div>
      )}
    </div>
  );
}
