/**
 * How the browser talks to our own /api routes (which then talk to FastAPI).
 * Each function sends one request and returns the data, or throws an Error
 * with a short message a person can read, such as "The assistant is not
 * available right now."
 *
 * Also holds the shapes of the data, so TypeScript can check them.
 */

// One tool the assistant used: its name, its inputs, and its result (the
// calculator's own output, with the exact numbers).
export type ToolCall = { name: string; args: Record<string, unknown>; result: unknown };

// One message in a conversation. For a fresh answer, checks holds the
// guardrail notes (empty means every number passed the check on the first try).
export type ChatMessage = { role: "user" | "assistant"; content: string; tool_calls?: ToolCall[]; checks?: string[] };

// What /api/chat returns.
export type ChatReply = {
  answer: string;
  session_id: string | null;
  conversation_id: string | null;
  tool_calls: ToolCall[];
  guardrail_notes: string[];
  saved: boolean;
};

// One saved chat in the Recent chats list.
export type ChatSummary = { id: string; title: string; tax_year: number | null; updated_at: string };

// One saved chat with all its messages.
export type SavedChat = { id: string; title: string; tax_year: number | null; messages: ChatMessage[] };

const FALLBACK = "Something went wrong. Please try again.";

// Sends a request to one of our /api routes and returns its JSON. If the
// answer is an error, throws an Error with the server's short message.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { ...init, headers: { "Content-Type": "application/json" } });
  } catch {
    throw new Error("Could not reach Ratios. Check your connection and try again.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : FALLBACK;
    throw new Error(detail);
  }
  return data as T;
}

// Asks one question. Send the session_id (guests) or conversation_id
// (signed-in) from the previous answer to continue the same chat.
export function sendQuestion(input: {
  message: string;
  sessionId: string | null;
  conversationId: string | null;
  taxYear: number | null;
}): Promise<ChatReply> {
  return request<ChatReply>("/api/chat", {
    method: "POST",
    body: JSON.stringify({
      message: input.message,
      session_id: input.sessionId,
      conversation_id: input.conversationId,
      tax_year: input.taxYear,
    }),
  });
}

// Lists the signed-in person's saved chats, newest first.
export async function listChats(): Promise<ChatSummary[]> {
  const data = await request<{ conversations: ChatSummary[] }>("/api/conversations");
  return data.conversations;
}

// Opens one saved chat with all its messages.
export function openChat(id: string): Promise<SavedChat> {
  return request<SavedChat>(`/api/conversations/${id}`);
}

// Deletes one saved chat.
export async function deleteChat(id: string): Promise<void> {
  await request(`/api/conversations/${id}`, { method: "DELETE" });
}
