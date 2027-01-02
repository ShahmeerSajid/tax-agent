/**
 * Small helpers for showing things to people: money in Canadian dollars,
 * province names, and friendly names for our calculator tools. They only
 * change how a value looks; they never calculate a new number.
 */

const MONEY = new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" });

// Shows a number as Canadian dollars with cents, e.g. 17033.56 → "$17,033.56".
export function money(value: number): string {
  return MONEY.format(value);
}

const PROVINCES: Record<string, string> = {
  AB: "Alberta",
  BC: "British Columbia",
  MB: "Manitoba",
  NB: "New Brunswick",
  NL: "Newfoundland and Labrador",
  NS: "Nova Scotia",
  NT: "Northwest Territories",
  NU: "Nunavut",
  ON: "Ontario",
  PE: "Prince Edward Island",
  QC: "Quebec",
  SK: "Saskatchewan",
  YT: "Yukon",
};

// Turns a two-letter code into the province's name, e.g. "ON" → "Ontario".
export function provinceName(code: string): string {
  return PROVINCES[code] ?? code;
}

const TOOL_LABELS: Record<string, string> = {
  calculate_employee_income_tax: "Employment income tax calculator",
  calculate_tax_after_basic_personal_credit: "Income tax calculator (with basic personal amount)",
  calculate_income_tax: "Bracket tax calculator",
  get_tax_breakdown_by_bracket: "Tax bracket breakdown",
  get_tax_rates: "Marginal and average tax rates",
  get_next_bracket_threshold: "Next tax bracket",
  calculate_deduction_to_drop_bracket: "Deduction to lower your bracket",
  compare_provinces: "Province comparison",
  compare_tax_with_deduction: "Deduction comparison",
  calculate_tax_on_additional_income: "Extra income calculator",
  calculate_after_tax_income: "After-tax income calculator",
  calculate_income_needed_for_target: "Target income calculator",
  simulate_tax_scenarios: "Scenario comparison",
  calculate_rrsp_deduction_limit: "RRSP deduction limit",
  calculate_rrsp_contribution_tax_savings: "RRSP tax savings calculator",
  calculate_tfsa_contribution_room: "TFSA contribution room",
  calculate_capital_gains_tax: "Capital gains tax calculator",
  calculate_employee_payroll_deductions: "CPP and EI calculator",
  calculate_self_employment_tax_and_cpp: "Self-employment tax and CPP calculator",
  compare_tax_between_years: "Tax year comparison",
  get_tax_brackets: "Official tax brackets",
  get_verified_tax_parameters: "Verified tax figures",
  list_available_tax_years: "Available tax years",
  list_jurisdictions: "Provinces and territories",
  resolve_province: "Province lookup",
  get_calculator_limitations: "What the calculator covers",
  verify_official_source: "Source check",
  list_official_sources: "Official source list",
  calculate_ontario_health_premium: "Ontario Health Premium",
  annualize_income: "Pay period converter",
};

// A friendly name for a tool, e.g. "calculate_employee_income_tax" →
// "Employment income tax calculator". Unknown tools keep a tidied-up name.
export function toolLabel(name: string): string {
  return TOOL_LABELS[name] ?? name.replace(/_/g, " ");
}

const ARG_LABELS: Record<string, string> = {
  employment_income: "Employment income",
  income: "Income",
  province: "Province",
  provinces: "Provinces",
  amount: "Amount",
  period: "Pay period",
  hours_per_week: "Hours per week",
  weeks_per_year: "Weeks per year",
  tax_year: "Tax year",
  year_a: "First year",
  year_b: "Second year",
  jurisdiction: "Jurisdiction",
  location: "Location",
  topic: "Topic",
  ympe: "Maximum pensionable earnings",
  yampe: "Second earnings ceiling (CPP2)",
  basic_exemption: "Basic exemption",
  employee_rate: "Employee contribution rate",
  employee_max: "Maximum employee contribution",
  self_employed_rate: "Self-employed contribution rate",
  self_employed_max: "Maximum self-employed contribution",
  cpp2_employee_rate: "CPP2 employee rate",
  cpp2_employee_max: "Maximum CPP2 employee contribution",
  cpp2_self_employed_rate: "CPP2 self-employed rate",
  cpp2_self_employed_max: "Maximum CPP2 self-employed contribution",
  max_insurable_earnings: "Maximum insurable earnings",
  rate_outside_quebec: "Premium rate (outside Quebec)",
  rate_quebec: "Premium rate (Quebec)",
  max_premium_outside_quebec: "Maximum premium (outside Quebec)",
  max_premium_quebec: "Maximum premium (Quebec)",
  employer_multiplier: "Employer pays (times the employee amount)",
  earned_income_rate: "Share of earned income",
  inclusion_rate: "Inclusion rate",
  cpp_max_employer_contribution: "Maximum CPP",
  cpp2_max_employer_contribution: "Maximum CPP2",
  ei_max_employer_premium_outside_quebec: "Maximum EI premium (outside Quebec)",
  ei_max_employer_premium_quebec: "Maximum EI premium (Quebec)",
  url: "Source address",
  take_home_pay: "Take-home pay",
  total_income_tax: "Total income tax",
  total_tax: "Total tax",
  federal_tax_before_credits: "Federal tax before credits",
  provincial_tax_before_credits: "Provincial tax before credits",
  total_deductions: "Income tax plus CPP and EI",
  annual_income: "Annual income",
  taxable_income: "Taxable income",
  calculation: "Working",
};

