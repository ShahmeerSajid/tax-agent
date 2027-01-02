/**
 * Shows the assistant's answer text with simple formatting: paragraphs,
 * bullet and numbered lists, **bold**, *italic*, `code`, headings (# or ##),
 * [named links](https://...) and plain web links. It builds normal React
 * elements from the text (it never inserts raw HTML), and only http and https
 * links are made clickable, so nothing in an answer can run code on the page.
 */

import type { ReactNode } from "react";

// The pieces we format inside a line, tried in this order: a named link,
// bold, code, italic, then a plain web address. Bold may hold italic inside
// it ("**What is *not* included:**"), and italic may hold bold ("*Note: the
// minimum age is **18**.*"). An italic part only ends at a single star, never
// at the first star of a bold "**", so bold inside italic stays whole.
// Italic must not start or end with a space, so "2 * 3 * 4" stays plain text.
const INLINE =
  /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|\*\*(?:[^*]|\*(?!\*))+?\*\*|`[^`]+`|\*[^*\s](?:[^*]|\*\*[^*]+\*\*)*?[^*\s]\*(?!\*)|\*[^*\s]\*(?!\*)|https?:\/\/[^\s)]+)/g;

const LINK_STYLE = "break-words font-medium text-brand underline-offset-2 hover:text-brand-dark hover:underline";

// Makes one safe link that opens in a new tab.
function link(href: string, label: string, key: number) {
  return (
    <a key={key} href={href} target="_blank" rel="noopener noreferrer" className={LINK_STYLE}>
      {label}
    </a>
  );
}

// Formats one line: named links, bold, code, italic and plain links;
// everything else stays plain text. The text inside bold and italic is
// formatted again, so one can sit inside the other.
function inline(text: string): ReactNode[] {
  return text.split(INLINE).map((part, index) => {
    const named = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (named) {
      return link(named[2], named[1], index);
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={index} className="font-semibold text-ink">{inline(part.slice(2, -2))}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return <code key={index} className="rounded-md bg-[#F3F5F8] px-1.5 py-0.5 font-mono text-[13px]">{part.slice(1, -1)}</code>;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={index} className="italic">{inline(part.slice(1, -1))}</em>;
    }
    if (/^https?:\/\//.test(part)) {
      return link(part, part, index);
    }
    return part;
  });
}

// Splits the text into blocks (paragraphs, lists, headings) and shows each one.
export function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trim();
    if (!line) {
      i++;
      continue;
    }

    if (/^[-*•]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*•]\s+/, ""));
        i++;
      }
      blocks.push(
        <ul key={blocks.length} className="list-disc space-y-1 pl-5">
          {items.map((item, n) => <li key={n}>{inline(item)}</li>)}
        </ul>,
      );
      continue;
    }

    if (/^\d+[.)]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+[.)]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+[.)]\s+/, ""));
        i++;
      }
      blocks.push(
        <ol key={blocks.length} className="list-decimal space-y-1 pl-5">
          {items.map((item, n) => <li key={n}>{inline(item)}</li>)}
        </ol>,
      );
      continue;
    }

    if (/^#{1,3}\s+/.test(line)) {
      blocks.push(
        <p key={blocks.length} className="font-semibold text-ink">
          {inline(line.replace(/^#{1,3}\s+/, ""))}
        </p>,
      );
      i++;
      continue;
    }

    const paragraph: string[] = [];
    while (i < lines.length && lines[i].trim() && !/^([-*•]|\d+[.)]|#{1,3})\s+/.test(lines[i].trim())) {
      paragraph.push(lines[i].trim());
      i++;
    }
    blocks.push(<p key={blocks.length}>{inline(paragraph.join(" "))}</p>);
  }

  return <div className="space-y-3 text-[15px] leading-relaxed text-body">{blocks}</div>;
}
