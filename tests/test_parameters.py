"""
These tests check the single-value ("parameters") side of the agents without
going online or calling Gemini: reading and writing a value by its key,
converting rates between the page (5.95) and our data (0.0595), turning
differences into changes, every Agent 2 check on pages written like the CRA
CPP and limits tables (one row per year), and applying an approved value to a
temporary data file. Run them with pytest tests/test_parameters.py.
"""

import copy
import json

import pytest

from backend.ingestion.parameters import as_written, compare_parameters, get_by_key, set_by_key, to_stored
from backend.ingestion.proposals import add_proposals, apply_proposal, load_proposals
from backend.ingestion.verifier import line_has_text, verify_parameter_proposal

CPP_URL = "https://www.canada.ca/en/cpp.html"
LIMITS_URL = "https://www.canada.ca/en/limits.html"

SOURCES = [
    {
        "id": "cpp", "url": CPP_URL, "tax_year": 2026, "target": "parameters", "file": "tax_parameters",
        "fields": [
            {"key": "cpp.ympe", "label": "2026 YMPE", "kind": "amount"},
            {"key": "cpp.employee_rate", "label": "2026 rate", "kind": "percent"},
            {"key": "cpp.employee_max", "label": "2026 max", "kind": "amount"},
        ],
    },
    {
        "id": "limits", "url": LIMITS_URL, "tax_year": 2026, "target": "parameters", "file": "tax_parameters",
        "fields": [
            {"key": "tfsa.annual_limit_by_year.2026", "label": "TFSA 2026", "kind": "amount", "same_line": "2026"},
            {"key": "rrsp.dollar_limit_by_year.2027", "label": "RRSP 2027", "kind": "amount", "same_line": "2027"},
        ],
    },
]

CPP_PAGE = """CPP contribution rates, maximums and exemptions
Year | Maximum annual pensionable earnings | Basic exemption amount | Maximum contributory earnings | Employee and employer contribution rate (%) | Maximum annual employee and employer contribution | Maximum annual self-employed contribution
2026 | $74,600 | $3,500 | $71,100 | 5.95 | $4,230.45 | $8,460.90
2025 | $71,300 | $3,500 | $67,800 | 5.95 | $4,034.10 | $8,068.20"""

LIMITS_PAGE = """MP, DB, RRSP, DPSP, ALDA, TFSA limits, YMPE and the YAMPE
Year | MP limit | DB limit | RRSP dollar limit | DPSP limit | YMPE | YAMPE
2027 | | | $35,390 | | |
2026 | $35,390 | $3,932.22 | $33,810 | $17,695 | $74,600 | $85,000
Year | TFSA dollar limit | ALDA dollar limit
2026 | $7,000 | $180,000
2025 | $7,000 | $175,000"""

DATA = {
    "tax_year": 2026,
    "cpp": {"ympe": 74600, "employee_rate": 0.0595, "employee_max": 4230.45, "source_urls": [CPP_URL]},
    "tfsa": {"annual_limit_by_year": {"2025": 7000, "2026": 7000}},
    "rrsp": {"dollar_limit_by_year": {"2026": 33810, "2027": 35390}},
}


# Builds a proposal for one key and a data copy where `old` is stored there.
def make_case(source_id, key, kind, old, new, stored=None):
    data = copy.deepcopy(DATA)
    set_by_key(data, key, old if stored is None else stored)
    source = next(s for s in SOURCES if s["id"] == source_id)
    proposal = {
        "id": "t", "status": "new", "source_id": source_id, "source_url": source["url"], "tax_year": 2026,
        "target": "parameter", "file": "tax_parameters", "key": key, "kind": kind, "old": old, "new": new,
    }
    return proposal, {"tax_parameters": data}


# Runs Agent 2; by default the second read agrees (number as written on the page).
def run(proposal, files, page, second=True):
    if second is True:
        second = {proposal["key"]: as_written(proposal["kind"], proposal["new"])}
    return verify_parameter_proposal(proposal, page, SOURCES, files, second)


# Returns the names of the checks that did not pass.
def failed(outcome):
    return {c["name"] for c in outcome["checks"] if not c["passed"]}


# Values are read and written by dotted keys; a missing key is never created.
def test_get_and_set_by_key():
    data = copy.deepcopy(DATA)
    assert get_by_key(data, "rrsp.dollar_limit_by_year.2027") == 35390
    set_by_key(data, "cpp.ympe", 75000)
    assert data["cpp"]["ympe"] == 75000
    with pytest.raises(KeyError):
        set_by_key(data, "cpp.not_a_field", 1)


# Rates convert between the page (5.95) and our data (0.0595); whole amounts stay whole.
def test_conversions():
    assert to_stored("percent", 5.95) == 0.0595 and as_written("percent", 0.0595) == 5.95
    assert to_stored("amount", 74600.0) == 74600 and isinstance(to_stored("amount", 74600.0), int)
    assert to_stored("amount", 8460.9) == 8460.9


# A different value becomes one change; an equal value, none.
def test_compare_change_and_no_change():
    source = SOURCES[0]
    changes, warnings = compare_parameters(source, {"cpp.ympe": 75000, "cpp.employee_rate": 5.95, "cpp.employee_max": 4230.45}, {"tax_parameters": DATA})
    assert [c["key"] for c in changes] == ["cpp.ympe"] and not warnings
    assert changes[0]["old"] == 74600 and changes[0]["new"] == 75000


# Missing, impossible and unknown values become warnings, never changes.
def test_compare_warnings():
    source = copy.deepcopy(SOURCES[0])
    source["fields"].append({"key": "cpp.missing_key", "label": "x", "kind": "amount"})
    extracted = {"cpp.ympe": 74600, "cpp.employee_rate": 150, "cpp.missing_key": 5}
    changes, warnings = compare_parameters(source, extracted, {"tax_parameters": DATA})
    assert not changes and len(warnings) == 3


