"use client";

import { useState } from "react";

/**
 * The off-white sidebar on the conversation screen:
 * - Recent chats (signed-in people): a search box that filters chats by
 *   title, then the chats grouped into Today, Previous 7 days and Older.
 *   Click one to open it; the bin button deletes it (after a confirmation).
 *   Guests see a short note about signing in instead.
 * - Explore tax topics: eight topics, each with a one-line description;
 *   clicking one puts an example question into the question box.
 * - Built for accuracy: how the numbers are made.
 *
 * It is hidden on small screens, where the conversation needs the room.
 */

import type { ChatSummary } from "@/lib/chat";

type Props = {
  signedIn: boolean;
  chats: ChatSummary[];
  activeId: string | null;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
  onTopic: (question: string) => void;
};

const TOPICS = [
  { label: "Income & take-home pay", description: "Tax, CPP and EI on a salary, and what you keep.", question: "What will I take home on a $75,000 salary in British Columbia?", icon: <><rect x="3" y="6" width="18" height="13" rx="2" /><path d="M3 10h18" /><path d="M16 14.5h2" /></> },
  { label: "Tax rates & brackets", description: "Your marginal and average rates, and the next bracket.", question: "What are my marginal and average tax rates on $85,000 in Ontario?", icon: <><path d="M19 5 5 19" /><circle cx="6.5" cy="6.5" r="2.5" /><circle cx="17.5" cy="17.5" r="2.5" /></> },
  { label: "RRSP & TFSA", description: "Contribution room, and how much an RRSP saves you.", question: "How much TFSA contribution room am I eligible for?", icon: <><path d="M12 2 2 7l10 5 10-5-10-5z" /><path d="m2 17 10 5 10-5" /><path d="m2 12 10 5 10-5" /></> },
  { label: "CPP & EI contributions", description: "What you and your employer pay each year.", question: "How much CPP and EI will I pay on a $70,000 salary?", icon: <><path d="M3 21h18" /><path d="M6 17v-6" /><path d="M10 17v-6" /><path d="M14 17v-6" /><path d="M18 17v-6" /><path d="M12 3 20 8H4z" /></> },
  { label: "Capital gains", description: "Tax on investment gains, after any losses.", question: "How much tax will I pay on a $10,000 capital gain if I earn $80,000 in Alberta?", icon: <><path d="M22 7 13.5 15.5 8.5 10.5 2 17" /><path d="M16 7h6v6" /></> },
  { label: "Provincial & annual comparisons", description: "Compare provinces or tax years side by side.", question: "Which province has the lowest income tax on a $120,000 salary?", icon: <><path d="M8 3 4 7l4 4" /><path d="M4 7h16" /><path d="m16 21 4-4-4-4" /><path d="M20 17H4" /></> },
  { label: "Self-employment", description: "Tax and CPP on business or freelance income.", question: "I earn $60,000 from self-employment in Alberta. How much tax and CPP will I pay?", icon: <><rect x="3" y="7" width="18" height="13" rx="2" /><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" /><path d="M3 13h18" /></> },
  { label: "Hourly & pay-period income", description: "Turn hourly or monthly pay into a yearly figure.", question: "I earn $28 an hour, 37.5 hours a week in Ontario. What do I take home in a year?", icon: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></> },
];

// Puts saved chats into Today, Previous 7 days and Older, by when each was
// last used.
function groupChats(chats: ChatSummary[]) {
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const weekAgo = startOfToday - 6 * 24 * 60 * 60 * 1000;
  const groups: { label: string; items: ChatSummary[] }[] = [
    { label: "Today", items: [] },
    { label: "Previous 7 days", items: [] },
    { label: "Older", items: [] },
  ];
  for (const chat of chats) {
    const time = new Date(chat.updated_at).getTime();
    groups[time >= startOfToday ? 0 : time >= weekAgo ? 1 : 2].items.push(chat);
  }
  return groups.filter((group) => group.items.length > 0);
}

// The whole sidebar.
export function Sidebar({ signedIn, chats, activeId, onOpen, onDelete, onTopic }: Props) {
  const [search, setSearch] = useState("");
  const words = search.trim().toLowerCase();
  const shown = words ? chats.filter((chat) => chat.title.toLowerCase().includes(words)) : chats;

  // Asks before deleting, because a deleted chat cannot be brought back.
  const confirmDelete = (chat: ChatSummary) => {
    if (window.confirm(`Delete "${chat.title}"? This cannot be undone.`)) onDelete(chat.id);
  };

  return (
    <aside className="hidden w-[300px] flex-none flex-col gap-7 overflow-y-auto border-r border-line-soft bg-canvas px-4 pb-6 pt-7 md:flex">
      <nav aria-label="Recent chats" className="flex flex-col gap-1">
        <h2 className="mx-2.5 mb-1.5 text-[13px] font-semibold text-ink">Recent chats</h2>
        {!signedIn && <p className="mx-2.5 text-[13px] leading-relaxed text-muted">Sign in with Google to save your chats here.</p>}
        {signedIn && chats.length > 0 && (
          <div className="mb-1.5 px-1">
            <label htmlFor="chat-search" className="sr-only">Search chats</label>
            <div className="flex min-h-10 items-center gap-2 rounded-lg border border-line bg-white px-2.5 focus-within:border-brand">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#697386" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
                <circle cx="11" cy="11" r="7" />
                <path d="m20 20-3.5-3.5" />
              </svg>
              <input
                id="chat-search"
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search chats"
                className="min-w-0 flex-1 bg-transparent py-2 text-sm text-ink outline-none placeholder:text-faint"
              />
            </div>
          </div>
        )}
        {signedIn && chats.length === 0 && <p className="mx-2.5 text-[13px] text-muted">Your saved chats will appear here.</p>}
        {signedIn && chats.length > 0 && shown.length === 0 && (
          <p className="mx-2.5 text-[13px] text-muted">No chats match “{search.trim()}”.</p>
        )}
        {groupChats(shown).map((group) => (
          <div key={group.label} className="flex flex-col gap-1">
            <div className="mx-2.5 mt-1.5 text-xs text-faint">{group.label}</div>
            {group.items.map((chat) => {
              const active = chat.id === activeId;
              return (
                <div
                  key={chat.id}
                  className={`group flex min-h-10 items-center gap-1 rounded-lg pl-2.5 pr-1 transition ${active ? "bg-white shadow-[0_1px_2px_rgba(10,37,64,0.06)]" : "hover:bg-[#EDF1F5]"}`}
                >
                  <button
                    type="button"
                    onClick={() => onOpen(chat.id)}
                    aria-current={active ? "page" : undefined}
                    className={`min-w-0 flex-1 truncate py-2 text-left text-sm ${active ? "font-medium text-ink" : "text-body"}`}
                  >
                    {chat.title}
                  </button>
                  <button
                    type="button"
                    onClick={() => confirmDelete(chat)}
                    aria-label={`Delete chat: ${chat.title}`}
                    className={`flex size-8 flex-none items-center justify-center rounded-md hover:bg-white focus:opacity-100 ${active ? "opacity-100" : "opacity-0 group-hover:opacity-100"}`}
                  >
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#697386" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M3 6h18" />
                      <path d="M8 6V4h8v2" />
                      <path d="M6 6l1 14h10l1-14" />
                    </svg>
                  </button>
                </div>
              );
            })}
          </div>
        ))}
      </nav>

      <nav aria-label="Explore tax topics" className="flex flex-col gap-1">
        <h2 className="mx-2.5 mb-1.5 text-[13px] font-semibold text-ink">Explore tax topics</h2>
        {TOPICS.map((topic) => (
          <button
            key={topic.label}
            type="button"
            onClick={() => onTopic(topic.question)}
            className="group flex min-h-11 items-start gap-2.5 rounded-lg px-2.5 py-2 text-left transition hover:bg-[#EDF1F5]"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="mt-0.5 flex-none text-faint transition group-hover:text-brand">
              {topic.icon}
            </svg>
            <span className="flex flex-col gap-0.5">
              <span className="text-sm font-medium text-ink">{topic.label}</span>
              <span className="text-[12.5px] leading-snug text-muted">{topic.description}</span>
            </span>
          </button>
        ))}
      </nav>

      <section className="mt-auto flex flex-col gap-2.5 rounded-xl border border-line bg-white p-4">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-ink">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#047857" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z" />
            <path d="M8.5 12l2.5 2.5 4.5-5" />
          </svg>
          Built for accuracy
        </h2>
        <p className="text-[13px] leading-relaxed text-body">
          Tax data sourced from official Canadian government publications, independently cross-checked, and processed
          using deterministic calculation engines.
        </p>
        <p className="text-[13px] leading-relaxed text-body">
          AI interprets your questions. Dedicated calculation tools determine the numbers.
        </p>
      </section>
    </aside>
  );
}
