/**
 * The home page, for now: the real Ratios header on top, and a placeholder
 * where the landing page (headline, map, question box, cards) comes next.
 * The header shows the logo straight away, then the year picker and the
 * sign-in or account button once they are loaded.
 */

import { Suspense } from "react";
import { Header, HeaderShell } from "@/components/Header";

// The page: header, then a placeholder for the landing page.
export default function Home() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <Suspense fallback={<HeaderShell />}>
        <Header />
      </Suspense>
      <main className="flex flex-1 items-center justify-center p-8">
        <p className="text-muted">The landing page comes in the next step.</p>
      </main>
    </div>
  );
}
