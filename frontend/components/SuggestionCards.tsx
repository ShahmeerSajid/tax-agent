"use client";

/**
 * The four example question cards on the landing page. Clicking a card puts
 * its question into the question box (it is not sent straight away), so
 * people can change the numbers before asking.
 *
 * On hover (or keyboard focus) a card lifts slightly, its icon fills green
 * and a small arrow slides in; those effects are the "qcard" styles in
 * globals.css.
 */

type Props = { onPick: (question: string) => void };

const CARDS = [
  {
    title: "Take-home pay",
    question: "What will I take home on a $75,000 salary in British Columbia?",
    icon: (
      <>
        <rect x="3" y="6" width="18" height="13" rx="2" />
        <path d="M3 10h18" />
        <path d="M16 14.5h2" />
      </>
    ),
  },
  {
    title: "RRSP tax savings",
    question: "How much could I save in taxes with a $5,000 RRSP contribution?",
    icon: (
      <>
        <path d="M22 7 13.5 15.5 8.5 10.5 2 17" />
        <path d="M16 7h6v6" />
      </>
    ),
  },
  {
    title: "TFSA contribution room",
    question: "How much TFSA contribution room am I eligible for?",
    icon: (
      <>
        <path d="M12 2 2 7l10 5 10-5-10-5z" />
        <path d="m2 17 10 5 10-5" />
        <path d="m2 12 10 5 10-5" />
      </>
    ),
  },
  {
    title: "Compare provinces",
    question: "Which province has the lowest income tax on a $120,000 salary?",
    icon: (
      <>
        <path d="M8 3 4 7l4 4" />
        <path d="M4 7h16" />
        <path d="m16 21 4-4-4-4" />
        <path d="M20 17H4" />
      </>
    ),
  },
];

// The cards: one column on phones, two on tablets, four side by side on
// wide screens.
export function SuggestionCards({ onPick }: Props) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {CARDS.map((card) => (
        <button
          key={card.title}
          type="button"
          onClick={() => onPick(card.question)}
          className="qcard group flex min-h-11 flex-col gap-4 rounded-2xl bg-white p-5 text-left"
        >
          <span className="flex items-center justify-between">
            <span className="qicon flex size-10 items-center justify-center rounded-xl bg-brand-soft text-brand">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                {card.icon}
              </svg>
            </span>
            <svg className="qarrow" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#047857" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M5 12h14" />
              <path d="m13 6 6 6-6 6" />
            </svg>
          </span>
          <span className="flex flex-col gap-1.5">
            <span className="text-[15px] font-semibold text-ink">{card.title}</span>
            <span className="text-sm leading-relaxed text-muted">{card.question}</span>
          </span>
        </button>
      ))}
    </div>
  );
}
