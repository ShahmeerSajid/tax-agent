"use client";

/**
 * The whole Ratios screen: the header on top, and below it a sliding "track"
 * holding two panes side by side: the landing page on the left and the
 * conversation on the right. Only one shows at a time.
 *
 * Asking a question slides the track left, so the conversation comes in from
 * the right. "New chat" slides it back: the conversation moves out to the
 * right and the landing page comes in from the left, then its content fades
 * up. Both panes stay loaded, so there is never a blank frame. The hidden pane
 * is marked inert, so the keyboard and screen readers skip it. Each pane is
 * fixed at exactly half the track (the full screen width) and never shrinks,
 * and the box around the track clips instead of scrolling, so nothing can
 * push the track sideways except the slide itself.
 *
 * This file also keeps the conversation itself: the messages, the ids that
 * continue a chat (session_id for guests, conversation_id for signed-in
 * people), the chosen tax year, loading and error states, and the list of
 * saved chats. All numbers shown come from FastAPI's calculator results.
 *
 * Signed-in people can also open the conversation screen straight from the
 * landing page with "Chat history", to browse and search their saved chats
 * without asking anything first.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import {
  deleteChat,
  listChats,
  openChat,
  sendQuestion,
  type ChatMessage,
  type ChatSummary,
} from "@/lib/chat";
import type { SignedInUser, TaxYears } from "@/lib/types";
import { Conversation } from "./Conversation";
import { Header } from "./Header";
import { Landing } from "./Landing";

type Props = { user: SignedInUser; years: TaxYears | null };

// Holds the whole app's state and moves between the two screens.
export function ChatApp({ user, years }: Props) {
  const [screen, setScreen] = useState<"landing" | "chat">("landing");
  const [landingKey, setLandingKey] = useState(0);
  const [year, setYear] = useState<number | null>(years?.default_year ?? null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failedQuestion, setFailedQuestion] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const clearTimer = useRef<number | undefined>(undefined);
  const onLanding = screen === "landing";

  // Reloads the signed-in person's Recent chats (guests have none).
  const refreshChats = useCallback(async () => {
    if (!user) return;
    try {
      setChats(await listChats());
    } catch {
      // The list is a convenience: if it fails, the chat itself still works.
    }
  }, [user]);

  // Loads Recent chats once when the page opens.
  useEffect(() => {
    refreshChats();
  }, [refreshChats]);

  // Sends a question and adds the answer. With retry, the question bubble is
  // already on screen, so it is not added again. With fresh, it starts a new
  // chat (no ids from an earlier chat are sent).
  const send = async (text: string, options: { retry?: boolean; fresh?: boolean } = {}) => {
    if (!options.retry) setMessages((list) => [...list, { role: "user", content: text }]);
    setBusy(true);
    setError(null);
    setFailedQuestion(null);
    try {
      const reply = await sendQuestion({
        message: text,
        sessionId: options.fresh ? null : sessionId,
        conversationId: options.fresh ? null : conversationId,
        taxYear: year,
      });
      setMessages((list) => [
        ...list,
        { role: "assistant", content: reply.answer, tool_calls: reply.tool_calls, checks: reply.guardrail_notes },
      ]);
      setSessionId(reply.session_id);
      if (reply.conversation_id) setConversationId(reply.conversation_id);
      if (reply.saved) refreshChats();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong. Please try again.");
      setFailedQuestion(text);
    } finally {
      setBusy(false);
    }
  };

  // Clears the conversation so the next question starts a new chat.
  const resetConversation = () => {
    setMessages([]);
    setSessionId(null);
    setConversationId(null);
    setError(null);
    setFailedQuestion(null);
    setDraft("");
  };

  // From the landing page: start a new chat with this question.
  const askFromLanding = (text: string) => {
    window.clearTimeout(clearTimer.current);
    resetConversation();
    setScreen("chat");
    send(text, { fresh: true });
  };

  // From the question box at the bottom of the conversation.
  const sendDraft = () => {
    const text = draft.trim();
    if (!text || busy) return;
    setDraft("");
    send(text);
  };

  // "New chat": a fresh landing page (the new key replays its fade-in),
  // sliding in from the left. The old conversation is cleared once it has
  // slid out of view (the timer is cancelled if a new chat starts sooner).
  const newChat = () => {
    setLandingKey((key) => key + 1);
    setScreen("landing");
    window.clearTimeout(clearTimer.current);
    clearTimer.current = window.setTimeout(resetConversation, 1100);
  };

  // Opens a saved chat from the sidebar.
  const openSaved = async (id: string) => {
    if (busy) return;
    window.clearTimeout(clearTimer.current);
    try {
      const chat = await openChat(id);
      setMessages(chat.messages);
      setConversationId(chat.id);
      setSessionId(null);
      setError(null);
      setFailedQuestion(null);
      setScreen("chat");
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Could not open that chat.");
    }
  };

  // Deletes a saved chat. If it is the one on screen, the conversation area
  // is cleared (showing the empty state), but you stay on this screen.
  const removeSaved = async (id: string) => {
    try {
      await deleteChat(id);
      setChats((list) => list.filter((chat) => chat.id !== id));
      if (id === conversationId) resetConversation();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Could not delete that chat.");
    }
  };

  // "Chat history" on the landing page: slides to the conversation screen
  // with an empty conversation, so the saved chats on the left can be opened.
  const showHistory = () => {
    window.clearTimeout(clearTimer.current);
    resetConversation();
    setScreen("chat");
    refreshChats();
  };

  // A topic in the sidebar fills the question box with an example.
  const pickTopic = (question: string) => {
    setDraft(question);
    inputRef.current?.focus();
  };

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-white">
      <Header
        user={user}
        years={years}
        onYearChange={setYear}
        onNewChat={onLanding ? undefined : newChat}
        onHistory={onLanding && user ? showHistory : undefined}
      />

      <div className="relative min-h-0 flex-1 overflow-clip">
        <div className="track flex h-full w-[200%]" style={{ transform: onLanding ? "translateX(0%)" : "translateX(-50%)" }}>
          <section className="h-full w-1/2 min-w-0 flex-none overflow-y-auto" aria-hidden={!onLanding} inert={!onLanding}>
            <Landing key={landingKey} user={user} onAsk={askFromLanding} afterSlide={landingKey > 0} />
          </section>

          <section className="h-full w-1/2 min-w-0 flex-none overflow-hidden" aria-hidden={onLanding} inert={onLanding}>
            <Conversation
              messages={messages}
              busy={busy}
              error={error}
              onRetry={failedQuestion ? () => send(failedQuestion, { retry: true }) : undefined}
              draft={draft}
              onDraftChange={setDraft}
              onSend={sendDraft}
              inputRef={inputRef}
              signedIn={Boolean(user)}
              chats={chats}
              activeId={conversationId}
              onOpenChat={openSaved}
              onDeleteChat={removeSaved}
              onTopic={pickTopic}
            />
          </section>
        </div>
      </div>
    </div>
  );
}
