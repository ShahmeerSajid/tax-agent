"""
This file holds the small shared helpers that every other tax module uses, so
that the logic modules and the tool registry (tools.py) never repeat each
other. It loads the tax rules (from the JSON file by default, or from the Neon
database when RULES_SOURCE=db is set in .env) and the verified parameter file
data/tax_parameters_<year>.json (the year comes from backend/years.py), which
stores only figures read from official
Government of Canada pages together with their source links. It also validates
inputs (amounts must be finite and not negative, years must be whole numbers
in a sensible range), turns a city, a province name or a code into the
two-letter jurisdiction code, and lists the known limits of the calculator.

We need this because the whole project depends on one rule: the AI never does
tax math and never invents a number. Putting validation, province matching and
result labelling in one place means every tool behaves the same way and an
error is always a clear ValueError message that the tool layer turns into an
{"error": ...} answer. Every result is labelled by finish() with a
result_type: "calculation" (exact rule-based math), "reference" (a verified
figure looked up from our files) or "formula_estimate" (a formula applied to
numbers the user supplied, with stated assumptions), so the agent can say
honestly which kind of answer it is giving.
"""

import json
import math
import os
from pathlib import Path

from dotenv import load_dotenv

from backend.calculator import load_rules
from backend.years import data_path, resolve_year

load_dotenv()

PARAMETERS_PATH = data_path("tax_parameters", 2026)

PROVINCE_ALIASES = {
    "newfoundland": "NL",
    "newfoundland and labrador": "NL",
    "pei": "PE",
    "p.e.i.": "PE",
    "prince edward island": "PE",
    "nova scotia": "NS",
    "new brunswick": "NB",
    "quebec": "QC",
    "québec": "QC",
    "ontario": "ON",
    "manitoba": "MB",
    "saskatchewan": "SK",
    "alberta": "AB",
    "british columbia": "BC",
    "yukon": "YT",
    "northwest territories": "NT",
    "nunavut": "NU",
}

CITY_TO_PROVINCE = {
    "toronto": "ON",
    "ottawa": "ON",
    "mississauga": "ON",
    "brampton": "ON",
    "hamilton": "ON",
    "london": "ON",
    "markham": "ON",
    "vaughan": "ON",
    "kitchener": "ON",
    "waterloo": "ON",
    "windsor": "ON",
    "kingston": "ON",
    "oshawa": "ON",
    "barrie": "ON",
    "guelph": "ON",
    "sudbury": "ON",
    "thunder bay": "ON",
    "burlington": "ON",
    "oakville": "ON",
    "niagara falls": "ON",
    "st. catharines": "ON",
    "cambridge": "ON",
    "peterborough": "ON",
    "richmond hill": "ON",
    "montreal": "QC",
    "montréal": "QC",
    "quebec city": "QC",
    "laval": "QC",
    "gatineau": "QC",
    "longueuil": "QC",
    "sherbrooke": "QC",
    "trois-rivières": "QC",
    "trois-rivieres": "QC",
    "saguenay": "QC",
    "lévis": "QC",
    "levis": "QC",
    "vancouver": "BC",
    "victoria": "BC",
    "surrey": "BC",
    "burnaby": "BC",
    "richmond": "BC",
    "kelowna": "BC",
    "abbotsford": "BC",
    "nanaimo": "BC",
    "kamloops": "BC",
    "coquitlam": "BC",
    "langley": "BC",
    "prince george": "BC",
    "port moody": "BC",
    "calgary": "AB",
    "edmonton": "AB",
    "red deer": "AB",
    "lethbridge": "AB",
    "medicine hat": "AB",
    "grande prairie": "AB",
    "airdrie": "AB",
    "st. albert": "AB",
    "fort mcmurray": "AB",
    "saskatoon": "SK",
    "regina": "SK",
    "prince albert": "SK",
    "moose jaw": "SK",
    "winnipeg": "MB",
    "brandon": "MB",
    "halifax": "NS",
    "dartmouth": "NS",
    "sydney": "NS",
    "truro": "NS",
    "moncton": "NB",
    "saint john": "NB",
    "fredericton": "NB",
    "miramichi": "NB",
    "st. john's": "NL",
    "corner brook": "NL",
    "mount pearl": "NL",
    "charlottetown": "PE",
    "summerside": "PE",
    "whitehorse": "YT",
    "dawson city": "YT",
    "yellowknife": "NT",
    "iqaluit": "NU",
}

INCLUDED_IN_RESULTS = [
    "Federal and provincial/territorial bracket tax for the tax years that have data files "
    "(list_available_tax_years shows them).",
    "CPP, CPP2 and EI amounts outside Quebec, from verified figures for those years.",
    "RRSP, TFSA and capital gains figures from verified CRA pages.",
    "The basic personal amount credit (federal and all provinces except Quebec).",
    "Ontario surtax, Ontario tax reduction (without dependants) and Ontario Health Premium, "
    "in the two after-credit tools.",
    "For employees outside Quebec: base CPP, EI and Canada employment amount credits, the "
    "enhanced CPP deduction and take-home pay (calculate_employee_income_tax).",
]

