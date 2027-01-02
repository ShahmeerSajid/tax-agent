"""
This file lets the agent work across tax years. available_years() lists the
years the app can answer for (each year has its own data files in data/, and a
year made with the new_year command counts only once it is finalized), the
draft years still being built, and the default year used when nobody names a
year. compare_years() runs the same income through two years' data and reports
both the bracket tax and the tax after the basic personal amount credit for
each year, with the difference.

We need this because "how does my tax change next year" is a common question,
and each year must come from its own verified data, never from memory. The
years come from backend/years.py (the file names in data/), so adding a year
needs no code change. A year without data, or still a draft, gives a clear
error that names the years we do have, so the agent can tell the user instead
of guessing.
"""

from backend.common import check_amount, check_year, finish
from backend.credits import tax_after_basic_personal_credit
from backend.years import available_years as years_with_files
from backend.years import default_year, is_draft


# Lists the tax years with data: the ones the app can use, the ones still
# being built (drafts, not usable yet), and the default year.
def available_years():
    all_years = years_with_files("tax_rules")
    ready = [y for y in all_years if not is_draft(y)]
    drafts = [y for y in all_years if is_draft(y)]
    return finish(
        {
            "available_years": ready,
            "draft_years_not_available_yet": drafts,
            "default_year": default_year(),
        },
        "reference",
        default_year(),
    )


# Compares the same income in two tax years: bracket tax and tax after the
# basic personal amount credit in each year, and how much each changes
# (second year minus first). Raises ValueError for a year without data or a
# draft year, naming the years that are available.
def compare_years(income, province, year_a, year_b):
    amount = check_amount(income, "Income")
    first = check_year(year_a, "First year", 1990, 2100)
    second = check_year(year_b, "Second year", 1990, 2100)
    if first == second:
        raise ValueError("Choose two different tax years")
    a = tax_after_basic_personal_credit(amount, province, first)
    b = tax_after_basic_personal_credit(amount, province, second)
    return finish(
        {
            "income": amount,
            "province": a["province"],
            "year_a": {
                "year": first,
                "bracket_tax_before_credits": a["total_tax_before_credit"],
                "tax_after_basic_personal_credit": a["total_tax_after_basic_personal_credit"],
            },
            "year_b": {
                "year": second,
                "bracket_tax_before_credits": b["total_tax_before_credit"],
                "tax_after_basic_personal_credit": b["total_tax_after_basic_personal_credit"],
            },
            "change_in_bracket_tax": round(b["total_tax_before_credit"] - a["total_tax_before_credit"], 2),
            "change_in_tax_after_credit": round(
                b["total_tax_after_basic_personal_credit"] - a["total_tax_after_basic_personal_credit"], 2
            ),
            "incomplete": a["incomplete"] or b["incomplete"],
            "missing": a["missing"] + b["missing"],
            "caveats": list(dict.fromkeys(a["caveats"] + b["caveats"]))
            + ["Same income in both years; each year uses its own verified data."],
            "notes": [a["notes"][0]],
            "sources": list(dict.fromkeys(a["sources"] + b["sources"])),
        },
        "calculation",
        second,
    )
