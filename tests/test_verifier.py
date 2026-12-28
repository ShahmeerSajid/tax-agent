"""
These tests check every rule of Agent 2 (backend/ingestion/verifier.py) on
pages written to look like the cleaned CRA and Revenu Quebec pages, without
going online or calling Gemini (the second read is passed in directly). They
cover a correct proposal, made-up numbers, numbers taken from another province,
swapped rates, a second read that disagrees or fails, a wrong page year, a
tampered source, a proposal that changes nothing, stale data, an unusually
large change (flagged, not rejected), a page with a list of province names
before the tables, and the Quebec page's wording. Run them with
pytest tests/test_verifier.py.
"""

import copy

from backend.ingestion.verifier import find_sections, numbers_on_line, verify_proposal

CRA_URL = "https://www.canada.ca/en/brackets.html"
QC_URL = "https://www.revenuquebec.ca/en/rates/"

SOURCES = [
    {"id": "cra", "url": CRA_URL, "tax_year": 2026, "target": "brackets", "jurisdictions": ["federal", "ON", "PE"]},
    {"id": "qc", "url": QC_URL, "tax_year": 2026, "target": "brackets", "jurisdictions": ["QC"]},
]

ON_BRACKETS = [
    {"up_to": 53891, "rate": 0.0505},
    {"up_to": 107785, "rate": 0.0915},
    {"up_to": 150000, "rate": 0.1116},
    {"up_to": 220000, "rate": 0.1216},
    {"up_to": None, "rate": 0.1316},
]
PE_BRACKETS = [
    {"up_to": 33928, "rate": 0.095},
    {"up_to": 65820, "rate": 0.1347},
    {"up_to": 106890, "rate": 0.166},
    {"up_to": 142520, "rate": 0.1762},
    {"up_to": 200000, "rate": 0.19},
    {"up_to": None, "rate": 0.2},
]
QC_BRACKETS = [
    {"up_to": 54345, "rate": 0.14},
    {"up_to": 108680, "rate": 0.19},
    {"up_to": 132245, "rate": 0.24},
    {"up_to": None, "rate": 0.2575},
]

CRA_PAGE = """Personal income tax
Current year tax rates and income brackets (2026)
Provincial or territorial rates for 2026
Ontario
Prince Edward Island
Federal rate for 2026
from | up to | is taxed at
$0 | $58,523 | 14%
$58,523.01 | $117,045 | 20.5%
Ontario
from | up to | is taxed at
$0 | $53,891 | 5.05%
$53,891.01 | $107,785 | 9.15%
$107,785.01 | $150,000 | 11.16%
$150,000.01 | $220,000 | 12.16%
$220,000.01 | | 13.16%
Prince Edward Island
from | up to | is taxed at
$0 | $33,928 | 9.5%
$33,928.01 | $65,820 | 13.47%
$65,820.01 | $106,890 | 16.6%
$106,890.01 | $142,520 | 17.62%
$142,520.01 | $200,000 | 19%
$200,000.01 | | 20%
Adjustments to income brackets"""

QC_PAGE = """Income Tax Rates
The income tax rates for the 2026 taxation year, determined on the basis of your taxable income, are
Taxable income | Rate
$54,345 or less | 14%
More than $54,345 but not more than $108,680 | 19%
More than $108,680 but not more than $132,245 | 24%
More than $132,245 | 25.75%"""

RULES = {
    "tax_year": 2026,
    "jurisdictions": {
        "federal": {"name": "Federal", "brackets": []},
        "ON": {"name": "Ontario", "brackets": []},
        "PE": {"name": "Prince Edward Island", "brackets": PE_BRACKETS},
        "QC": {"name": "Quebec", "brackets": []},
    },
}


# Builds rules where the given jurisdiction stores `stored`, plus a proposal
# from `old` to `new` for that jurisdiction and source.
def make_case(code, old, new, source="cra", stored=None):
    rules = copy.deepcopy(RULES)
    rules["jurisdictions"][code]["brackets"] = copy.deepcopy(old if stored is None else stored)
    url = CRA_URL if source == "cra" else QC_URL
    proposal = {
        "id": "test", "status": "new", "source_id": source, "source_url": url, "tax_year": 2026,
        "target": "brackets", "jurisdiction": code, "old": copy.deepcopy(old), "new": copy.deepcopy(new),
    }
    return proposal, rules


