"""
These tests check ontario.py against the CRA T4127 Ontario formulas: the
surtax (V1), the Ontario tax reduction (S) and the Health Premium (V2). Each
expected value was worked out by hand from the stored 2026 figures. Run them
with pytest tests/test_ontario.py.
"""

from backend.common import get_parameters
from backend.ontario import ontario_additions, ontario_health_premium, ontario_surtax, ontario_tax_reduction

ONTARIO = get_parameters()["ontario"]


# No surtax below the first threshold; 20% between the thresholds; 20% plus
# 36% above the second threshold.
def test_surtax_levels():
    assert ontario_surtax(5000, ONTARIO["surtax"]) == 0.0
    assert ontario_surtax(6818, ONTARIO["surtax"]) == 200.0
    assert ontario_surtax(11347.83, ONTARIO["surtax"]) == 2510.62


# The reduction cancels a small tax completely, shrinks as tax grows, and is
# zero once tax reaches twice the basic amount (600).
def test_tax_reduction():
    assert ontario_tax_reduction(54.65, ONTARIO["tax_reduction"]) == 54.65
    assert ontario_tax_reduction(521.37, ONTARIO["tax_reduction"]) == 78.63
    assert ontario_tax_reduction(5000, ONTARIO["tax_reduction"]) == 0.0


# Health Premium bands: nothing up to 20,000, capped amounts in each band,
# and the $900 maximum at high incomes.
def test_health_premium_bands():
    bands = ONTARIO["health_premium"]
    assert ontario_health_premium(20000, bands) == 0.0
    assert ontario_health_premium(25000, bands) == 300.0
    assert ontario_health_premium(40000, bands) == 450.0
    assert ontario_health_premium(90000, bands) == 750.0
    assert ontario_health_premium(500000, bands) == 900.0


# The pieces combine in the order of the Ontario return.
def test_additions_combine():
    r = ontario_additions(11347.83, 150000, ONTARIO)
    assert r["ontario_tax"] == round(11347.83 + 2510.62 + 750, 2)
