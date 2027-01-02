/**
 * A temporary test page for Google sign-in. It shows either a "Sign in with
 * Google" button or your name and email with a "Sign out" button. The real
 * Ratios landing page from the design replaces this in a later step; this
 * only proves sign-in works end to end.
 *
 * Why the page is split in two: Next.js 16 tries to build pages ahead of time
 * ("prerendering"). Checking who is signed in can only happen when a real
 * visitor arrives, and Auth.js uses random values while reading the sign-in
 * cookie, which Next.js refuses during prerendering. So the heading is built
 * ahead of time, and the sign-in part (AuthStatus) waits for a real request
 * with connection(), inside <Suspense> so the rest of the page can show first.
 *
 * The buttons use server actions ("use server"): the click runs signIn or
 * signOut on the server, so no secret ever reaches the browser.
 */

import { Suspense } from "react";
import { connection } from "next/server";
import { auth, signIn, signOut } from "@/auth";

// The page: a heading that is ready straight away, and the sign-in status,
// which shows "Checking sign-in…" for a moment until it is known.
export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-white p-8 font-sans text-[#0A2540]">
      <h1 className="text-3xl font-semibold tracking-tight">Ratios sign-in test</h1>
      <Suspense fallback={<p className="text-[#596779]">Checking sign-in…</p>}>
        <AuthStatus />
      </Suspense>
    </main>
  );
}

// Waits for a real visitor (connection), asks Auth.js who is signed in, and
// shows their details with a sign-out button, or the sign-in button.
async function AuthStatus() {
  await connection();
  const session = await auth();

  if (!session?.user) {
    return (
      <form
        action={async () => {
          "use server";
          await signIn("google");
        }}
      >
        <button
          type="submit"
          className="min-h-11 rounded-lg bg-[#047857] px-5 font-medium text-white hover:bg-[#065F46]"
        >
          Sign in with Google
        </button>
      </form>
    );
  }

  return (
    <>
      <p className="text-[#425466]">
        Signed in as <strong>{session.user.name}</strong> ({session.user.email})
      </p>
      <p className="text-sm text-[#596779]">
        Google id saved in your session: {session.googleSub ? "yes" : "no"}
      </p>
      <form
        action={async () => {
          "use server";
          await signOut();
        }}
      >
        <button
          type="submit"
          className="min-h-11 rounded-lg border border-[#E3E8EE] px-4 font-medium hover:border-[#C9D3DD]"
        >
          Sign out
        </button>
      </form>
    </>
  );
}