# Returns a copy of a bracket list with one rate replaced.
def with_rate(brackets, index, rate):
    changed = copy.deepcopy(brackets)
    changed[index]["rate"] = rate
    return changed


# Runs the verifier; by default the second read agrees with the proposal.
def run(proposal, rules, page=CRA_PAGE, second=True):
    second_read = (2026, copy.deepcopy(proposal["new"])) if second is True else second
    return verify_proposal(proposal, page, SOURCES, rules, second_read)


# Returns the names of the checks that did not pass.
def failed(outcome):
    return {c["name"] for c in outcome["checks"] if not c["passed"]}


# Numbers are read with commas, decimals and percent signs, and 20.50% equals 20.5%.
def test_numbers_on_line():
    amounts, percents = numbers_on_line("$58,523.01 | $117,045 | 20.50%")
    assert amounts == {58523.01, 117045.0} and percents == {20.5}
    assert numbers_on_line("More than $54,345 | 14 %")[1] == {14.0}


# The real fix from our test (ON first rate 6% back to 5.05%) is verified.
def test_correct_proposal_verified():
    proposal, rules = make_case("ON", with_rate(ON_BRACKETS, 0, 0.06), ON_BRACKETS)
    outcome = run(proposal, rules)
    assert outcome["status"] == "verified", failed(outcome)
    assert len(outcome["page_sha256"]) == 64


# A rate that is nowhere on the page is rejected.
def test_made_up_rate_rejected():
    proposal, rules = make_case("ON", ON_BRACKETS, with_rate(ON_BRACKETS, 0, 0.0512))
    outcome = run(proposal, rules)
    assert outcome["status"] == "rejected"
    assert {"numbers_on_page", "rows_in_section"} <= failed(outcome)


# A rate copied from Prince Edward Island's table (9.5%) is on the page but not
# in Ontario's section, so it is rejected.
def test_rate_from_other_province_rejected():
    proposal, rules = make_case("ON", ON_BRACKETS, with_rate(ON_BRACKETS, 0, 0.095))
    outcome = run(proposal, rules)
    assert outcome["status"] == "rejected"
    assert "rows_in_section" in failed(outcome) and "numbers_on_page" not in failed(outcome)


# Two Ontario rates swapped: every number exists, but not on the right lines.
def test_swapped_rates_rejected():
    swapped = with_rate(with_rate(ON_BRACKETS, 0, 0.0915), 1, 0.0505)
    proposal, rules = make_case("ON", ON_BRACKETS, swapped)
    outcome = run(proposal, rules)
    assert outcome["status"] == "rejected" and "rows_in_section" in failed(outcome)


# The second Gemini read disagrees, or fails: rejected.
def test_second_read_must_agree():
    proposal, rules = make_case("ON", with_rate(ON_BRACKETS, 0, 0.06), ON_BRACKETS)
    disagree = run(proposal, rules, second=(2026, with_rate(ON_BRACKETS, 0, 0.0506)))
    assert disagree["status"] == "rejected" and failed(disagree) == {"second_read_matches"}
    assert run(proposal, rules, second=None)["status"] == "rejected"
    wrong_year = run(proposal, rules, second=(2027, copy.deepcopy(ON_BRACKETS)))
    assert failed(wrong_year) == {"second_read_matches"}


# A page that no longer mentions the expected year is rejected.
def test_wrong_page_year_rejected():
    proposal, rules = make_case("ON", with_rate(ON_BRACKETS, 0, 0.06), ON_BRACKETS)
    outcome = run(proposal, rules, page=CRA_PAGE.replace("2026", "2027"))
    assert "page_year" in failed(outcome) and outcome["status"] == "rejected"


# A proposal whose address was changed after it was made is rejected.
def test_tampered_source_rejected():
    proposal, rules = make_case("ON", with_rate(ON_BRACKETS, 0, 0.06), ON_BRACKETS)
    proposal["source_url"] = "https://www.canada.ca/en/other.html"
    assert "source_in_allowlist" in failed(run(proposal, rules))


# A jurisdiction the source does not cover is rejected.
def test_jurisdiction_not_in_source_rejected():
    proposal, rules = make_case("QC", QC_BRACKETS, with_rate(QC_BRACKETS, 0, 0.15))
    assert "source_in_allowlist" in failed(run(proposal, rules))


