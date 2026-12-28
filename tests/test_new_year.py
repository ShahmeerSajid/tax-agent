"""
These tests check the new-year system end to end on a temporary copy of the
data folder, so the real files are never touched: creating a draft year from
2026, the list of values to confirm, drafts never being used for answers,
confirmations of unchanged values, adding a value that a new year is missing
(the TFSA limit of the new year), confirming by hand, and finalizing only when
nothing is open. Run them with pytest tests/test_new_year.py.
"""

import copy
import json
import shutil
from pathlib import Path

import pytest

import backend.years as years
from backend.Agents.new_year import create_year
from backend.Agents.year_status import confirm_by_hand
from backend.common import get_rules
from backend.ingestion.compare import compare_brackets
from backend.ingestion.extractor import ExtractedBracket, ExtractedJurisdiction, ExtractedPage
from backend.ingestion.parameters import compare_parameters, load_data_files
from backend.ingestion.proposals import add_proposals, apply_proposal
from backend.ingestion.verifier import verify_parameter_proposal
from backend.ingestion.year_status import finalize, load_status, mark_confirmed, open_items

REAL_DATA = Path(__file__).parent.parent / "data"
LIMITS_URL = "https://www.canada.ca/en/limits.html"
LIMITS_SOURCE = {
    "id": "limits", "url": LIMITS_URL, "tax_year": 2027, "target": "parameters", "file": "tax_parameters",
    "fields": [{"key": "tfsa.annual_limit_by_year.2027", "label": "TFSA 2027", "kind": "amount", "same_line": "2027"}],
}
LIMITS_PAGE = """Year | TFSA dollar limit | ALDA dollar limit
2027 | $7,000 | $185,000
2026 | $7,000 | $180,000"""


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    for kind in years.KINDS:
        shutil.copy(REAL_DATA / f"{kind}_2026.json", tmp_path)
    shutil.copy(REAL_DATA / "sources.yaml", tmp_path)
    monkeypatch.setattr(years, "DATA_DIR", tmp_path)
    monkeypatch.delenv("DEFAULT_TAX_YEAR", raising=False)
    monkeypatch.delenv("RULES_SOURCE", raising=False)
    return tmp_path


# A draft is created from 2026 with every value listed in the right state.
def test_create_draft(data_dir):
    status = create_year(2027, 2026)
    for kind in years.KINDS:
        assert json.loads((data_dir / f"{kind}_2027.json").read_text())["tax_year"] == 2027
    items = status["items"]
    assert status["draft"] and items["tax_rules:ON"]["state"] == "unconfirmed"
    assert items["tax_parameters:cpp.ympe"]["state"] == "unconfirmed"
    assert items["tax_parameters:tfsa.annual_limit_by_year.2015"]["state"] == "carried"
    assert items["tax_parameters:tfsa.annual_limit_by_year.2027"]["state"] == "missing"
    assert items["tax_parameters:ontario.health_premium.0.cap"]["state"] == "unconfirmed"
    assert items["tax_credits:federal.bpa_max"]["state"] == "unconfirmed"


# Creating a year twice, or copying from a draft, is refused.
def test_create_refusals(data_dir):
    create_year(2027, 2026)
    with pytest.raises(ValueError, match="already has files"):
        create_year(2027, 2026)
    with pytest.raises(ValueError, match="still a draft"):
        create_year(2028, 2027)


# A draft is never the default and is refused for answers, but the agents can read it.
def test_draft_not_used(data_dir):
    create_year(2027, 2026)
    assert years.default_year() == 2026
    with pytest.raises(ValueError, match="draft"):
        get_rules(2027)
    assert get_rules(2027, allow_draft=True)["tax_year"] == 2027


# In a draft, unchanged brackets come back as confirmations; outside, nothing.
def test_bracket_confirmations(data_dir):
    create_year(2027, 2026)
    rules = get_rules(2027, allow_draft=True)
    brackets = [ExtractedBracket(up_to=b["up_to"], rate_percent=b["rate"] * 100) for b in rules["jurisdictions"]["ON"]["brackets"]]
    page = ExtractedPage(tax_year=2027, jurisdictions=[ExtractedJurisdiction(code="ON", brackets=brackets)])
    source = {"id": "cra", "url": "https://www.canada.ca/x", "tax_year": 2027, "jurisdictions": ["ON"]}
    changes, _ = compare_brackets(source, page, rules, confirm=True)
    assert len(changes) == 1 and changes[0]["confirm"]
    assert compare_brackets(source, page, rules) == ([], [])


