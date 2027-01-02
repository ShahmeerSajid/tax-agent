/**
 * The Ratios home page. On the server it finds out who is signed in and asks
 * FastAPI which tax years exist, then hands both to ChatApp, which draws the
 * header, the landing page and the conversation.
 *
 * Those two checks can only happen for a real visitor (connection()), so the
 * logo-only header shows for a moment inside <Suspense> while they load.
 */

import { Suspense } from "react";
import { connection } from "next/server";
import { auth } from "@/auth";
import { ChatApp } from "@/components/ChatApp";
import { HeaderShell } from "@/components/Header";
import { getPublic } from "@/lib/backend";
import type { TaxYears } from "@/lib/types";

// The page: a quick placeholder header, then the full app once loaded.
export default function Page() {
  return (
    <Suspense fallback={<HeaderShell />}>
      <App />
    </Suspense>
  );
}

// Loads who is signed in and the tax years, then shows the app.
async function App() {
  await connection();
  const [session, years] = await Promise.all([auth(), getPublic<TaxYears>("/tax-years")]);
  const user = session?.user ? { name: session.user.name ?? "", email: session.user.email ?? "" } : null;
  return <ChatApp user={user} years={years} />;
}