NOT_INCLUDED_IN_RESULTS = [
    "Credits other than the basic personal amount, CPP, EI and the Canada employment amount "
    "(age, tuition, medical, donations, pension, disability, etc.). Missing dependency: "
    "verified amounts for each credit. The provincial basic personal amount is not applied "
    "for Quebec or for Manitoba incomes above 200,000.",
    "Refund or balance-owing estimates. "
    "Missing dependency: tax credits, plus withholding and deduction inputs.",
    "QPP and QPIP (Quebec). Missing dependency: verified Quebec contribution figures.",
    "The Ontario surtax, Ontario tax reduction and Ontario Health Premium in the bracket-only "
    "tools. They are included in calculate_tax_after_basic_personal_credit and "
    "calculate_employee_income_tax.",
    "The Quebec abatement on federal tax, so combined Quebec totals are not final.",
    "Dividends, the dividend tax credit, foreign income and other special income types.",
    "The principal residence exemption and the lifetime capital gains exemption.",
    "Tax years without data files. Each year needs its own verified data files, created "
    "from approved agent proposals.",
    "Search of tax guides and CRA documents (RAG). Missing dependency: the "
    "document chunk table, embeddings and the ingestion pipeline are not built yet.",
    "Live checks of web pages. Source checks only compare links with the stored list "
    "and an allowlist of official domains.",
]


# Loads the tax brackets of one tax year (the default year from .env when none
# is given): from data/tax_rules_<year>.json, or from the Neon database when
# RULES_SOURCE=db is set in .env. A draft year is refused unless allow_draft.
def get_rules(year=None, allow_draft=False):
    if os.environ.get("RULES_SOURCE", "json").strip().lower() == "db":
        from backend.rules_db import load_rules_from_db

        return load_rules_from_db(resolve_year(year, "tax_rules", allow_draft))
    return load_rules(year=year, allow_draft=allow_draft)


# Loads data/tax_parameters_<year>.json (RRSP, TFSA, CPP, EI, capital gains
# and Ontario figures with their source pages) for one tax year, the default
# year when none is given, and returns it as a dictionary. A draft year is
# refused unless allow_draft is True.
def get_parameters(year=None, allow_draft=False):
    with open(data_path("tax_parameters", resolve_year(year, "tax_parameters", allow_draft))) as f:
        return json.load(f)


# Checks that a dollar amount is a real number, finite and not negative, and
# returns it as a float. Raises ValueError with a clear message otherwise.
def check_amount(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    if value < 0:
        raise ValueError(f"{label} cannot be negative")
    return float(value)


# Checks that a year is a whole number between low and high, and returns it
# as an int. Raises ValueError otherwise.
def check_year(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a whole year such as 2026")
    if not math.isfinite(value) or int(value) != value:
        raise ValueError(f"{label} must be a whole year such as 2026")
    year = int(value)
    if not low <= year <= high:
        raise ValueError(f"{label} must be between {low} and {high}")
    return year


# Turns what the user typed (a code like "ON", a name like "Ontario", an alias,
# or a city like "Toronto, ON") into a two-letter province code. Raises
# ValueError if nothing matches.
def normalize_province(value, rules):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Province is required")
    jurisdictions = rules["jurisdictions"]
    names = {
        j["name"].lower(): code
        for code, j in jurisdictions.items()
        if code != "federal"
    }
    parts = [p.strip().lower() for p in value.split(",") if p.strip()]
    for part in reversed(parts):
        candidates = [
            part.upper(),
            names.get(part),
            PROVINCE_ALIASES.get(part),
            CITY_TO_PROVINCE.get(part),
        ]
        for code in candidates:
            if code and code != "FEDERAL" and code in jurisdictions:
                return code
    raise ValueError(
        f"Could not identify a province or territory from '{value}'. Use a "
        "two-letter code: NL, PE, NS, NB, QC, ON, MB, SK, AB, BC, YT, NT or NU."
    )


# Returns warnings that apply to a province, such as the missing Ontario surtax
# and Health Premium, or the missing Quebec abatement.
def caveats(code):
    notes = []
    if code == "ON":
        notes.append("Ontario surtax and Ontario Health Premium are not included.")
    if code == "QC":
        notes.append(
            "Quebec's abatement on federal tax is not applied, so the combined "
            "Quebec total is not reliable as a final number."
        )
    return notes


# Adds the result_type label (calculation, formula_estimate or reference) and
# the tax year to the front of every result dictionary.
def finish(data, kind, tax_year):
    return {"result_type": kind, "tax_year": tax_year, **data}
