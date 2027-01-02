"""
These tests check that the tools work by tax year: a calculation with
tax_year=2026 equals the default, a year without data gives a clear error,
the list of years separates usable years from drafts, comparing two years
works on a temporary copy of the data with a fake second year, and the RRSP
and TFSA tools default to the current year. Run them with
pytest tests/test_tax_years.py.
"""

import json
import shutil
from pathlib import Path

import pytest

import backend.years as years
from backend import core_tax, credits, savings_accounts, tax_years

REAL_DATA = Path(__file__).parent.parent / "data"


# With no setting, the default year is the latest finalized one (2026 here).
@pytest.fixture(autouse=True)
def no_pinned_year(monkeypatch):
    monkeypatch.delenv("DEFAULT_TAX_YEAR", raising=False)
    monkeypatch.delenv("RULES_SOURCE", raising=False)


# Passing tax_year=2026 gives the same result as leaving it out.
def test_year_matches_default():
    assert core_tax.income_tax(90000, "ON", 2026) == core_tax.income_tax(90000, "ON")
    assert credits.employment_income_tax(90000, "ON", 2026)["total_income_tax"] == 17033.56


# A year without data is refused with the available years named.
def test_missing_year_error():
    with pytest.raises(ValueError, match="Available years"):
        core_tax.income_tax(90000, "ON", 2031)


# RRSP and TFSA default to the current tax year.
def test_savings_default_year():
    assert savings_accounts.rrsp_deduction_limit(100000, None, 0, 0, 0, 0)["limit_year"] == 2026
    assert savings_accounts.tfsa_contribution_room(2019, None, 20000, 0)["available_room"] == 31500


# On a temporary data folder: a draft year is listed as not available and
# refused; once final, two years can be compared.
def test_years_and_compare(tmp_path, monkeypatch):
    for kind in years.KINDS:
        shutil.copy(REAL_DATA / f"{kind}_2026.json", tmp_path)
        data = json.loads((REAL_DATA / f"{kind}_2026.json").read_text())
        data["tax_year"] = 2027
        if kind == "tax_credits":
            data["provinces"]["ON"]["bpa"] = 13261
        (tmp_path / f"{kind}_2027.json").write_text(json.dumps(data))
    (tmp_path / "year_status_2027.json").write_text(json.dumps({"tax_year": 2027, "draft": True, "items": {}}))
    monkeypatch.setattr(years, "DATA_DIR", tmp_path)

    listed = tax_years.available_years()
    assert listed["available_years"] == [2026] and listed["draft_years_not_available_yet"] == [2027]
    with pytest.raises(ValueError, match="draft"):
        tax_years.compare_years(90000, "ON", 2026, 2027)

    (tmp_path / "year_status_2027.json").write_text(json.dumps({"tax_year": 2027, "draft": False, "items": {}}))
    result = tax_years.compare_years(90000, "ON", 2026, 2027)
    assert result["change_in_bracket_tax"] == 0.0
    assert result["change_in_tax_after_credit"] == round(-(13261 - 12989) * 0.0505, 2)
    with pytest.raises(ValueError):
        tax_years.compare_years(90000, "ON", 2026, 2026)