# The missing new-year TFSA limit becomes a new entry (old None), and Agent 2
# verifies it from the 2027 row of the page.
def test_missing_value_added_and_verified(data_dir):
    create_year(2027, 2026)
    files = load_data_files(2027, allow_draft=True)
    changes, warnings = compare_parameters(LIMITS_SOURCE, {"tfsa.annual_limit_by_year.2027": 7000}, files)
    assert not warnings and changes[0]["old"] is None and changes[0]["new"] == 7000
    proposal = {**changes[0], "id": "t", "status": "new"}
    outcome = verify_parameter_proposal(proposal, LIMITS_PAGE, [LIMITS_SOURCE], files, {"tfsa.annual_limit_by_year.2027": 7000})
    assert outcome["status"] == "verified", [c for c in outcome["checks"] if not c["passed"]]


# Approving the new entry writes it into the draft and confirms the item.
def test_apply_new_entry_confirms_item(data_dir):
    create_year(2027, 2026)
    files = load_data_files(2027, allow_draft=True)
    changes, _ = compare_parameters(LIMITS_SOURCE, {"tfsa.annual_limit_by_year.2027": 7000}, files)
    proposals_path = data_dir / "proposals.json"
    added = add_proposals(changes, proposals_path)[0]
    assert apply_proposal(added["id"], proposals_path)
    stored = json.loads((data_dir / "tax_parameters_2027.json").read_text())
    assert stored["tfsa"]["annual_limit_by_year"]["2027"] == 7000
    assert load_status(2027)["items"]["tax_parameters:tfsa.annual_limit_by_year.2027"]["state"] == "confirmed"


# A confirmation can never be applied as a change.
def test_confirmation_not_applied(data_dir):
    create_year(2027, 2026)
    files = load_data_files(2027, allow_draft=True)
    changes, _ = compare_parameters({**LIMITS_SOURCE, "fields": [{"key": "cpp.ympe", "label": "x", "kind": "amount"}]},
                                    {"cpp.ympe": files["tax_parameters"]["cpp"]["ympe"]}, files, confirm=True)
    proposals_path = data_dir / "proposals.json"
    added = add_proposals(changes, proposals_path)[0]
    with pytest.raises(ValueError, match="confirmation"):
        apply_proposal(added["id"], proposals_path)


# Confirming by hand needs an official link and refuses a missing value.
def test_confirm_by_hand(data_dir):
    status = create_year(2027, 2026)
    with pytest.raises(ValueError, match="official"):
        confirm_by_hand(2027, status, "tax_parameters:capital_gains.inclusion_rate", "https://example.com/x")
    with pytest.raises(ValueError, match="no value yet"):
        confirm_by_hand(2027, status, "tax_parameters:tfsa.annual_limit_by_year.2027", "https://www.canada.ca/x")
    confirm_by_hand(2027, status, "tax_parameters:capital_gains.inclusion_rate", "https://www.canada.ca/x")
    assert load_status(2027)["items"]["tax_parameters:capital_gains.inclusion_rate"]["how"] == "confirmed by hand"


# Finalizing is refused while anything is open, then works and 2027 becomes
# the default year.
def test_finalize(data_dir):
    create_year(2027, 2026)
    reasons = finalize(2027)
    assert reasons and any("unconfirmed" in r for r in reasons) and any("missing" in r for r in reasons)
    files = load_data_files(2027, allow_draft=True)
    changes, _ = compare_parameters(LIMITS_SOURCE, {"tfsa.annual_limit_by_year.2027": 7000}, files)
    proposals_path = data_dir / "proposals.json"
    apply_proposal(add_proposals(changes, proposals_path)[0]["id"], proposals_path)
    for name in list(open_items(load_status(2027))):
        mark_confirmed(2027, name, "https://www.canada.ca/x", "test")
    assert finalize(2027) == []
    assert not years.is_draft(2027) and years.default_year() == 2027
    assert get_rules()["tax_year"] == 2027


# A rejected proposal is listed for attention with its reasons, until a later
# proposal for the same value replaces it.
def test_attention_items():
    from backend.ingestion.year_status import attention_items, failure_reasons
    rejected = {"tax_year": 2027, "target": "parameter", "file": "tax_credits", "key": "employment_credits.canada_employment_amount",
                "status": "rejected", "verification": {"checks": [{"name": "second_read_matches", "passed": False, "detail": "second read found 750, not 1540"}]}}
    items = attention_items(2027, [rejected])
    assert items == [rejected] and "750" in failure_reasons(rejected)[0]
    later = {**rejected, "status": "approved"}
    assert attention_items(2027, [rejected, later]) == []
    assert attention_items(2026, [rejected]) == []
