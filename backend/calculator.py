"""
This file is the core tax calculator. It applies marginal tax brackets: each
slice of income is taxed only at the rate of the bracket it falls in, and the
slices are added up. calculate_tax() does this twice, once with the federal
brackets and once with the province's brackets, and returns both amounts, the
total and the official source pages. load_rules() reads the brackets of one
tax year from its JSON file (data/tax_rules_<year>.json); with no year it uses
the default year from .env (DEFAULT_TAX_YEAR, 2026 if not set).

We need this because every tax number the assistant gives must come from
plain, tested Python, never from the AI. The calculator does no credits and no
surtaxes; other modules (credits.py, ontario.py) build on its result.
"""

import json

from backend.years import data_path, resolve_year

RULES_PATH = data_path("tax_rules", 2026)


# Reads the brackets of one tax year and returns them as a dictionary. With a
# path, that exact file is read; otherwise the file of the given year (or of
# the default year when no year is given). A draft year is refused unless
# allow_draft is True.
def load_rules(path=None, year=None, allow_draft=False):
    if path is None:
        path = data_path("tax_rules", resolve_year(year, "tax_rules", allow_draft))
    with open(path) as f:
        return json.load(f)


# Applies a list of brackets to an income and returns the tax, rounded to the
# cent. Each bracket taxes only the part of income between the previous
# bracket's limit and its own limit ("up_to"; None means no limit).
def bracket_tax(income, brackets):
    tax = 0.0
    lower = 0.0
    for b in brackets:
        upper = b["up_to"]
        top = income if upper is None else min(income, upper)
        if top > lower:
            tax += (top - lower) * b["rate"]
        if upper is None or income <= upper:
            break
        lower = upper
    return round(tax, 2)


# Calculates federal and provincial bracket tax on an income for one
# province, using the given rules. Returns both taxes, the total and the
# source pages. Raises ValueError for an unknown province or a negative income.
def calculate_tax(income, province, rules):
    jurisdictions = rules["jurisdictions"]
    if province == "federal" or province not in jurisdictions:
        raise ValueError(f"Unknown province: {province}")
    if income < 0:
        raise ValueError("Income cannot be negative")

    federal = bracket_tax(income, jurisdictions["federal"]["brackets"])
    provincial = bracket_tax(income, jurisdictions[province]["brackets"])
    return {
        "income": income,
        "province": province,
        "federal_tax": federal,
        "provincial_tax": provincial,
        "total_tax": round(federal + provincial, 2),
        "sources": [
            jurisdictions["federal"]["source_url"],
            jurisdictions[province]["source_url"],
        ],
    }
