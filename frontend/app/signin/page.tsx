/**
 * The Ratios sign-in page, at /signin. It shows the brand lockup (animated),
 * a short card explaining what signing in gives you, the "Continue with
 * Google" button, and a link to keep using Ratios without an account.
 *
 * Auth.js also sends people here when signing in goes wrong (see auth.ts),
 * with a code in the address such as ?error=AccessDenied; the page then
 * shows a plain-English message above the button. Reading the address can
 * only happen for a real visitor, so that part sits inside <Suspense>.
 */

import { Suspense } from "react";
import Link from "next/link";
import { signInWithGoogle } from "@/app/actions";
import { Logo } from "@/components/Logo";

const MESSAGES: Record<string, string> = {
  AccessDenied:
    "This Google account can't sign in yet. While Ratios is being tested, only approved accounts can sign in.",
  Configuration: "Sign-in isn't set up correctly right now. Please try again later.",
  Verification: "That sign-in link has expired or was already used. Please try again.",
};

type PageProps = { searchParams: Promise<{ error?: string | string[] }> };

// Shows a short message when Auth.js sent the visitor here after a problem.
async function SignInError({ searchParams }: PageProps) {
  const { error } = await searchParams;
  const code = Array.isArray(error) ? error[0] : error;
  if (!code) return null;
  return (
    <p role="alert" className="rounded-xl border border-[#F3D3D3] bg-[#FDF6F6] px-4 py-3 text-sm leading-relaxed text-[#8A2C2C]">
      {MESSAGES[code] ?? "Sign-in didn't work. Please try again."}
    </p>
  );
}

// The page: brand, card, Google button and the guest link.
export default function SignInPage(props: PageProps) {
  return (
    <div className="landing-bg flex min-h-screen flex-col items-center justify-center px-6 py-12">
      <div className="relative flex w-full max-w-[440px] flex-col items-center gap-10">
        <Logo size="large" animated />

        <div className="fi d4 flex w-full flex-col gap-5 rounded-2xl border border-line bg-white p-7 shadow-[0_1px_2px_rgba(10,37,64,0.04),0_20px_48px_-24px_rgba(10,37,64,0.22)]">
          <div className="flex flex-col gap-1.5">
            <h1 className="text-xl font-semibold tracking-tight text-ink">Sign in to Ratios</h1>
            <p className="text-sm leading-relaxed text-body">
              Save your chats and come back to them on any device. We only keep your name, email and chats, and
              never see your Google password.
            </p>
          </div>

          <Suspense fallback={null}>
            <SignInError searchParams={props.searchParams} />
          </Suspense>

          <form action={signInWithGoogle}>
            <button
              type="submit"
              className="flex min-h-12 w-full items-center justify-center gap-2.5 rounded-xl bg-brand px-5 text-[15px] font-semibold text-white transition hover:bg-brand-dark"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21c0-4 3.6-7 8-7s8 3 8 7" />
              </svg>
              Continue with Google
            </button>
          </form>

          <Link href="/" className="text-center text-sm font-medium text-brand-dark hover:underline">
            Continue without an account
          </Link>
        </div>

        <p className="fi d6 max-w-[380px] text-center text-xs leading-relaxed text-muted">
          Ratios provides general tax information and estimates for informational purposes only. It is not a
          substitute for professional tax advice.
        </p>
      </div>
    </div>
  );
}
