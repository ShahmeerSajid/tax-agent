"""
This file applies tax credits, which are subtracted from the bracket tax. It
has two main functions. tax_after_basic_personal_credit() applies only the
basic personal amount (BPA), the amount of income everyone gets tax-free: the
BPA times the lowest bracket rate is subtracted from the federal and the
provincial tax, never going below zero. The federal BPA shrinks for net
incomes between two thresholds, and Yukon follows the federal amount.
employment_income_tax() is for salaried employees. It works out CPP, CPP2 and
EI from the salary, deducts the "enhanced" part of CPP (the first additional
contribution and CPP2) from income, then subtracts four credits: the BPA, the
base CPP credit, the EI credit and the Canada employment amount (federal, and
Yukon only). It also returns the take-home pay.

We need this because bracket tax alone overstates what an employee really
pays, and the AI must never subtract credits itself. Every amount and rule is
read from data/tax_credits_<year>.json and data/tax_parameters_<year>.json, which
store the official CRA pages (T4127 payroll formulas, T4032 tables). Only
verified credits are applied. Quebec is not supported (it has QPP, QPIP and
its own credits), and for Manitoba incomes above 200,000 the provincial BPA is
not applied; both cases are reported in the result. For Ontario, both
functions also add the surtax and Health Premium and subtract the Ontario tax
reduction (see ontario.py). Other credits (age, tuition, medical, donations
and so on) are still not included, and the result says so. Both main
functions take an optional tax_year (default: the latest finalized year).
"""

import json

from backend.calculator import calculate_tax
from backend.common import caveats, check_amount, finish, get_parameters, get_rules, normalize_province
from backend.ontario import REDUCTION_NOTE, ontario_additions
from backend.payroll import _cpp_employee
from backend.years import data_path, resolve_year

CREDITS_PATH = data_path("tax_credits", 2026)

OTHER_CREDITS_NOTE = (
    "Only the basic personal amount credit is applied. Other credits (Canada employment "
    "amount, CPP/EI credits, age, tuition, medical, donations, etc.) are not included."
)
EMPLOYEE_NOTES = [
    "Credits applied: basic personal amount, base CPP, EI and the Canada employment amount. "
    "Other credits (age, tuition, medical, donations, etc.) are not included.",
    "Assumes a full year with one employer, age 18 to 69, no other income and no other deductions.",
]


# Reads data/tax_credits_<year>.json (basic personal amounts, employment
# credit figures and their source pages) and returns it as a dictionary. With
# a path, that exact file is read; otherwise the file of the given year, or of
# the default year when no year is given. A draft year is refused unless
# allow_draft is True.
def load_credits(path=None, year=None, allow_draft=False):
    if path is None:
        path = data_path("tax_credits", resolve_year(year, "tax_credits", allow_draft))
    with open(path) as f:
        return json.load(f)


# Returns the federal basic personal amount for a given net income. Up to the
# phase start it is the maximum (16,452); above the phase end it is the
# minimum (14,829); in between it shrinks in a straight line.
def federal_bpa(net_income, federal):
    low, high = federal["phase_start_net_income"], federal["phase_end_net_income"]
    top, bottom = federal["bpa_max"], federal["bpa_min"]
    if net_income <= low:
        return float(top)
    if net_income >= high:
        return float(bottom)
    return round(top - (net_income - low) * (top - bottom) / (high - low), 2)


# Returns the provincial basic personal amount for a province, or None plus a
# reason when we cannot apply it (no verified amount stored, or Manitoba above
# the income where its amount starts to shrink). Yukon uses the federal amount.
def _provincial_bpa(income, code, credits, federal_amount):
    entry = credits["provinces"].get(code)
    if entry is None:
        return None, credits["not_available"].get(code, "No verified BPA is stored.")
    if entry.get("follows_federal_formula"):
        return federal_amount, None
    if "applied_up_to_net_income" in entry and income > entry["applied_up_to_net_income"]:
        return None, (
            f"The {code} BPA is reduced for net income above "
            f"{entry['applied_up_to_net_income']:,}; that reduction is not modelled."
        )
    return float(entry["bpa"]), None