# A correct fix (stored value wrong, page value proposed) is verified.
def test_correct_value_verified():
    proposal, files = make_case("cpp", "cpp.ympe", "amount", 74000, 74600)
    outcome = run(proposal, files, CPP_PAGE)
    assert outcome["status"] == "verified", failed(outcome)


# A rate written without a % sign on the page ("5.95") is still found.
def test_percent_without_sign_verified():
    proposal, files = make_case("cpp", "cpp.employee_rate", "percent", 0.059, 0.0595)
    assert run(proposal, files, CPP_PAGE)["status"] == "verified"


# A value that is not on the page is rejected.
def test_made_up_value_rejected():
    proposal, files = make_case("cpp", "cpp.ympe", "amount", 74600, 74700)
    outcome = run(proposal, files, CPP_PAGE)
    assert outcome["status"] == "rejected" and "numbers_on_page" in failed(outcome)


# Last year's value (from the 2025 row) is on the page but not in the 2026 row.
def test_value_from_wrong_year_rejected():
    proposal, files = make_case("cpp", "cpp.ympe", "amount", 74600, 71300)
    outcome = run(proposal, files, CPP_PAGE)
    assert outcome["status"] == "rejected" and "rows_in_section" in failed(outcome)
    assert "numbers_on_page" not in failed(outcome)


# The MP limit (35,390) sits in the 2026 row too; proposing it as the 2026
# TFSA limit fails because that row of the TFSA table does not have it, and
# the second read disagrees.
def test_neighbouring_column_rejected():
    proposal, files = make_case("limits", "tfsa.annual_limit_by_year.2026", "amount", 7000, 35390)
    outcome = run(proposal, files, LIMITS_PAGE, second={"tfsa.annual_limit_by_year.2026": 7000})
    assert outcome["status"] == "rejected" and "second_read_matches" in failed(outcome)


# The 2027 RRSP limit is checked against the 2027 row, not 2026.
def test_same_line_override():
    proposal, files = make_case("limits", "rrsp.dollar_limit_by_year.2027", "amount", 35000, 35390)
    assert run(proposal, files, LIMITS_PAGE)["status"] == "verified"


# A second read that disagrees, misses the value or fails: rejected.
def test_second_read_must_agree():
    proposal, files = make_case("cpp", "cpp.ympe", "amount", 74000, 74600)
    assert failed(run(proposal, files, CPP_PAGE, second={"cpp.ympe": 74500})) == {"second_read_matches"}
    assert run(proposal, files, CPP_PAGE, second={})["status"] == "rejected"
    assert run(proposal, files, CPP_PAGE, second=None)["status"] == "rejected"


# A tampered address or a key the source does not list is rejected.
def test_tampered_source_rejected():
    proposal, files = make_case("cpp", "cpp.ympe", "amount", 74000, 74600)
    proposal["source_url"] = "https://www.canada.ca/other.html"
    assert "source_in_allowlist" in failed(run(proposal, files, CPP_PAGE))
    proposal, files = make_case("cpp", "tfsa.annual_limit_by_year.2026", "amount", 6000, 7000)
    assert "source_in_allowlist" in failed(run(proposal, files, CPP_PAGE))


# If our stored value changed since the proposal was made, it is stale.
def test_stale():
    proposal, files = make_case("cpp", "cpp.ympe", "amount", 74000, 74600, stored=73000)
    assert run(proposal, files, CPP_PAGE)["status"] == "stale"


# A big jump that the page really shows is flagged, not rejected.
def test_large_change_flagged():
    proposal, files = make_case("cpp", "cpp.ympe", "amount", 50000, 74600)
    outcome = run(proposal, files, CPP_PAGE)
    assert outcome["status"] == "flagged" and failed(outcome) == {"plausible_change"}


# "2026" must match as a whole number, not inside other numbers.
def test_line_has_text():
    assert line_has_text("2026 | $74,600", "2026")
    assert not line_has_text("$2,026 | $5", "2026") and not line_has_text("20265", "2026")


# An approved value is written to the data file at its key, the source link is
# added to that section, and the proposal is marked approved.
def test_apply_parameter(tmp_path):
    data_path = tmp_path / "params.json"
    data_path.write_text(json.dumps({**DATA, "cpp": {**DATA["cpp"], "ympe": 74000, "source_urls": []}}))
    proposals = tmp_path / "proposals.json"
    proposal, _ = make_case("cpp", "cpp.ympe", "amount", 74000, 74600)
    proposal = {k: v for k, v in proposal.items() if k not in ("id", "status")}
    added = add_proposals([proposal], proposals)[0]
    assert apply_proposal(added["id"], proposals, data_paths={"tax_parameters": data_path})
    stored = json.loads(data_path.read_text())["cpp"]
    assert stored["ympe"] == 74600 and stored["source_urls"] == [CPP_URL]
    assert load_proposals(proposals)[0]["status"] == "approved"


# If the stored value changed before approval, nothing is written (stale).
def test_apply_parameter_stale(tmp_path):
    data_path = tmp_path / "params.json"
    data_path.write_text(json.dumps({**DATA, "cpp": {**DATA["cpp"], "ympe": 73000}}))
    proposals = tmp_path / "proposals.json"
    proposal, _ = make_case("cpp", "cpp.ympe", "amount", 74000, 74600)
    proposal = {k: v for k, v in proposal.items() if k not in ("id", "status")}
    added = add_proposals([proposal], proposals)[0]
    assert not apply_proposal(added["id"], proposals, data_paths={"tax_parameters": data_path})
    assert json.loads(data_path.read_text())["cpp"]["ympe"] == 73000
