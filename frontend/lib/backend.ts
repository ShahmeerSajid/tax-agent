/**
 * The one place where the Next.js server talks to our FastAPI backend.
 *
 * The browser never calls FastAPI directly. It calls our own /api/... routes,
 * and those use forward() below. When someone is signed in, forward() adds the
 * secret INTERNAL_API_KEY and who they are (Google id, email, name) as
 * headers, so FastAPI knows whose chat to save. These headers are added here,
 * on the server, so the key and the headers can never be faked from a
 * browser. For guests, no user headers are sent and nothing is saved.
 *
 * Settings come from .env.local: API_URL (where FastAPI runs) and
 * INTERNAL_API_KEY (the same value as in the backend's .env).
 */

import { auth } from "@/auth";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";
const TIMEOUT_MS = 120_000;
const UNAVAILABLE = "The assistant is not available right now. Please try again.";
const CHAT_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// Returns true when a text looks like a real chat id (a UUID). We check this
// before putting an id into a FastAPI address, so nothing else can sneak in.
export function isChatId(id: string): boolean {
  return CHAT_ID.test(id);
}

// Returns true when a request was sent from another website. The browser
// names the site a request came from in the Origin header; if it is not our
// own site, we refuse it, so other sites cannot send questions or delete chats
// using a visitor's sign-in.
export function fromOtherSite(request: Request): boolean {
  const origin = request.headers.get("origin");
  return origin !== null && origin !== new URL(request.url).origin;
}

// Builds the headers for FastAPI: always JSON, and, when someone is signed
// in, the secret key plus their Google id, email and name. The name is
// URL-encoded because headers cannot hold letters like "é"; FastAPI decodes it.
async function backendHeaders(): Promise<{ headers: Record<string, string>; signedIn: boolean }> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const session = await auth();
  const key = process.env.INTERNAL_API_KEY;
  if (session?.googleSub && session.user?.email) {
    if (!key) {
      console.warn("INTERNAL_API_KEY is missing in .env.local: chats will not be saved.");
      return { headers, signedIn: false };
    }
    headers["X-Internal-Key"] = key;
    headers["X-User-Sub"] = session.googleSub;
    headers["X-User-Email"] = session.user.email;
    headers["X-User-Name"] = encodeURIComponent(session.user.name ?? "");
    return { headers, signedIn: true };
  }
  return { headers, signedIn: false };
}

// Reads public information from FastAPI for a page built on the server, such
// as the list of tax years. No user details are sent. Returns null when
// FastAPI cannot be reached, so the page can still show without it.
export async function getPublic<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${API_URL}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    return response.ok ? ((await response.json()) as T) : null;
  } catch {
    return null;
  }
}

// Sends one request to FastAPI and passes its answer (status code and JSON)
// back to the page unchanged. With requireSignIn, guests get 401 without
// FastAPI being called. If FastAPI cannot be reached or takes longer than two
// minutes, the page gets a short 503 message instead of an error dump.
export async function forward(
  path: string,
  init: { method: "GET" | "POST" | "DELETE"; body?: string },
  options: { requireSignIn?: boolean } = {},
): Promise<Response> {
  const { headers, signedIn } = await backendHeaders();
  if (options.requireSignIn && !signedIn) {
    return Response.json({ detail: "Sign in to see saved chats" }, { status: 401 });
  }
  try {
    const response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    const data = await response.json().catch(() => ({ detail: UNAVAILABLE }));
    return Response.json(data, { status: response.status });
  } catch {
    return Response.json({ detail: UNAVAILABLE }, { status: 503 });
  }
}
