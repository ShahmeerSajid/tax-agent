# Data Sources

Every website we have actually extracted tax information from. Nothing planned or hypothetical is listed here.

**How the data got in:** values were read from these pages by hand and saved in `data/tax_rules_2026.json` and `data/tax_parameters_2026.json`. No scraper or ingestion agent runs yet.

**Maintenance rules**
- Add an entry the moment a new page is used for extraction. Update the entry when its URL, purpose or code usage changes.
- One entry per URL. If a page serves several purposes, extend its entry instead of adding a second one.

---

## 1. CRA: Canadian income tax rates (current year)

- **URL:** https://www.canada.ca/en/revenue-agency/services/tax/individuals/frequently-asked-questions-individuals/canadian-income-tax-rates-individuals-current-previous-years/current-year.html
- **Purpose:** Federal brackets and rates, and the brackets and rates of every province and territory except Quebec. This is the base of every tax calculation.
- **Stored in:** `data/tax_rules_2026.json` (federal, NL, PE, NS, NB, ON, MB, SK, AB, BC, YT, NT, NU), then the database tables `jurisdictions` and `brackets`.
- **Code usage:**
  - `backend/load_data.py`: `load()` copies the JSON into Neon.
  - `backend/rules_db.py`: `load_rules_from_db()` reads it back.
  - `backend/calculator.py`: `bracket_tax()`, `calculate_tax()`.
  - `backend/core_tax.py`: all functions (tax, breakdown, rates, what-ifs, province comparison).
  - Watched by the agents (`data/sources.yaml`, id `cra_brackets_current_year`): `backend/Agents/ingestion_agent.py`, `backend/Agents/verification_agent.py`.
  - `backend/capital_gains.py`, `backend/payroll.py` (`self_employment_tax`), `backend/scenarios.py`, `backend/tax_years.py`: call `calculate_tax()`.
  - `backend/tools.py`: most tools, for example `calculate_income_tax`.

## 2. Revenu Québec: Income tax rates

- **URL:** https://www.revenuquebec.ca/en/citizens/income-tax-return/completing-your-income-tax-return/income-tax-rates/
- **Purpose:** Quebec's own provincial brackets and rates, because Quebec runs a separate tax system.
- **Stored in:** `data/tax_rules_2026.json` (QC), then the database tables `jurisdictions` and `brackets`.
- **Code usage:** same as source 1 whenever the province is `QC`. Watched by the agents as `revenu_quebec_brackets`.

## 3. CRA: MP, DB, RRSP, DPSP, ALDA, TFSA limits, YMPE and the YAMPE

- **URL:** https://www.canada.ca/en/revenue-agency/services/tax/registered-plans-administrators/pspa/mp-rrsp-dpsp-tfsa-limits-ympe.html
- **Purpose:** RRSP dollar limits (2024 to 2027) and TFSA annual limits (2009 to 2026). It also confirms the 2026 CPP ceilings (YMPE and YAMPE).
- **Stored in:** `data/tax_parameters_2026.json` under `rrsp.dollar_limit_by_year` and `tfsa.annual_limit_by_year`.
- **Code usage:**
  - `backend/savings_accounts.py`: `rrsp_deduction_limit()`, `tfsa_contribution_room()`.
  - `backend/reference.py`: `verified_parameters()`, `verify_source()`.
  - `backend/tools.py`: `get_verified_tax_parameters`, `calculate_rrsp_deduction_limit`, `calculate_tfsa_contribution_room`.
  - Watched by the agents as `cra_registered_plan_limits` (RRSP 2026 and 2027 dollar limits, TFSA 2026 limit).

## 4. CRA: How contributions affect your RRSP deduction limit

- **URL:** https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/rrsps-related-plans/contributing-a-rrsp-prpp/contributions-affect-your-rrsp-prpp-deduction-limit.html
- **Purpose:** The RRSP deduction limit formula: carry-forward room, plus the lesser of 18% of last year's earned income and the annual limit, adjusted for pension amounts.
- **Stored in:** `data/tax_parameters_2026.json` under `rrsp.earned_income_rate`.
- **Code usage:**
  - `backend/savings_accounts.py`: `rrsp_deduction_limit()`.
  - `backend/reference.py`: `verified_parameters()`, `verify_source()`.
  - `backend/tools.py`: `calculate_rrsp_deduction_limit`.

