/**
 * How each message looks in the conversation:
 * - UserBubble: your question, in a quiet grey bubble on the right.
 * - AssistantMessage: the answer text, then the green result card for every
 *   salary calculation in it, then the calculation method and details.
 * - Thinking: the "Calculating…" row shown while an answer is on its way.
 * - ErrorNote: a short error message with a "Try again" button.
 */

import type { ToolCall } from "@/lib/chat";
import { AnswerDetails } from "./AnswerDetails";
import { FinancialSummary, employeeResult } from "./FinancialSummary";
import { LogoMark } from "./Logo";
import { Markdown } from "./Markdown";

// Your question.
export function UserBubble({ text }: { text: string }) {
  return (
    <div className="msg-in max-w-[80%] self-end whitespace-pre-wrap rounded-[14px_14px_4px_14px] border border-line-soft bg-canvas px-4 py-3 text-[15px] leading-normal text-ink">
      {text}
    </div>
  );
}

// The assistant's answer with any result cards and the details underneath.
export function AssistantMessage({ text, calls, checks }: { text: string; calls: ToolCall[]; checks?: string[] }) {
  const cards = calls.map((call) => employeeResult(call.result)).filter((r) => r !== null);
  const year = cards[0]?.tax_year;

  return (
    <article aria-label="Ratios answer" className="msg-in flex flex-col gap-5">
      <div className="answer-veil flex flex-col gap-3">
        <div className="flex items-center gap-2 text-[13px] text-muted">
          <LogoMark size={20} />
          Ratios{year ? ` · ${year} tax year` : ""}
        </div>
        <Markdown text={text} />
      </div>
      {cards.map((result, index) => <FinancialSummary key={index} result={result} />)}
      <AnswerDetails calls={calls} checks={checks} />
    </article>
  );
}

// Shown while the assistant is working on an answer.
export function Thinking() {
  return (
    <div role="status" aria-live="polite" className="msg-in flex items-center gap-3 text-sm text-muted">
      <LogoMark size={20} />
      <span className="flex items-center gap-1" aria-hidden="true">
        <span className="dot" />
        <span className="dot [animation-delay:0.15s]" />
        <span className="dot [animation-delay:0.3s]" />
      </span>
      Calculating with official tax data…
    </div>
  );
}

// A short error message, with a button to send the same question again.
export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="msg-in flex flex-wrap items-center gap-3 rounded-xl border border-[#F3D3D3] bg-[#FDF6F6] px-4 py-3 text-sm text-[#8A2C2C]">
      <span className="flex-1">{message}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className="min-h-9 rounded-lg border border-[#E8BDBD] bg-white px-3 font-medium hover:border-[#D99A9A]">
          Try again
        </button>
      )}
    </div>
  );
}
