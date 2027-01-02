"use client";

/**
 * The header at the top of Ratios: logo on the left; on the right the tax
 * year picker, "Chat history" (signed-in people, on the landing page), the
 * "New chat" button (only during a conversation), either "Sign in with
 * Google" (guests) or the account button, and the emerald Canadian flag at
 * the far right.
 *
 * It no longer loads anything itself: the page loads who is signed in and
 * the tax years on the server, and passes them in. That lets the chat screen
 * know the chosen year too. HeaderShell is an empty bar of the same height,
 * shown for a moment while the page loads; the real header then appears and
 * its logo assembles itself once (it is not replayed on "New chat").
 */

import { signInWithGoogle } from "@/app/actions";
import type { SignedInUser, TaxYears } from "@/lib/types";
import { AccountMenu } from "./AccountMenu";
import { CanadaFlag } from "./CanadaFlag";
import { Logo } from "./Logo";
import { YearSelect } from "./YearSelect";

type Props = {
  user: SignedInUser;
  years: TaxYears | null;
  onYearChange: (year: number) => void;
  onNewChat?: () => void;
  onHistory?: () => void;
};

const bar =
  "relative z-10 flex flex-wrap items-center justify-between gap-4 border-b border-line-soft bg-white/85 px-6 py-3.5 backdrop-blur sm:px-8";
const ghostButton =
  "flex min-h-11 items-center gap-2 rounded-[10px] border border-line bg-white px-4 text-sm font-medium text-ink transition hover:border-[#C9D3DD] hover:shadow-sm";

// The empty placeholder bar shown while the page is loading, the same height
// as the real header, so nothing jumps and the logo animation plays only once.
export function HeaderShell() {
  return (
    <header className={bar}>
      <div className="h-[38px]" />
    </header>
  );
}

// The full header.
export function Header({ user, years, onYearChange, onNewChat, onHistory }: Props) {
  return (
    <header className={bar}>
      <Logo animated />
      <div className="flex items-center gap-2.5">
        {years && (
          <YearSelect
            years={years.available_years}
            drafts={years.draft_years}
            value={years.default_year}
            onChange={onYearChange}
          />
        )}

        {onHistory && (
          <button type="button" onClick={onHistory} className={ghostButton}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0A2540" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
              <path d="M3 3v5h5" />
              <path d="M12 7v5l3 2" />
            </svg>
            Chat history
          </button>
        )}

        {onNewChat && (
          <button type="button" onClick={onNewChat} className={ghostButton}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0A2540" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <path d="M12 5v14" />
              <path d="M5 12h14" />
            </svg>
            New chat
          </button>
        )}

        {user ? (
          <AccountMenu name={user.name} email={user.email} />
        ) : (
          <form action={signInWithGoogle}>
            <button type="submit" className={ghostButton}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0A2540" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21c0-4 3.6-7 8-7s8 3 8 7" />
              </svg>
              Sign in with Google
            </button>
          </form>
        )}

        <span className="flex items-center pl-1.5 drop-shadow-[0_1px_1px_rgba(10,37,64,0.08)]" title="Canada">
          <CanadaFlag width={40} />
        </span>
      </div>
    </header>
  );
}
