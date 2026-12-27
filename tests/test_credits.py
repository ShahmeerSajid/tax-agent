"""
These tests check credits.py without calling Gemini. They cover the federal
basic personal amount phase-down, the rule that credits never push tax below
zero, provinces whose credit is skipped, and a full salary calculation for an
Ontario employee that was checked by hand against the CRA T4127 formulas. Run
them with pytest tests/test_credits.py.
"""

import pytest

from backend.credits import employment_income_tax, federal_bpa, load_credits, tax_after_basic_personal_credit


# The federal BPA is the maximum below the phase range, the minimum above it,
# and somewhere in between inside it.
def test_federal_bpa_phase_down():
    f = load_credits()["federal"]
    assert federal_bpa(100000, f) == 16452
    assert federal_bpa(300000, f) == 14829
    assert 14829 < federal_bpa(220000, f) < 16452


# A low income gets a credit larger than its tax; the tax must stop at zero.
def test_credit_cannot_make_tax_negative():
    r = tax_after_basic_personal_credit(10000, "BC")
    assert r["total_tax_after_basic_personal_credit"] == 0.0


# Newfoundland and Labrador now has a verified BPA (13,094), so it is applied.
def test_newfoundland_credit_applied():
    r = tax_after_basic_personal_credit(60000, "NL")
    assert not r["incomplete"] and r["provincial_bpa"] == 13094


# Quebec has no stored BPA, so the provincial credit is skipped and flagged.
def test_quebec_flagged_incomplete():
    r = tax_after_basic_personal_credit(60000, "QC")
    assert r["incomplete"] and r["provincial_bpa_credit"] == 0.0


# A known Ontario result for the BPA-only tool: 16,229.76 after the credit,
# plus the $750 Health Premium.
def test_ontario_85000():
    r = tax_after_basic_personal_credit(85000, "ON")
    assert r["total_tax_after_basic_personal_credit"] == 16979.76


# Salary of $90,000 in Ontario, checked by hand against the T4127 formulas:
# enhanced CPP deduction 711 + 416, credits on BPA, base CPP, EI and the
# Canada employment amount, no surtax (basic Ontario tax is below 5,818) and
# the $750 Health Premium.
def test_employee_ontario_90000():
    r = employment_income_tax(90000, "ON")
    assert r["contributions"]["enhanced_cpp_deduction"] == 1127.0
    assert r["taxable_income"] == 88873.0
    assert r["federal_credits"]["total_credit"] == 3163.37
    assert r["provincial_credits"]["total_credit"] == 890.39
    assert r["ontario"]["health_premium"] == 750.0
    assert r["total_income_tax"] == 17033.56
    assert r["take_home_pay"] == 67196.92
    assert r["contributions"]["cpp_total"] == 4646.45
    assert r["total_deductions"] == 22803.08


# Quebec salaries must be refused, not guessed.
def test_employee_quebec_refused():
    with pytest.raises(ValueError):
        employment_income_tax(50000, "QC")