// Words in a value's name that mean it is money, such as "employment_income",
// "capital_gains" or "take_home_pay". Counts of hours, weeks or years are not.
const MONEY_WORDS = /income|amount|max|ympe|yampe|threshold|base|cap\b|exemption|earnings|salary|contribution|deduction|gain|loss|room|withdrawal|pension|target|limit|adjustment|reversal|tax|pay|premium|surtax|reduction|credit|saving|cpp|ei\b/;
const NOT_MONEY = /hours|weeks|year|rate|count|multiplier/;

// A readable name for a tool input, e.g. "hours_per_week" → "Hours per week".
// A key like "cpp.ympe" (a figure inside a topic) gets the topic in front:
// "CPP · Maximum pensionable earnings".
export function argLabel(key: string): string {
  const dot = /^[a-z0-9_]+\./.test(key) ? key.indexOf(".") : -1;
  if (dot > 0) return `${key.slice(0, dot).replace(/_/g, " ").toUpperCase()} · ${argLabel(key.slice(dot + 1))}`;
  if (ARG_LABELS[key]) return ARG_LABELS[key];
  const words = key.replace(/_/g, " ").replace(/\b(rrsp|tfsa|cpp|ei|qpp)\b/g, (w) => w.toUpperCase());
  return words.charAt(0).toUpperCase() + words.slice(1);
}

// True for a web address, which is shown exactly as it is (never capitalised).
export function isLink(value: unknown): value is string {
  return typeof value === "string" && /^https?:\/\/\S+$/.test(value);
}

// Plain words for the status codes the source check returns.
const STATUS_LABELS: Record<string, string> = {
  stored_source: "Stored official source",
  official_domain_not_stored: "Official government site, but not a stored source",
  not_official: "Not an official source",
};

// A readable value for a tool input or output: rates as percentages
// (0.2297 → "22.97%"), money as dollars, other numbers with separators,
// yes/no for true/false, lists joined with commas, and a province code shown
// with its name (e.g. "ON" → "Ontario (ON)"), web addresses unchanged and
// status codes in plain words. It only changes how the value looks.
export function argValue(key: string, value: unknown): string {
  if (/^[a-z0-9_]+\./.test(key)) return argValue(key.slice(key.indexOf(".") + 1), value);
  if (key === "topic" && typeof value === "string") {
    if (value === "all") return "All topics";
    const words = value.replace(/_/g, " ").replace(/\b(rrsp|tfsa|cpp|ei)\b/g, (w) => w.toUpperCase());
    return words.charAt(0).toUpperCase() + words.slice(1);
  }
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") {
    if (/rate/.test(key)) return `${Number((value * 100).toFixed(2))}%`;
    if (MONEY_WORDS.test(key) && !NOT_MONEY.test(key)) return money(value);
    return key.includes("year") ? String(value) : value.toLocaleString("en-CA");
  }
  if (typeof value === "string") {
    if (["province", "provinces", "jurisdiction"].includes(key) && PROVINCES[value.toUpperCase()]) {
      return `${PROVINCES[value.toUpperCase()]} (${value.toUpperCase()})`;
    }
    if (isLink(value)) return value;
    if (STATUS_LABELS[value]) return STATUS_LABELS[value];
    const words = value.includes(" ") ? value : value.replace(/_/g, " ");
    return words.charAt(0).toUpperCase() + words.slice(1);
  }
  if (Array.isArray(value)) return value.map((item) => argValue(key, item)).join(", ");
  return JSON.stringify(value);
}

const RESULT_TYPES: Record<string, string> = {
  calculation: "Calculation",
  formula_estimate: "Estimate from an official formula",
  reference: "Official reference data",
};

// A readable name for the kind of result a calculator returned.
export function resultTypeLabel(kind: unknown): string | null {
  return typeof kind === "string" ? RESULT_TYPES[kind] ?? kind : null;
}

// The order in which inputs and results are listed: where the person lives
// first, then take-home pay, then income, then the taxes (total, federal,
// provincial), then rates. Anything not listed keeps its place after these.
// Saved chats come back from the database with their fields in a different
// order, so this keeps every chat looking the same.
const FIELD_ORDER = [
  "province",
  "provinces",
  "jurisdiction",
  "location",
  "take_home_pay",
  "after_tax_income",
  "employment_income",
  "income",
  "annual_income",
  "amount",
  "period",
  "hours_per_week",
  "weeks_per_year",
  "taxable_income",
  "total_income_tax",
  "total_tax",
  "total_tax_after_basic_personal_credit",
  "total_tax_before_credit",
  "federal_tax_before_credits",
  "federal_tax",
  "provincial_tax_before_credits",
  "provincial_tax",
  "total_deductions",
  "average_rate",
  "federal_marginal_rate",
  "provincial_marginal_rate",
  "combined_marginal_rate",
  "tax_year",
];

// Puts [name, value] pairs into FIELD_ORDER; unlisted names keep their order at the end.
export function orderFields(entries: [string, unknown][]): [string, unknown][] {
  const rank = (key: string) => {
    const index = FIELD_ORDER.indexOf(key);
    return index === -1 ? FIELD_ORDER.length : index;
  };
  return entries
    .map((entry, index) => ({ entry, index }))
    .sort((a, b) => rank(a.entry[0]) - rank(b.entry[0]) || a.index - b.index)
    .map(({ entry }) => entry);
}
