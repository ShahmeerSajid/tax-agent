"use client";

/**
 * The conversation screen: the sidebar on the left, and on the right the
 * messages (over a light Canada map) with the question box fixed at the
 * bottom, so it is always in reach. The view scrolls down by itself when a
 * new message or the "Calculating…" row appears. With no messages (opened
 * from "Chat history", or after deleting the open chat), it shows a short
 * note pointing to the saved chats and the question box.
 */

import { useEffect, useRef, type RefObject } from "react";
import type { ChatMessage, ChatSummary } from "@/lib/chat";
import { Composer } from "./Composer";
import { AssistantMessage, ErrorNote, Thinking, UserBubble } from "./Messages";
import { Sidebar } from "./Sidebar";

type Props = {
  messages: ChatMessage[];
  busy: boolean;
  error: string | null;
  onRetry?: () => void;
  draft: string;
  onDraftChange: (value: string) => void;
  onSend: () => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  signedIn: boolean;
  chats: ChatSummary[];
  activeId: string | null;
  onOpenChat: (id: string) => void;
  onDeleteChat: (id: string) => void;
  onTopic: (question: string) => void;
};

// The whole conversation screen.
export function Conversation(props: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);

  // Scrolls the message list (and only the message list) to the newest
  // message whenever the conversation changes. It scrolls this one box on
  // purpose: scrollIntoView would also scroll the sliding track sideways.
  useEffect(() => {
    const box = scrollRef.current;
    if (box) box.scrollTo({ top: box.scrollHeight, behavior: "smooth" });
  }, [props.messages.length, props.busy, props.error]);

  return (
    <div className="flex h-full">
      <Sidebar
        signedIn={props.signedIn}
        chats={props.chats}
        activeId={props.activeId}
        onOpen={props.onOpenChat}
        onDelete={props.onDeleteChat}
        onTopic={props.onTopic}
      />

      <main className="map-bg-chat flex min-w-0 flex-1 flex-col">
        <div ref={scrollRef} className="flex-1 overflow-y-auto">
          <div className="mx-auto flex w-full max-w-[760px] flex-col gap-8 px-5 pb-6 pt-10 sm:px-7">
            {props.messages.length === 0 && !props.busy && !props.error && (
              <div className="msg-in answer-veil mx-auto mt-16 flex max-w-md flex-col items-center gap-2 text-center">
                <p className="text-lg font-semibold text-ink">
                  {props.signedIn ? "Open a saved chat or ask a new question" : "Ask a new question"}
                </p>
                <p className="text-sm leading-relaxed text-muted">
                  {props.signedIn
                    ? "Your saved chats are on the left, and you can search them by title. Or type a question below."
                    : "Type a question below. Sign in with Google to save your chats."}
                </p>
              </div>
            )}
            {props.messages.map((message, index) =>
              message.role === "user" ? (
                <UserBubble key={index} text={message.content} />
              ) : (
                <AssistantMessage key={index} text={message.content} calls={message.tool_calls ?? []} checks={message.checks} />
              ),
            )}
            {props.busy && <Thinking />}
            {props.error && <ErrorNote message={props.error} onRetry={props.onRetry} />}
          </div>
        </div>

        <div className="composer-fade mx-auto w-full max-w-[760px] px-5 pb-5 pt-6 sm:px-7">
          <Composer
            value={props.draft}
            onChange={props.onDraftChange}
            onSubmit={props.onSend}
            busy={props.busy}
            inputRef={props.inputRef}
            label="Ask a follow-up question"
            placeholder="Ask a follow-up, e.g. what if I contribute $5,000 to my RRSP?"
          />
          <p className="mt-2.5 text-center text-xs leading-normal text-muted">
            Ratios provides general tax information and estimates for informational purposes only. It is not a
            substitute for professional tax advice.
          </p>
        </div>
      </main>
    </div>
  );
}
