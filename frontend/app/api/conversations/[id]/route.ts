/**
 * /api/conversations/<id>: open one saved chat (GET) or delete it (DELETE).
 * The folder name [id] means the chat id comes from the address. It is
 * checked to be a real chat id before it is put into the FastAPI address, and
 * FastAPI itself only lets people open or delete their own chats.
 */

import { connection } from "next/server";
import { forward, fromOtherSite, isChatId } from "@/lib/backend";

type Context = { params: Promise<{ id: string }> };

// Opens one saved chat with all its messages.
export async function GET(_request: Request, { params }: Context) {
  await connection();
  const { id } = await params;
  if (!isChatId(id)) {
    return Response.json({ detail: "Chat not found" }, { status: 404 });
  }
  return forward(`/conversations/${id}`, { method: "GET" }, { requireSignIn: true });
}

// Deletes one saved chat and all its messages. Refused when the request
// comes from another website.
export async function DELETE(request: Request, { params }: Context) {
  if (fromOtherSite(request)) {
    return Response.json({ detail: "Forbidden" }, { status: 403 });
  }
  const { id } = await params;
  if (!isChatId(id)) {
    return Response.json({ detail: "Chat not found" }, { status: 404 });
  }
  return forward(`/conversations/${id}`, { method: "DELETE" }, { requireSignIn: true });
}
