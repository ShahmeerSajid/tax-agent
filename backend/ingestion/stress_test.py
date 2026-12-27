"""
This file is a live stress test for Agent 2 on the real pages. It downloads
each page in data/sources.yaml once and, for every jurisdiction on it, asks
Gemini for the independent second read (one call per jurisdiction, with that
jurisdiction's name in the prompt). It then builds test proposals in memory
and runs Agent 2's checks on each one:
- a correct fix (stored value wrong, page value proposed), which must be
  verified or flagged;
- five broken proposals, which must all be rejected: a made-up rate, a
  made-up limit, a rate taken from another province's table, two rates
  swapped, and a missing bracket.
Finally it prints a scoreboard with every case that did not behave as
expected and the checks that failed.

We need this because the unit tests use pages we wrote ourselves, while this
uses the real CRA and Revenu Quebec pages and the real Gemini, so it shows
whether Agent 2 finds every province's section and rejects realistic
mistakes. It never touches data/tax_rules_2026.json or data/proposals.json:
everything happens on copies in memory. It assumes the stored brackets match
the pages (the ingestion agent reported 0 changes). Run it with
python -m backend.ingestion.stress_test.
"""

import copy

from backend.common import get_rules
from backend.ingestion.extractor import second_read
from backend.ingestion.fetcher import fetch_all, load_sources
from backend.ingestion.verifier import verify_proposal

ACCEPTED = ("verified", "flagged")


# Asks Gemini for the second read of one jurisdiction, or None if it fails.
def safe_second_read(page_text, name):
    try:
        return second_read(page_text, name)
    except Exception as error:
        print(f"  second read failed for {name}: {error}")
        return None


# Returns a copy of a bracket list with one field of one bracket replaced.
def changed(brackets, index, field, value):
    result = copy.deepcopy(brackets)
    result[index][field] = value
    return result


# Builds the test cases for one jurisdiction from its real brackets and the
# rates used by the other jurisdictions on the same page. Each case is
# (name, old, new, expected) where expected is "accept" or "reject".
def build_cases(real, other_rates):
    cases = [("correct fix", changed(real, 0, "rate", round(real[0]["rate"] + 0.01, 6)), real, "accept")]
    cases.append(("made-up rate", real, changed(real, 0, "rate", round(real[0]["rate"] + 0.0007, 6)), "reject"))
    if real[0]["up_to"] is not None:
        cases.append(("made-up limit", real, changed(real, 0, "up_to", real[0]["up_to"] + 37), "reject"))
    own = {b["rate"] for b in real}
    foreign = sorted(r for r in other_rates if r not in own)
    if foreign:
        cases.append(("other province's rate", real, changed(real, 0, "rate", foreign[0]), "reject"))
    if len(real) >= 2 and real[0]["rate"] != real[1]["rate"]:
        swapped = changed(changed(real, 0, "rate", real[1]["rate"]), 1, "rate", real[0]["rate"])
        cases.append(("swapped rates", real, swapped, "reject"))
    if len(real) >= 3:
        cases.append(("missing bracket", real, real[:1] + real[2:], "reject"))
    return cases


# Runs Agent 2 on one test case, with a rules copy that stores `old`, and
# returns the outcome.
def run_case(code, source, page_text, rules, old, new, second, sources):
    rules_copy = copy.deepcopy(rules)
    rules_copy["jurisdictions"][code]["brackets"] = copy.deepcopy(old)
    proposal = {
        "id": "stress", "status": "new", "source_id": source["id"], "source_url": source["url"],
        "tax_year": source["tax_year"], "target": "brackets", "jurisdiction": code,
        "old": copy.deepcopy(old), "new": copy.deepcopy(new),
    }
    return verify_proposal(proposal, page_text, sources, rules_copy, second)


# Runs every case for every jurisdiction and prints the scoreboard.
def main():
    sources, _ = load_sources()
    rules = get_rules()
    pages, errors = fetch_all()
    for source_id, reason in errors.items():
        print(f"[{source_id}] could not fetch, skipped: {reason}")
    total = passed = 0
    problems = []
    for source in sources:
        page_text = pages.get(source["id"])
        if page_text is None:
            continue
        all_rates = {b["rate"] for code in source["jurisdictions"] for b in rules["jurisdictions"][code]["brackets"]}
        for code in source["jurisdictions"]:
            name = rules["jurisdictions"][code]["name"]
            real = rules["jurisdictions"][code]["brackets"]
            second = safe_second_read(page_text, name)
            if second is not None and second[1] != real:
                problems.append(f"{name}: the second read itself differs from our stored brackets")
            other_rates = all_rates - {b["rate"] for b in real}
            for case, old, new, expected in build_cases(real, other_rates):
                outcome = run_case(code, source, page_text, rules, old, new, second, sources)
                ok = (outcome["status"] in ACCEPTED) == (expected == "accept")
                total += 1
                passed += ok
                if not ok:
                    fails = [f"{c['name']} ({c['detail']})" for c in outcome["checks"] if not c["passed"]]
                    problems.append(f"{name} / {case}: expected {expected}, got {outcome['status']}; failed: {fails or 'none'}")
            print(f"{name}: done")
    print(f"\nScore: {passed}/{total} cases behaved as expected")
    for problem in problems:
        print(f"  - {problem}")


if __name__ == "__main__":
    main()
