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
    result = health_premium_result(70000, 2026)
    assert result["health_premium"] == 600.0
    assert result["band_used"]["over"] == 48000


# Inside the first band, below its cap: at $22,000 the premium is 6% of
# the $2,000 over $20,000, which is $120.
def test_inside_first_band():
    assert health_premium_result(22000, 2026)["health_premium"] == 120.0


# No premium at or below $20,000.
def test_no_premium_up_to_20000():
    result = health_premium_result(20000, 2026)
    assert result["health_premium"] == 0.0
    assert result["band_used"] is None


# The top band is capped at $900.
def test_top_band_cap():
    assert health_premium_result(500000, 2026)["health_premium"] == 900.0