# Collects the federal source page plus the province's own source page, so
# every result lists where its credit amounts came from.
def _credit_sources(code, credits):
    sources = list(credits["federal"]["source_urls"])
    entry = credits["provinces"].get(code)
    if entry:
        sources.append(entry["source_url"])
    return sources


# For Ontario, adds the surtax, subtracts the Ontario tax reduction and adds
# the Health Premium to the provincial tax after credits. For every other
# province it returns the tax unchanged. Returns the final provincial tax, the
# Ontario breakdown (or None), extra notes and extra sources.
def _provincial_extras(code, prov_net, taxable, params):
    if code != "ON":
        return prov_net, None, [], []
    ontario = params["ontario"]
    extra = ontario_additions(prov_net, taxable, ontario)
    return extra["ontario_tax"], extra, [REDUCTION_NOTE, ontario["note"]], ontario["source_urls"]


# Province caveats, minus the Ontario surtax and Health Premium warning,
# because the functions in this file include both.
def _remaining_caveats(code):
    return [c for c in caveats(code) if "Ontario surtax" not in c]


# Tax on a taxable income after only the basic personal amount credit,
# federal and provincial. Returns the tax before and after the credit, the
# amounts used, and whether the provincial credit was skipped (incomplete).
def tax_after_basic_personal_credit(income, province, tax_year=None):
    rules = get_rules(tax_year)
    params = get_parameters(tax_year)
    credits = load_credits(year=tax_year)
    amount = check_amount(income, "Income")
    code = normalize_province(province, rules)
    tax = calculate_tax(amount, code, rules)

    fed_rate = rules["jurisdictions"]["federal"]["brackets"][0]["rate"]
    prov_rate = rules["jurisdictions"][code]["brackets"][0]["rate"]
    fed_bpa = federal_bpa(amount, credits["federal"])
    fed_credit = round(fed_bpa * fed_rate, 2)
    fed_net = round(max(tax["federal_tax"] - fed_credit, 0.0), 2)

    prov_bpa, reason = _provincial_bpa(amount, code, credits, fed_bpa)
    missing = []
    if prov_bpa is None:
        prov_credit = 0.0
        prov_net = tax["provincial_tax"]
        missing.append(f"Provincial BPA credit not applied: {reason}")
    else:
        prov_credit = round(prov_bpa * prov_rate, 2)
        prov_net = round(max(tax["provincial_tax"] - prov_credit, 0.0), 2)
    prov_final, ontario, extra_notes, extra_sources = _provincial_extras(code, prov_net, amount, params)

    return finish(
        {
            "income": amount,
            "province": code,
            "federal_tax_before_credit": tax["federal_tax"],
            "federal_bpa": fed_bpa,
            "federal_bpa_credit": fed_credit,
            "federal_tax_after_credit": fed_net,
            "provincial_tax_before_credit": tax["provincial_tax"],
            "provincial_bpa": prov_bpa,
            "provincial_bpa_credit": prov_credit,
            "provincial_tax_after_credit": prov_net,
            "ontario": ontario,
            "total_tax_before_credit": tax["total_tax"],
            "total_tax_after_basic_personal_credit": round(fed_net + prov_final, 2),
            "incomplete": bool(missing),
            "missing": missing,
            "caveats": _remaining_caveats(code),
            "notes": [OTHER_CREDITS_NOTE, credits["note"]] + extra_notes,
            "sources": tax["sources"] + _credit_sources(code, credits) + extra_sources,
        },
        "calculation",
        rules["tax_year"],
    )


# Works out the CPP, CPP2 and EI an employee pays on a salary, and splits CPP
# into the base part (which gives a credit) and the first additional part
# (which is deducted from income), following the T4127 formulas.
def _employee_contributions(salary, params, employment):
    cpp, ei = params["cpp"], params["ei"]
    cpp_total, cpp2 = _cpp_employee(salary, cpp)
    ei_premium = min(
        round(min(salary, ei["max_insurable_earnings"]) * ei["rate_outside_quebec"], 2),
        ei["max_premium_outside_quebec"],
    )
    base_share = employment["cpp_base_rate"] / cpp["employee_rate"]
    extra_share = employment["cpp_first_additional_rate"] / cpp["employee_rate"]
    return {
        "cpp": cpp_total,
        "cpp2": cpp2,
        "ei": ei_premium,
        "cpp_base_for_credit": round(cpp_total * base_share, 2),
        "enhanced_cpp_deduction": round(cpp_total * extra_share + cpp2, 2),
    }


