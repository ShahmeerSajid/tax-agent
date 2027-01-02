/**
 * The header at the top of every Ratios page: logo on the left; on the right
 * the tax year picker, an optional "New chat" button, and either "Sign in
 * with Google" (guests) or the account button (signed-in people).
 *
 * It is built on the server: it asks Auth.js who is signed in and asks
 * FastAPI which tax years exist. Both can only happen for a real visitor, so
 * pages show HeaderShell (just the logo) for a moment, inside <Suspense>,
 * while this loads.
 */

import { connection } from "next/server";
import { auth } from "@/auth";
import { signInWithGoogle } from "@/app/actions";
import { getPublic } from "@/lib/backend";
import { AccountMenu } from "./AccountMenu";
import { Logo } from "./Logo";
import { YearSelect } from "./YearSelect";

type TaxYears = { available_years: number[]; draft_years: number[]; default_year: number };

const bar = "flex flex-wrap items-center justify-between gap-4 border-b border-line-soft bg-white/85 px-6 py-3.5 backdrop-blur sm:px-8";

// The quick placeholder header (logo only) shown while Header loads, so the
// page never jumps.
export function HeaderShell() {
  return (
    <header className={bar}>
      <Logo />
    </header>
  );
}

// The full header. newChat: show the "New chat" button (on the chat screen).
export async function Header({ newChat = false }: { newChat?: boolean }) {
  await connection();
  const [session, years] = await Promise.all([auth(), getPublic<TaxYears>("/tax-years")]);

  return (
    <header className={bar}>
      <Logo />
      <div className="flex items-center gap-2.5">
        {years && (
          <YearSelect years={years.available_years} drafts={years.draft_years} value={years.default_year} />
        )}

        {newChat && (
          <a
            href="/"
            className="flex min-h-11 items-center gap-2 rounded-[10px] border border-line bg-white px-4 text-sm font-medium text-ink transition hover:border-[#C9D3DD] hover:shadow-sm"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0A2540" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <path d="M12 5v14" />
              <path d="M5 12h14" />
            </svg>
            New chat
          </a>
        )}

        {session?.user ? (
          <AccountMenu name={session.user.name ?? ""} email={session.user.email ?? ""} />
        ) : (
          <form action={signInWithGoogle}>
            <button
              type="submit"
              className="flex min-h-11 items-center gap-2 rounded-[10px] border border-line bg-white px-4 text-sm font-medium text-ink transition hover:border-[#C9D3DD] hover:shadow-sm"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0A2540" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21c0-4 3.6-7 8-7s8 3 8 7" />
              </svg>
              Sign in with Google
            </button>
          </form>
        )}
      </div>
    </header>
  );
}
