/**
 * POST /api/chat: the page sends a question here, and this route passes it to
 * FastAPI's /chat through forward() (lib/backend.ts), which adds the secret key
 * and who is signed in. The answer comes back unchanged.
 *
 * Only the expected fields are passed on (message; session_id or
 * conversation_id to continue a chat; tax_year from the year picker), the
 * question is checked for length, and requests from other websites are refused.
 */

import { forward, fromOtherSite } from "@/lib/backend";

const MAX_QUESTION_LENGTH = 2000;

// Reads the question from the page, checks it, and forwards it to FastAPI.
export async function POST(request: Request) {
  if (fromOtherSite(request)) {
    return Response.json({ detail: "Forbidden" }, { status: 403 });
  }

  let body: Record<string, unknown>;
  try {
    body = (await request.json()) ?? {};
  } catch {
    return Response.json({ detail: "Invalid request" }, { status: 400 });
  }

  const message = typeof body.message === "string" ? body.message.trim() : "";
  if (!message || message.length > MAX_QUESTION_LENGTH) {
    return Response.json(
      { detail: `Please ask a question of 1 to ${MAX_QUESTION_LENGTH} characters.` },
      { status: 400 },
    );
  }

  return forward("/chat", {
    method: "POST",
    body: JSON.stringify({
      message,
      session_id: typeof body.session_id === "string" ? body.session_id : null,
      conversation_id: typeof body.conversation_id === "string" ? body.conversation_id : null,
      tax_year: Number.isInteger(body.tax_year) ? body.tax_year : null,
    }),
  });
}