# Full calculation for an employee's salary: contributions, taxable income
# after the enhanced CPP deduction, bracket tax, the four credits at the
# federal and provincial level, the final tax and the take-home pay. It also
# returns ready-made totals (cpp_total, total_deductions) so Gemini can quote
# them instead of adding numbers itself.
def employment_income_tax(employment_income, province, tax_year=None):
    rules = get_rules(tax_year)
    params = get_parameters(tax_year)
    credits = load_credits(year=tax_year)
    employment = credits["employment_credits"]
    salary = check_amount(employment_income, "Employment income")
    code = normalize_province(province, rules)
    if code == "QC":
        raise ValueError(
            "Quebec is not supported for salary calculations yet: QPP, QPIP and "
            "Quebec's own credits are not in the project."
        )

    paid = _employee_contributions(salary, params, employment)
    taxable = round(max(salary - paid["enhanced_cpp_deduction"], 0.0), 2)
    tax = calculate_tax(taxable, code, rules)
    fed_rate = rules["jurisdictions"]["federal"]["brackets"][0]["rate"]
    prov_rate = rules["jurisdictions"][code]["brackets"][0]["rate"]
    employment_amount = float(min(employment["canada_employment_amount"], salary))

    fed_bpa = federal_bpa(taxable, credits["federal"])
    fed_base = fed_bpa + paid["cpp_base_for_credit"] + paid["ei"] + employment_amount
    fed_credits = round(fed_base * fed_rate, 2)
    fed_net = round(max(tax["federal_tax"] - fed_credits, 0.0), 2)

    missing = []
    prov_bpa, reason = _provincial_bpa(taxable, code, credits, fed_bpa)
    if prov_bpa is None:
        missing.append(f"Provincial BPA credit not applied: {reason}")
        prov_bpa = 0.0
    prov_employment = employment_amount if code in employment["provinces_with_employment_amount"] else 0.0
    prov_base = prov_bpa + paid["cpp_base_for_credit"] + paid["ei"] + prov_employment
    prov_credits = round(prov_base * prov_rate, 2)
    prov_net = round(max(tax["provincial_tax"] - prov_credits, 0.0), 2)
    prov_final, ontario, extra_notes, extra_sources = _provincial_extras(code, prov_net, taxable, params)

    total_tax = round(fed_net + prov_final, 2)
    contributions = round(paid["cpp"] + paid["cpp2"] + paid["ei"], 2)
    return finish(
        {
            "employment_income": salary,
            "province": code,
            "contributions": {
                **paid,
                "cpp_total": round(paid["cpp"] + paid["cpp2"], 2),
                "total": contributions,
            },
            "taxable_income": taxable,
            "federal_tax_before_credits": tax["federal_tax"],
            "federal_credits": {
                "basic_personal_amount": fed_bpa,
                "base_cpp": paid["cpp_base_for_credit"],
                "ei": paid["ei"],
                "canada_employment_amount": employment_amount,
                "credit_rate": fed_rate,
                "total_credit": fed_credits,
            },
            "federal_tax": fed_net,
            "provincial_tax_before_credits": tax["provincial_tax"],
            "provincial_credits": {
                "basic_personal_amount": prov_bpa,
                "base_cpp": paid["cpp_base_for_credit"],
                "ei": paid["ei"],
                "employment_amount": prov_employment,
                "credit_rate": prov_rate,
                "total_credit": prov_credits,
            },
            "provincial_tax": prov_final,
            "ontario": ontario,
            "total_income_tax": total_tax,
            "total_deductions": round(total_tax + contributions, 2),
            "take_home_pay": round(salary - total_tax - contributions, 2),
            "incomplete": bool(missing),
            "missing": missing,
            "caveats": _remaining_caveats(code),
            "notes": EMPLOYEE_NOTES + [employment["note"]] + extra_notes,
            "sources": list(dict.fromkeys(
                tax["sources"]
                + params["cpp"]["source_urls"]
                + params["ei"]["source_urls"]
                + _credit_sources(code, credits)
                + extra_sources
            )),
        },
        "calculation",
        rules["tax_year"],
    )