## 5. CRA: CPP contribution rates, maximums and exemptions

- **URL:** https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/payroll/payroll-deductions-contributions/canada-pension-plan-cpp/cpp-contribution-rates-maximums-exemptions.html
- **Purpose:** 2026 CPP basic exemption, maximum pensionable earnings, contribution rate and maximum contributions (employee and self-employed).
- **Stored in:** `data/tax_parameters_2026.json` under `cpp`.
- **Code usage:**
  - `backend/payroll.py`: `employee_payroll_deductions()`, `self_employment_tax()`.
  - `backend/reference.py`: `verified_parameters()`, `verify_source()`.
  - `backend/tools.py`: `calculate_employee_payroll_deductions`, `calculate_self_employment_tax_and_cpp`, `get_verified_tax_parameters`.
  - Watched by the agents as `cra_cpp_rates` (YMPE, basic exemption, rate, employee and self-employed maximums).

## 6. ESDC: Maximum benefit amounts and related figures, CPP 2026

- **URL:** https://www.canada.ca/en/employment-social-development/programs/pensions/pension/statistics/2026-quarterly-april-june.html
- **Purpose:** The CPP2 figures (second additional contribution) that the CRA CPP page does not list: YAMPE, the 4% and 8% rates, and their maximums.
- **Stored in:** `data/tax_parameters_2026.json` under `cpp` (`yampe`, `cpp2_*`).
- **Code usage:** same as source 5.

## 7. CRA: EI premium rates and maximums

- **URL:** https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/payroll/payroll-deductions-contributions/employment-insurance-ei/ei-premium-rates-maximums.html
- **Purpose:** 2026 EI maximum insurable earnings, employee premium rates (Quebec and outside Quebec), maximum premiums and the employer multiplier.
- **Stored in:** `data/tax_parameters_2026.json` under `ei`.
- **Code usage:**
  - `backend/payroll.py`: `employee_payroll_deductions()`.
  - `backend/reference.py`: `verified_parameters()`, `verify_source()`.
  - `backend/tools.py`: `calculate_employee_payroll_deductions`, `get_verified_tax_parameters`.
  - Watched by the agents as `cra_ei_rates` (maximum insurable earnings, rates and maximum premiums inside and outside Quebec).

## 8. CRA: Update on the administration of the proposed capital gains changes

- **URL:** https://www.canada.ca/en/revenue-agency/news/newsroom/tax-tips/tax-tips-2025/update-cra-administration-proposed-capital-gains-taxation-changes.html
- **Purpose:** States that the one-half capital gains inclusion rate is the currently enacted rate that the CRA administers.
- **Stored in:** `data/tax_parameters_2026.json` under `capital_gains.inclusion_rate` and its note.
- **Code usage:**
  - `backend/capital_gains.py`: `capital_gains_tax()`.
  - `backend/reference.py`: `verified_parameters()`, `verify_source()`.
  - `backend/tools.py`: `calculate_capital_gains_tax`, `get_verified_tax_parameters`.

## 9. Prime Minister of Canada: Cancellation of the proposed capital gains tax increase

- **URL:** https://www.pm.gc.ca/en/news/news-releases/2025/03/21/prime-minister-mark-carney-cancels-proposed-capital-gains-tax-increase
- **Purpose:** Official announcement (2025-03-21) that the proposed increase in the inclusion rate is cancelled. It does not state the rate itself, so it supports source 8.
- **Stored in:** `data/tax_parameters_2026.json` under `capital_gains` (note and source list).
- **Code usage:** same as source 8.

## 10. CRA: What is a TFSA

