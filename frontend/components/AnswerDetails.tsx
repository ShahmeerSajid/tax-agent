/**
 * The transparency section under an answer, as sections you can open and
 * close: Calculation assumptions, Official sources, Calculation methodology (for
 * salary calculations) and Technical details: the automatic number check,
 * then each calculation step in order, with its friendly name, what kind of
 * result it gave, its tax year and sources, what went in ("Employment
 * income: $52,000.00") and the main figures that came out. Internal code
 * names are not shown.
 *
 * The assumptions and sources come from the calculators' own results, so
 * they always match the numbers shown.
 */

import type { ToolCall } from "@/lib/chat";
import { argLabel, argValue, isLink, money, orderFields, resultTypeLabel, toolLabel } from "@/lib/format";

const EMPLOYEE_METHOD =
  "Federal and provincial bracket rates are applied to taxable income (salary minus the enhanced CPP deduction). Non-refundable credits are then subtracted at the lowest bracket rate, and Ontario's surtax, tax reduction and Health Premium are applied where they apply. CPP, CPP2 and EI use the published rates and annual maximums for the tax year.";

// Reads a list of texts from a result field (notes, caveats, sources…).
function texts(result: unknown, key: string): string[] {
  const value = (result as Record<string, unknown> | null)?.[key];
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

// Makes a readable label for a source link, e.g. ".../current-year.html" →
// "canada.ca · current year".
function sourceLabel(url: string): string {
  try {
    const { hostname, pathname } = new URL(url);
    const last = pathname.split("/").filter(Boolean).pop() ?? "";
    const words = decodeURIComponent(last).replace(/\.html?$/, "").replace(/[-_]+/g, " ");
    return `${hostname.replace(/^www\./, "")}${words ? ` · ${words}` : ""}`;
  } catch {
    return url;
  }
}

// One section that opens and closes, with an arrow that turns when open.
function Section({ title, children, open = false, quiet = false }: { title: string; children: React.ReactNode; open?: boolean; quiet?: boolean }) {
  return (
    <details open={open} className="group border-b border-line-soft last:border-b-0">
      <summary className={`flex min-h-12 cursor-pointer list-none items-center gap-2.5 px-4 text-sm font-medium [&::-webkit-details-marker]:hidden ${quiet ? "text-muted" : "text-ink"}`}>
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#596779" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="transition-transform group-open:rotate-90">
          <path d="m9 6 6 6-6 6" />
        </svg>
        {title}
      </summary>
      <div className="pb-4 pl-10 pr-4 text-sm leading-relaxed text-body">{children}</div>
    </details>
  );
}

// The result of the automatic number check for a fresh answer: every figure
// in the answer must match a calculator result. Notes marked "(fixed on
// retry)" mean a first draft failed and was corrected; any other note means
// some figures could not be matched, so the answer was held back.
function NumberCheck({ checks }: { checks: string[] }) {
  const failed = checks.filter((note) => !note.startsWith("(fixed on retry)"));
  const text =
    failed.length > 0
      ? "Some figures could not be matched to a calculator result, so they were held back."
      : checks.length > 0
        ? "Passed after one automatic correction: every figure now matches a calculator result."
        : "Passed: every figure in the answer matches a calculator result.";
  return (
    <p className={`mb-3 flex items-start gap-2 rounded-lg px-3 py-2 text-[13px] ${failed.length ? "bg-[#FDF6F6] text-[#8A2C2C]" : "bg-brand-soft text-brand-dark"}`}>
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="mt-0.5 flex-none">
        {failed.length ? <path d="M12 8v5M12 17h.01" /> : <path d="M20 6 9 17l-5-5" />}
      </svg>
      <span><span className="font-semibold">Number check:</span> {text}</span>
    </p>
  );
}

// Labelled rows (a name on the left, a value on the right), used for a
// step's inputs and its results. A web address is shown as a link.
function Rows({ entries }: { entries: [string, unknown][] }) {
  return (
    <dl className="grid grid-cols-[minmax(0,auto)_minmax(0,1fr)] gap-x-6 gap-y-1 text-[13px]">
      {entries.map(([key, value]) => (
        <div key={key} className="contents">
          <dt className="text-muted">{argLabel(key)}</dt>
          <dd className="break-words font-medium text-ink tabular-nums">
            {isLink(value) ? (
              <a href={value} target="_blank" rel="noopener noreferrer" className="break-all font-normal text-brand hover:underline">
                {value}
              </a>
            ) : (
              argValue(key, value)
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

// Fields of a result that are not shown as results: they are described in
// the step's summary line or elsewhere on the page.
const HIDDEN_RESULT_FIELDS = new Set(["result_type", "tax_year", "incomplete", "error", "name"]);

// The verified-figures step returns its numbers grouped by topic inside
// "parameters" ({ cpp: { ympe: 74600, ... } }), sometimes one level deeper
// ({ ontario: { surtax: { first_threshold: 5818 } } }) or as a list of bands
// (the Ontario Health Premium). This lists each number as its own row, named
// like "cpp.ympe" or "ontario.surtax.first_threshold", and each band as one
// readable line, so the figures show under Results. The employer's maximums
// ("employer_maximums") are listed the same way.
function parameterFields(result: Record<string, unknown>): [string, unknown][] {
  const groups = { ...(result.parameters as object), employer: result.employer_maximums };
  const rows: [string, unknown][] = [];
  const walk = (path: string, value: unknown, depth: number) => {
    if (typeof value === "number") {
      rows.push([path, value]);
    } else if (Array.isArray(value)) {
      value.forEach((item, index) => {
        if (item && typeof item === "object") rows.push([`${path} ${index + 1}`, describeBand(item as Record<string, unknown>)]);
      });
    } else if (value && typeof value === "object" && depth < 2) {
      for (const [key, inner] of Object.entries(value as Record<string, unknown>)) walk(`${path}.${key}`, inner, depth + 1);
    }
  };
  for (const [topic, values] of Object.entries(groups)) walk(topic, values, 0);
  return rows;
}

// One band of a banded rule as a short line, for example
// "Over $20,000 up to $36,000 · base $0 · rate 6% · cap $300".
function describeBand(band: Record<string, unknown>): string {
  const dollars = (value: unknown) => `$${Number(value).toLocaleString("en-CA")}`;
  const parts: string[] = [];
  if (typeof band.over === "number") {
    parts.push(band.up_to == null ? `Over ${dollars(band.over)}` : `Over ${dollars(band.over)} up to ${dollars(band.up_to)}`);
  }
  if (typeof band.base === "number") parts.push(`base ${dollars(band.base)}`);
  if (typeof band.rate === "number") parts.push(`rate ${Number((band.rate * 100).toFixed(2))}%`);
  if (typeof band.cap === "number") parts.push(`cap ${dollars(band.cap)}`);
  return parts.join(" · ");
}

// Tax brackets come back as a list ({ from, to, rate, tax? }), at the top of
// the result or inside "federal" and "provincial". This turns each bracket
// into one row, for example "Federal bracket 2 ($58,523 to $117,045)" →
// "20.5%, tax $6,452.78". The label is built here, already readable.
function bracketFields(result: Record<string, unknown>): [string, unknown][] {
  const dollars = (value: unknown) => `$${Number(value).toLocaleString("en-CA")}`;
  const groups: [string, unknown][] = [
    ["", result.brackets],
    ["Federal ", (result.federal as Record<string, unknown> | undefined)?.brackets],
    ["Provincial ", (result.provincial as Record<string, unknown> | undefined)?.brackets],
  ];
  return groups.flatMap(([prefix, list]) =>
    Array.isArray(list)
      ? list.map((row: Record<string, unknown>, index): [string, unknown] => {
          const range = row.to == null ? `over ${dollars(row.from)}` : `${dollars(row.from)} to ${dollars(row.to)}`;
          const rate = `${Number((Number(row.rate) * 100).toFixed(2))}%`;
          const tax = typeof row.tax === "number" ? `, tax ${money(row.tax)}` : "";
          const label = `${prefix}bracket ${index + 1} (${range})`;
          return [label.charAt(0).toUpperCase() + label.slice(1), rate + tax];
        })
      : [],
  );
}

// One calculation step: its friendly name, a summary line (kind of result,
// tax year, number of official sources, complete or not), what went in, and
// the main figures that came out. A step that stopped shows why.
function Step({ call, number }: { call: ToolCall; number: number }) {
  const result = (call.result ?? {}) as Record<string, unknown>;
  const error = typeof result.error === "string" ? result.error : null;
  const inputs = orderFields(Object.entries(call.args ?? {}));
  const outputs = [
    ...orderFields(
      Object.entries(result).filter(
        ([key, value]) =>
          !HIDDEN_RESULT_FIELDS.has(key) &&
          (typeof value === "number" || (typeof value === "string" && value.length <= 80)),
      ),
    ),
    ...parameterFields(result),
    ...bracketFields(result),
  ];
  const sources = texts(result, "sources").length;
  const summary = [
    resultTypeLabel(result.result_type),
    typeof result.tax_year === "number" ? `Tax year ${result.tax_year}` : null,
    sources ? `${sources} official ${sources === 1 ? "source" : "sources"}` : null,
    error ? null : result.incomplete === true ? "Incomplete: some parts are missing" : "Complete",
  ].filter(Boolean);

  return (
    <li className="rounded-xl border border-line-soft bg-canvas/70 px-4 py-3">
      <div className="flex items-center gap-2.5">
        <span className="flex size-6 flex-none items-center justify-center rounded-full bg-white text-xs font-semibold text-brand-dark ring-1 ring-brand-line">
          {number}
        </span>
        <span className="text-sm font-medium text-ink">{toolLabel(call.name)}</span>
      </div>
      {summary.length > 0 && <p className="mt-1 pl-[34px] text-xs text-faint">{summary.join(" · ")}</p>}

      <div className="mt-3 flex flex-col gap-3 pl-[34px]">
        <div>
          <p className="mb-1 text-xs font-semibold text-muted">Inputs</p>
          {inputs.length > 0 ? <Rows entries={inputs} /> : <p className="text-[13px] text-muted">None</p>}
        </div>
        {error ? (
          <p className="rounded-lg bg-[#FDF6F6] px-3 py-2 text-[13px] text-[#8A2C2C]">
            <span className="font-semibold">Stopped:</span> {error}
          </p>
        ) : (
          outputs.length > 0 && (
            <div>
              <p className="mb-1 text-xs font-semibold text-muted">Results</p>
              <Rows entries={outputs} />
            </div>
          )
        )}
      </div>
    </li>
  );
}

// The whole transparency section. Shows nothing when no calculator was used.
export function AnswerDetails({ calls, checks }: { calls: ToolCall[]; checks?: string[] }) {
  if (calls.length === 0) return null;

  const assumptions = [...new Set(calls.flatMap((c) => [...texts(c.result, "notes"), ...texts(c.result, "caveats"), ...texts(c.result, "missing")]))];
  const sources = [...new Set(calls.flatMap((c) => texts(c.result, "sources")))];
  const salaryCalculation = calls.some((call) => call.name === "calculate_employee_income_tax");

  return (
    <div className="flex flex-col gap-4">
      <div className="overflow-hidden rounded-xl border border-line bg-white">
        {assumptions.length > 0 && (
          <Section title="Calculation assumptions">
            <ul className="list-disc space-y-1 pl-4">
              {assumptions.map((text) => <li key={text}>{text}</li>)}
            </ul>
          </Section>
        )}
        {sources.length > 0 && (
          <Section title="Official sources">
            <ul className="list-disc space-y-1 pl-4">
              {sources.map((url) => (
                <li key={url}>
                  <a href={url} target="_blank" rel="noopener noreferrer" className="font-medium text-brand hover:text-brand-dark hover:underline">
                    {sourceLabel(url)}
                  </a>
                </li>
              ))}
            </ul>
          </Section>
        )}
        {salaryCalculation && (
          <Section title="Calculation methodology">
            <p>{EMPLOYEE_METHOD}</p>
          </Section>
        )}
        <Section title={`Technical details · ${calls.length} ${calls.length === 1 ? "step" : "steps"}`} quiet>
          <p className="mb-3 text-[13px] leading-relaxed text-muted">
            The AI read your question and chose {calls.length === 1 ? "this calculation" : "these calculations"}. Every
            result below comes from Ratios&rsquo; own calculation code, not from the AI.
          </p>
          {checks && <NumberCheck checks={checks} />}
          <ol className="flex flex-col gap-2.5">
            {calls.map((call, index) => (
              <Step key={index} call={call} number={index + 1} />
            ))}
          </ol>
        </Section>
      </div>
    </div>
  );
}
