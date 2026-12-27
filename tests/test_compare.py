"""
These tests check compare.py and the bracket helpers in extractor.py without
calling Gemini or the internet. They build small fake "extracted pages" and
check that identical brackets produce no change, a changed rate produces one
change, a wrong page year or a missing jurisdiction produces a warning, and
broken brackets are rejected. Run them with pytest tests/test_compare.py.
"""

from backend.ingestion.compare import compare_brackets
from backend.ingestion.extractor import (
    ExtractedBracket,
    ExtractedJurisdiction,
    ExtractedPage,
    bracket_problems,
    to_rule_brackets,
)

SOURCE = {"id": "test", "url": "https://www.canada.ca/x", "tax_year": 2026, "jurisdictions": ["ON"]}
RULES = {"jurisdictions": {"ON": {"brackets": [{"up_to": 53891, "rate": 0.0505}, {"up_to": None, "rate": 0.0915}]}}}


# Builds a fake extracted page for Ontario with the given year and percents.
def page(year, first_rate=5.05, top_rate=9.15):
    brackets = [ExtractedBracket(up_to=53891, rate_percent=first_rate), ExtractedBracket(up_to=None, rate_percent=top_rate)]
    return ExtractedPage(tax_year=year, jurisdictions=[ExtractedJurisdiction(code="ON", brackets=brackets)])


# Percent from Gemini is converted to a decimal in Python.
def test_percent_converted():
    assert to_rule_brackets(page(2026).jurisdictions[0].brackets)[0]["rate"] == 0.0505


# Same brackets as stored: no change, no warning.
def test_no_change():
    assert compare_brackets(SOURCE, page(2026), RULES) == ([], [])


# A different rate produces exactly one change with old and new lists.
def test_rate_change_detected():
    changes, warnings = compare_brackets(SOURCE, page(2026, first_rate=5.0), RULES)
    assert len(changes) == 1 and not warnings
    assert changes[0]["new"][0]["rate"] == 0.05


# A page showing 2027 gives a warning and no change.
def test_wrong_year_warns():
    changes, warnings = compare_brackets(SOURCE, page(2027, first_rate=5.0), RULES)
    assert not changes and "2027" in warnings[0]


# A jurisdiction missing from the page gives a warning and keeps stored values.
def test_missing_jurisdiction_warns():
    empty = ExtractedPage(tax_year=2026, jurisdictions=[])
    changes, warnings = compare_brackets(SOURCE, empty, RULES)
    assert not changes and "not found" in warnings[0]


# Broken bracket lists are caught by the sanity checks.
def test_bracket_problems():
    assert bracket_problems([]) == ["no brackets found"]
    assert bracket_problems([{"up_to": 100, "rate": 0.1}, {"up_to": 50, "rate": 0.2}, {"up_to": None, "rate": 0.3}])
    assert bracket_problems([{"up_to": None, "rate": 1.5}])
