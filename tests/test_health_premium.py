"""
Tests for the Ontario Health Premium tool logic (health_premium_result). The
expected values follow the stored 2026 bands from the CRA's T4127: $0 up to
$20,000, then base plus rate times the amount over the band start, capped at
the band's maximum. Run with: python -m pytest -q tests/test_health_premium.py
"""

from backend.ontario import health_premium_result


# At $70,000 the 48,000 to 72,000 band applies: 450 + 25% of 22,000 is more
# than the cap, so the premium is the cap, $600 (the AI once wrote $555).
def test_70000_is_capped_at_600():
    result = health_premium_result(70000, False, 2026)
    assert result["health_premium"] == 600.0
    assert result["band_used"]["over"] == 48000


# Inside the first band, below its cap: at $22,000 the premium is 6% of
# the $2,000 over $20,000, which is $120.
def test_inside_first_band():
    assert health_premium_result(22000, False, 2026)["health_premium"] == 120.0


# No premium at or below $20,000.
def test_no_premium_up_to_20000():
    result = health_premium_result(20000, False, 2026)
    assert result["health_premium"] == 0.0
    assert result["band_used"] is None


# The top band is capped at $900.
def test_top_band_cap():
    assert health_premium_result(500000, False, 2026)["health_premium"] == 900.0


# A salary of $48,200 has taxable income $47,753 after the enhanced CPP
# deduction, which is below $48,000, so the premium is $450, not the $500 a
# taxable income of $48,200 would give.
def test_salary_uses_taxable_income():
    salary = health_premium_result(48200, True, 2026)
    assert salary["taxable_income"] == 47753.0
    assert salary["health_premium"] == 450.0
    assert health_premium_result(48200, False, 2026)["health_premium"] == 500.0
