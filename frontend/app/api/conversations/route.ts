/**
 * GET /api/conversations: the signed-in user's saved chats, newest first, for
 * the "Recent chats" sidebar. Guests get 401. The list comes from FastAPI's
 * /conversations, which only ever returns the caller's own chats.
 */

import { connection } from "next/server";
import { forward } from "@/lib/backend";

// Waits for a real request (never built ahead of time), then asks FastAPI
// for this user's chats.
export async function GET() {
  await connection();
  return forward("/conversations", { method: "GET" }, { requireSignIn: true });
}
