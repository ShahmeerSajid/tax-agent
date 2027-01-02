/**
 * Shapes of data shared by several files, so TypeScript can check them.
 */

// What FastAPI's /tax-years returns: the years that can be used, the draft
// years still being checked, and the default year.
export type TaxYears = {
  available_years: number[];
  draft_years: number[];
  default_year: number;
};

// The signed-in person, as the pages need them (null for a guest).
export type SignedInUser = { name: string; email: string } | null;
