"use client";

/**
 * The round account button in the header for signed-in people (it shows the
 * first letter of their name). Clicking it opens a small menu with their
 * name, email and a "Sign out" button. It closes on an outside click or Escape.
 */

import { useEffect, useRef, useState } from "react";
import { signOutUser } from "@/app/actions";

type Props = { name: string; email: string };

// The avatar button and its menu.
export function AccountMenu({ name, email }: Props) {
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);
  const initial = (name || email).trim().charAt(0).toUpperCase() || "?";

  // While the menu is open, a click outside it or the Escape key closes it.
  useEffect(() => {
    if (!open) return;
    const onClick = (event: MouseEvent) => {
      if (!boxRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={boxRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-label="Account menu"
        aria-haspopup="menu"
        aria-expanded={open}
        className="flex size-11 items-center justify-center rounded-full border border-line bg-brand-soft text-[15px] font-semibold text-brand-dark transition hover:border-[#C9D3DD]"
      >
        {initial}
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 top-[calc(100%+8px)] z-20 w-64 rounded-xl border border-line bg-white p-1.5 shadow-[0_16px_40px_-12px_rgba(10,37,64,0.22)]"
        >
          <div className="px-3 py-2.5">
            <p className="truncate text-sm font-semibold text-ink">{name}</p>
            <p className="truncate text-xs text-muted">{email}</p>
          </div>
          <div className="my-1 h-px bg-line-soft" />
          <form action={signOutUser}>
            <button
              type="submit"
              role="menuitem"
              className="flex min-h-11 w-full items-center rounded-lg px-3 text-sm text-ink hover:bg-canvas"
            >
              Sign out
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
