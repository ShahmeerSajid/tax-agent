"""
These tests check proposals.py with temporary files, so the real data is never
touched. They cover saving a proposal, not saving the same change twice,
applying an approved proposal to a rules file, and refusing to apply a
proposal whose "old" value no longer matches the stored data (stale). Run them
with pytest tests/test_proposals.py.
"""

import json

from backend.ingestion.proposals import add_proposals, apply_proposal, load_proposals

OLD = [{"up_to": 53891, "rate": 0.0505}, {"up_to": None, "rate": 0.0915}]
NEW = [{"up_to": 55000, "rate": 0.0505}, {"up_to": None, "rate": 0.0915}]
CHANGE = {
    "source_id": "test",
    "source_url": "https://www.canada.ca/new.html",
    "tax_year": 2026,
    "target": "brackets",
    "jurisdiction": "ON",
    "old": OLD,
    "new": NEW,
}


# Writes a small rules file with the given Ontario brackets and returns its path.
def make_rules(tmp_path, brackets):
    path = tmp_path / "rules.json"
    path.write_text(json.dumps({"tax_year": 2026, "jurisdictions": {"ON": {"brackets": brackets, "source_url": "old"}}}))
    return path


# A change is saved once with status "new"; saving it again adds nothing.
def test_add_and_no_duplicates(tmp_path):
    path = tmp_path / "proposals.json"
    assert len(add_proposals([CHANGE], path)) == 1
    assert add_proposals([CHANGE], path) == []
    assert load_proposals(path)[0]["status"] == "new"


# Approving writes the new brackets and source link and marks it approved.
def test_apply_writes_rules(tmp_path):
    path = tmp_path / "proposals.json"
    rules = make_rules(tmp_path, OLD)
    proposal = add_proposals([CHANGE], path)[0]
    assert apply_proposal(proposal["id"], path, rules)
    stored = json.loads(rules.read_text())["jurisdictions"]["ON"]
    assert stored["brackets"] == NEW and stored["source_url"] == CHANGE["source_url"]
    assert load_proposals(path)[0]["status"] == "approved"


# If the stored data no longer equals "old", nothing is written (stale).
def test_stale_not_applied(tmp_path):
    path = tmp_path / "proposals.json"
    other = [{"up_to": 50000, "rate": 0.05}, {"up_to": None, "rate": 0.09}]
    rules = make_rules(tmp_path, other)
    proposal = add_proposals([CHANGE], path)[0]
    assert not apply_proposal(proposal["id"], path, rules)
    assert json.loads(rules.read_text())["jurisdictions"]["ON"]["brackets"] == other
    assert load_proposals(path)[0]["status"] == "stale"


# A proposal Agent 2 rejected can never be applied, even by mistake.
def test_rejected_cannot_be_applied(tmp_path):
    import pytest
    from backend.ingestion.proposals import set_status
    path = tmp_path / "proposals.json"
    rules = make_rules(tmp_path, OLD)
    proposal = add_proposals([CHANGE], path)[0]
    set_status(proposal["id"], "rejected", "test", path)
    with pytest.raises(ValueError):
        apply_proposal(proposal["id"], path, rules)
    assert json.loads(rules.read_text())["jurisdictions"]["ON"]["brackets"] == OLD


# Verification results passed as extra fields are stored on the proposal.
def test_status_stores_verification(tmp_path):
    from backend.ingestion.proposals import set_status
    path = tmp_path / "proposals.json"
    proposal = add_proposals([CHANGE], path)[0]
    set_status(proposal["id"], "verified", "ok", path, extra={"verification": {"checks": []}})
    stored = load_proposals(path)[0]
    assert stored["status"] == "verified" and stored["verification"] == {"checks": []}
