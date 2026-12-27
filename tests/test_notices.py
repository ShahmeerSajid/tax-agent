"""
These tests check that changes a page only mentions in a sentence (upcoming
or mid-year changes) are passed on as notices and never become proposals.
Gemini is replaced by fake answers, so nothing goes online. Run them with
pytest tests/test_notices.py.
"""

import backend.Agents.ingestion_agent as agent
from backend.ingestion.extractor import ExtractedPage

SOURCE = {"id": "cra", "target": "brackets", "jurisdictions": [], "url": "https://www.canada.ca/x", "tax_year": 2026}


# A bracket page whose sentence announces a July change gives one notice and
# no change.
def test_bracket_notice_not_a_change(monkeypatch):
    note = "Ontario lowest rate drops to 5% on July 1, 2026."
    monkeypatch.setattr(agent, "extract_brackets", lambda text, codes: ExtractedPage(tax_year=2026, jurisdictions=[], announced_changes=[note]))
    changes, warnings, notices = agent.check_source(SOURCE, "page", {"jurisdictions": {}}, {})
    assert changes == [] and notices == [note]


# A value page whose sentence announces next year's rate gives one notice and
# no change.
def test_parameter_notice_not_a_change(monkeypatch):
    source = {"id": "ei", "target": "parameters", "fields": [], "file": "tax_parameters", "url": "u", "tax_year": 2026}
    monkeypatch.setattr(agent, "extract_parameters", lambda text, fields: ({}, ["EI rate will be 1.64 in 2027."]))
    changes, warnings, notices = agent.check_source(source, "page", {}, {"tax_parameters": {"tax_year": 2026}})
    assert changes == [] and notices == ["EI rate will be 1.64 in 2027."]
