"""
Tests for the employer maximums that get_verified_tax_parameters returns for
CPP and EI. The expected 2026 EI figures are the ones the CRA publishes on its
EI premium rates page ($1,572.30 outside Quebec, $1,253.98 in Quebec), so the
test also checks that our rounding matches the CRA's. Run with:
python -m pytest -q tests/test_employer_maximums.py
"""

from backend.reference import verified_parameters


# The EI employer maximums for 2026 must match the CRA's published figures.
def test_ei_employer_maximums_2026():
    employer = verified_parameters("ei", 2026)["employer_maximums"]
    assert employer["ei_max_employer_premium_outside_quebec"] == 1572.30
    assert employer["ei_max_employer_premium_quebec"] == 1253.98


# The employer pays the same CPP and CPP2 maximums as the employee.
def test_cpp_employer_matches_employee():
    result = verified_parameters("cpp", 2026)
    cpp = result["parameters"]["cpp"]
    employer = result["employer_maximums"]
    assert employer["cpp_max_employer_contribution"] == cpp["employee_max"]
    assert employer["cpp2_max_employer_contribution"] == cpp["cpp2_employee_max"]


# Topics without an employer side (such as RRSP) have no employer maximums.
def test_no_employer_maximums_for_rrsp():
    assert "employer_maximums" not in verified_parameters("rrsp", 2026)


# Asking for all topics includes both the CPP and EI employer maximums.
def test_all_topics_include_employer_maximums():
    employer = verified_parameters("all", 2026)["employer_maximums"]
    assert len(employer) == 4