- **URL:** https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/tax-free-savings-account/what.html
- **Purpose:** How a TFSA is taxed: income and capital gains are generally tax-free, withdrawals are tax-free, contributions are not deductible, and over-contributions or professional-style trading can be taxed.
- **Stored in:** `data/tax_parameters_2026.json` under `tfsa.tax_treatment`.
- **Code usage:**
  - `backend/reference.py`: `verified_parameters()`, `verify_source()`.
  - `backend/tools.py`: `get_verified_tax_parameters` (topic `tfsa`).

## 11. CRA: T4127 Payroll Deductions Formulas (January 2026, 122nd edition)

- **URL:** https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/payroll-deductions-t4127-payroll-deductions-formulas/t4127-jan-122nd-edition-effective-january-1-2026/t4127-jan-payroll-deductions-formulas-computer-programs.html
- **Note:** the old address of this page now shows the 2027 edition, so we use the edition-specific address above.
- **Purpose:** Federal basic personal amount (maximum, minimum and phase-down range), the Canada employment amount (1,501), the CPP and EI credit formulas (base CPP share 0.0495/0.0595, maximums 3,519.45 and 1,123.07), the enhanced CPP deduction, the rule that provinces use their lowest rate, the Manitoba high-income rule, and Ontario's surtax thresholds (5,818 and 7,446), tax reduction (300) and Health Premium bands.
- **Stored in:** `data/tax_credits_2026.json` under `federal`, `employment_credits` and `note`; `data/tax_parameters_2026.json` under `ontario`. Watched by the agents for 2026 as `cra_t4127_payroll_formulas`.
- **Code usage:**
  - `backend/credits.py`: `tax_after_basic_personal_credit()`, `employment_income_tax()`, `federal_bpa()`.
  - `backend/ontario.py`: `ontario_additions()`.
  - `backend/reference.py`: `verify_source()`.
  - `backend/tools.py`: `calculate_tax_after_basic_personal_credit`, `calculate_employee_income_tax`, `get_verified_tax_parameters` (topic `ontario`).

## 12. CRA: T4032 Payroll Deductions Tables, general information (one page per province or territory)

- **URL pattern:** `https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/t4032-payroll-deductions-tables/t4032{xx}-{jan|july}/t4032{xx}-{january|july}-general-information.html`, where `{xx}` is on, ab, bc, sk, ns, nb, nt, nu, pe, yt or mb. The exact page for each is stored in the JSON file.
- **Purpose:** The 2026 provincial or territorial basic personal amount. Quebec is not stored because its system differs. Newfoundland and Labrador comes from source 13.
- **Stored in:** `data/tax_credits_2026.json` under `provinces` (`source_url` for each).
- **Code usage:** same as source 11.

## 13. CRA: T4127 Payroll Deductions Formulas (July 2026, 123rd edition)

- **URL:** https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/payroll-deductions-t4127-payroll-deductions-formulas/t4127-jul-123rd-edition-effective-july-1-2026/t4127-jul-payroll-deductions-formulas.html
- **Purpose:** Newfoundland and Labrador's 2026 basic personal amount (13,094), announced April 29, 2026 and effective January 1, 2026.
- **Stored in:** `data/tax_credits_2026.json` under `provinces.NL`.
- **Code usage:** same as source 11.

## 14. CRA: T4127 Payroll Deductions Formulas (January 2027, 124th edition)

- **URL:** https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/t4127-payroll-deductions-formulas/t4127-jan/t4127-jan-payroll-deductions-formulas-computer-programs.html
- **Purpose:** 2027 figures for the draft 2027 year: federal basic personal amount formula, Manitoba BPA formula, provincial basic amounts and the Canada employment amount (Table 8.2), base and first additional CPP rates, YAMPE and CPP2 maximum (Tables 8.4 to 8.6), and Ontario's surtax, tax reduction and Health Premium (Ontario section). This address shows the current edition, so it is listed for 2027 only; source 11 is used for 2026.
- **Stored in:** `data/tax_credits_2027.json` and `data/tax_parameters_2027.json` (only after Agent 2 verifies and you approve).
- **Code usage:** watched by the agents as `cra_t4127_payroll_formulas` (`data/sources.yaml`, `urls_by_year` 2027): `backend/Agents/ingestion_agent.py`, `backend/Agents/verification_agent.py`.
