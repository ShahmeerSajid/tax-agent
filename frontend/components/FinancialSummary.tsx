/**
 * The green result card for a salary (employment income) calculation: three
 * headline numbers (total income tax, statutory contributions, estimated
 * take-home pay), a bar showing how the gross salary splits between them,
 * and a line-by-line breakdown.
 *
 * Every number shown comes straight from the calculator's result (the
 * calculate_employee_income_tax tool); nothing here calculates a new amount.
 * The bar's widths are the three amounts as shares of the salary, used only
 * to draw the bar; no percentage is written anywhere.
 *
 * employeeResult() checks that a tool result really has this shape, so the
 * card only appears when the numbers are all there.
 */

import { money, provinceName } from "@/lib/format";

// The parts of the calculator's result that the card uses.
export type EmployeeResult = {
  tax_year: number;
  province: string;
  employment_income: number;
  federal_tax: number;
  provincial_tax: number;
  total_income_tax: number;
  take_home_pay: number;
  contributions: { cpp: number; cpp2: number; ei: number; total: number };
  ontario?: { health_premium?: number } | null;
};

// Returns the result in the card's shape if every number is present, else null.
export function employeeResult(result: unknown): EmployeeResult | null {
  const r = result as Partial<EmployeeResult> | null;
  const c = r?.contributions;
  const numbers = [r?.employment_income, r?.federal_tax, r?.provincial_tax, r?.total_income_tax, r?.take_home_pay, c?.cpp, c?.cpp2, c?.ei, c?.total];
  if (!r || !c || numbers.some((n) => typeof n !== "number") || typeof r.province !== "string") return null;
  return r as EmployeeResult;
}

// One row of the breakdown: a label on the left, an amount on the right.
function Row({ label, value, minus = false, strong = false, sub = false }: { label: string; value: number; minus?: boolean; strong?: boolean; sub?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 ${sub ? "pb-2.5 pl-3.5 text-[13px] text-faint" : "py-1.5"} ${strong ? "font-semibold text-ink" : ""}`}>
      <span className={sub || strong ? "" : "text-body"}>{label}</span>
      <span className="tabular-nums">{minus ? `−${money(value)}` : money(value)}</span>
    </div>
  );
}

// The whole card.
export function FinancialSummary({ result }: { result: EmployeeResult }) {
  const gross = result.employment_income;
  const share = (value: number) => (gross > 0 ? `${Math.max(0, (value / gross) * 100)}%` : "0%");
  const healthPremium = result.ontario?.health_premium ?? 0;
  const province = provinceName(result.province);

  return (
    <section
      aria-label="Financial summary"
      className="overflow-hidden rounded-2xl border border-line bg-white shadow-[0_1px_2px_rgba(10,37,64,0.04),0_12px_32px_-20px_rgba(10,37,64,0.18)]"
    >
      <div className="grid grid-cols-1 sm:grid-cols-3">
        <div className="border-b border-line-soft px-[22px] py-5 sm:border-b-0 sm:border-r">
          <div className="flex items-center gap-2 text-[13px] text-muted">
            <span aria-hidden="true" className="size-2 rounded-sm bg-ink" />
            Total income tax
          </div>
          <div className="mt-2 text-[26px] font-semibold tracking-tight tabular-nums">{money(result.total_income_tax)}</div>
        </div>
        <div className="border-b border-line-soft px-[22px] py-5 sm:border-b-0 sm:border-r">
          <div className="flex items-center gap-2 text-[13px] text-muted">
            <span aria-hidden="true" className="size-2 rounded-sm bg-[#94A3B8]" />
            Statutory contributions
          </div>
          <div className="mt-2 text-[26px] font-semibold tracking-tight tabular-nums">{money(result.contributions.total)}</div>
        </div>
        <div className="bg-brand-soft px-[22px] py-5">
          <div className="flex items-center gap-2 text-[13px] font-medium text-brand-dark">
            <span aria-hidden="true" className="size-2 rounded-sm bg-brand" />
            Estimated take-home pay
          </div>
          <div className="mt-2 text-[26px] font-bold tracking-tight text-brand-dark tabular-nums">{money(result.take_home_pay)}</div>
        </div>
      </div>

      <div className="flex flex-col gap-2 px-[22px] pb-[18px] pt-1">
        <div
          role="img"
          aria-label="Share of gross income going to income tax, statutory contributions and take-home pay"
          className="flex h-2.5 gap-0.5 overflow-hidden rounded-full"
        >
          <span style={{ width: share(result.total_income_tax) }} className="bg-ink" />
          <span style={{ width: share(result.contributions.total) }} className="bg-[#94A3B8]" />
          <span className="flex-1 bg-brand" />
        </div>
        <div className="text-xs text-muted">Share of your {money(gross)} gross employment income</div>
      </div>

      <div className="border-t border-line-soft px-[22px] pb-4 pt-2 text-sm">
        <div className="border-b border-[#F1F4F7] py-1.5">
          <Row label="Gross employment income" value={gross} strong />
        </div>
        <div className="border-b border-[#F1F4F7] py-1">
          <Row label="Federal income tax" value={result.federal_tax} minus />
          <Row label={`${province} income tax`} value={result.provincial_tax} minus />
          {healthPremium > 0 && <Row label="includes Ontario Health Premium" value={healthPremium} sub />}
        </div>
        <div className="border-b border-[#F1F4F7] py-1">
          <Row label="CPP contributions" value={result.contributions.cpp} minus />
          {result.contributions.cpp2 > 0 && <Row label="CPP2 contributions" value={result.contributions.cpp2} minus />}
          <Row label="EI premiums" value={result.contributions.ei} minus />
        </div>
        <div className="flex justify-between gap-4 pt-3 font-bold text-brand-dark">
          <span>Estimated take-home pay</span>
          <span className="tabular-nums">{money(result.take_home_pay)}</span>
        </div>
      </div>
    </section>
  );
}
