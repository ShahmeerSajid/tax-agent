"use client";

/**
 * The question box with the green send button, used on the landing page
 * (large) and at the bottom of the conversation (normal size).
 *
 * Enter sends the question; Shift + Enter starts a new line. While an answer
 * is loading (busy), the send button is disabled so a question is not sent
 * twice. The green outline and soft glow when you click into it come from
 * the "composer" style in globals.css.
 */

import type { RefObject } from "react";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  placeholder: string;
  label: string;
  busy?: boolean;
  large?: boolean;
  inputRef?: RefObject<HTMLTextAreaElement | null>;
};

// The box and button. Sends only when there is text and nothing is loading.
export function Composer({ value, onChange, onSubmit, placeholder, label, busy = false, large = false, inputRef }: Props) {
  const canSend = value.trim().length > 0 && !busy;

  // Sends the question when Enter is pressed without Shift.
  const onKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (canSend) onSubmit();
    }
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (canSend) onSubmit();
      }}
      className={`composer flex items-end gap-3 bg-white ${
        large ? "rounded-2xl py-3.5 pl-5 pr-3.5" : "rounded-[14px] py-2.5 pl-4 pr-2.5"
      }`}
    >
      <label className="sr-only" htmlFor={large ? "question-large" : "question"}>
        {label}
      </label>
      <textarea
        id={large ? "question-large" : "question"}
        ref={inputRef}
        rows={large ? 2 : 1}
        value={value}
        maxLength={2000}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={onKeyDown}
        placeholder={placeholder}
        className={`min-w-0 flex-1 resize-none border-0 bg-transparent leading-normal text-ink outline-none placeholder:text-faint ${
          large ? "py-1.5 text-base" : "py-2.5 text-[15px]"
        }`}
      />
      <button
        type="submit"
        disabled={!canSend}
        aria-label={busy ? "Waiting for the answer" : "Send"}
        className="flex size-11 flex-none items-center justify-center rounded-[11px] bg-brand transition hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50"
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 19V5" />
          <path d="M5 12l7-7 7 7" />
        </svg>
      </button>
    </form>
  );
}