# A proposal that changes nothing is rejected.
def test_no_op_rejected():
    proposal, rules = make_case("ON", ON_BRACKETS, ON_BRACKETS)
    assert "proposal_integrity" in failed(run(proposal, rules))


# If our stored data changed since the proposal was made, it is stale.
def test_stale_when_stored_changed():
    stored = with_rate(ON_BRACKETS, 0, 0.07)
    proposal, rules = make_case("ON", with_rate(ON_BRACKETS, 0, 0.06), ON_BRACKETS, stored=stored)
    assert run(proposal, rules)["status"] == "stale"


# A new bracket (PEI went from 5 to 6 brackets in 2026) is real but unusual:
# every hard check passes, so it is flagged for a closer look, not rejected.
def test_new_bracket_flagged():
    old = PE_BRACKETS[:4] + [{"up_to": None, "rate": 0.19}]
    proposal, rules = make_case("PE", old, PE_BRACKETS)
    outcome = run(proposal, rules)
    assert outcome["status"] == "flagged" and failed(outcome) == {"plausible_change"}


# A large rate jump is flagged when the page really shows it.
def test_large_rate_change_flagged():
    proposal, rules = make_case("ON", with_rate(ON_BRACKETS, 4, 0.09), ON_BRACKETS)
    outcome = run(proposal, rules)
    assert outcome["status"] == "flagged" and failed(outcome) == {"plausible_change"}


# The list of province names at the top of the page is skipped; the section
# holding the Ontario table is found.
def test_sections_skip_name_list():
    lines = CRA_PAGE.splitlines()
    names = {code: j["name"] for code, j in RULES["jurisdictions"].items()}
    sections = find_sections(lines, "ON", names, single_jurisdiction=False)
    assert any("$0 | $53,891 | 5.05%" in s for s in sections)
    assert not any("$0 | $33,928 | 9.5%" in s for s in sections)


# The Quebec page ("More than ... but not more than ...") is checked as a
# single section, including the top bracket line.
def test_quebec_page_verified():
    proposal, rules = make_case("QC", with_rate(QC_BRACKETS, 3, 0.26), QC_BRACKETS, source="qc")
    outcome = run(proposal, rules, page=QC_PAGE)
    assert outcome["status"] == "verified", failed(outcome)


# A Quebec top rate that is not on the page is rejected.
def test_quebec_made_up_top_rate_rejected():
    proposal, rules = make_case("QC", QC_BRACKETS, with_rate(QC_BRACKETS, 3, 0.26), source="qc")
    assert run(proposal, rules, page=QC_PAGE)["status"] == "rejected"


# Sections: a value is searched only between its section's start and end, so
# the same number elsewhere on the page (another year's table) does not count.
def test_section_lines_and_same_line():
    from backend.ingestion.verifier import check_value_same_line, section_lines
    page = [
        "Ontario", "V1", "Where T4 ≤ $5,940", "(ii) [2 × ($306 + Y)] – [T4 + V1]", "Quebec",
        "Table 8.2 Other rates and amounts for 2027", "Table 8.2 Other rates and amounts for 2027", "ON | 13,261 | 0.021",
        "Table 8.3 Something else",
        "Table 8.23 Other rates and amounts for 2026", "ON | 12,989 | 0.019",
    ]
    assert section_lines(page, "Ontario", "Quebec") == page[:4]
    assert section_lines(page, "Other rates and amounts for 2027") == page[5:8]
    proposal = {"key": "provinces.ON.bpa", "kind": "amount", "new": 13261}
    assert check_value_same_line(proposal, page, "ON", "Other rates and amounts for 2027").passed
    old = {"key": "provinces.ON.bpa", "kind": "amount", "new": 12989}
    assert not check_value_same_line(old, page, "ON", "Other rates and amounts for 2027").passed
    assert check_value_same_line({"key": "x", "kind": "amount", "new": 306}, page, "Y", "Ontario", "Quebec").passed
    assert not check_value_same_line({"key": "x", "kind": "amount", "new": 5940}, page, "", "Missing section").passed


# A decimal rate (written 0.0475 on the page) is stored as written.
def test_decimal_kind():
    from backend.ingestion.parameters import as_written, to_stored
    assert to_stored("decimal", 0.0475) == 0.0475 and as_written("decimal", 0.0475) == 0.0475
