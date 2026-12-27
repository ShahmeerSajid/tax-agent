"""
This file runs the verification agent (Agent 2). It takes every proposal with
status "new" from data/proposals.json, downloads a fresh copy of each source
page (once per page, with the same safety rules as Agent 1), asks Gemini for
a second, independent read (of the proposal's jurisdiction for brackets, or of
all the page's fields for single values), and runs all the checks in
backend/ingestion/verifier.py. Each proposal is then marked
"verified", "flagged" (unusual but possibly real), "rejected" or "stale", and
the result of every check, the time and a fingerprint of the page are stored
on the proposal so the decision can be audited later.

We need this because Agent 1 relies on one Gemini read, which can be wrong.
Agent 2 checks that read against the page itself with plain text search, a
second read and sanity rules, so a made-up or misplaced number is rejected
before you ever see it. If a page cannot be downloaded, its proposals stay
"new" and are tried again next time; nothing is guessed. Run it with
python -m backend.Agents.verification_agent, after the ingestion agent and
before the review command.
"""

import time
from datetime import datetime, timezone

import httpx

from backend.common import get_rules
from backend.ingestion.extractor import second_read
from backend.ingestion.fetcher import TIMEOUT_SECONDS, fetch_source_text, load_sources
from backend.ingestion.parameters import load_data_files, second_read_parameters
from backend.ingestion.proposals import load_proposals, set_status, subject
from backend.ingestion.verifier import verify_parameter_proposal, verify_proposal


# Downloads a fresh copy of every page that has new proposals, waiting
# between pages. Returns (source id -> page text, source id -> error).
def fetch_pages(source_ids, sources, settings):
    pages, errors = {}, {}
    by_id = {s["id"]: s for s in sources}
    with httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=True) as client:
        for index, source_id in enumerate(sorted(source_ids)):
            if source_id not in by_id:
                errors[source_id] = "source is not in sources.yaml"
                continue
            if index:
                time.sleep(settings["seconds_between_requests"])
            try:
                pages[source_id] = fetch_source_text(by_id[source_id], settings, client)
            except (ValueError, httpx.HTTPError) as error:
                errors[source_id] = str(error)
    return pages, errors


# Asks Gemini for the independent second read, returning None if the call
# fails so the check fails instead of the whole run.
def safe_second_read(page_text, name):
    try:
        return second_read(page_text, name)
    except Exception:
        return None


# Asks Gemini for the independent second read of every field of one source
# (one call per page), returning None if the call fails.
def safe_second_read_parameters(page_text, fields):
    try:
        return second_read_parameters(page_text, fields)
    except Exception:
        return None


# Runs the right set of checks for one proposal: bracket checks with a
# second read of its jurisdiction, or value checks with the page's second
# read of all its fields (cached so each page is read once).
def verify_one(proposal, page_text, sources, rules, data_files, cache):
    if proposal["target"] == "brackets":
        name = rules["jurisdictions"][proposal["jurisdiction"]]["name"]
        return verify_proposal(proposal, page_text, sources, rules, safe_second_read(page_text, name))
    source_id = proposal["source_id"]
    if source_id not in cache:
        source = next((s for s in sources if s["id"] == source_id), {})
        cache[source_id] = safe_second_read_parameters(page_text, source.get("fields", []))
    return verify_parameter_proposal(proposal, page_text, sources, data_files, cache[source_id])


# Verifies every "new" proposal and stores the outcome on it. Returns a list
# of (proposal, outcome) pairs and a list of pages that could not be fetched.
def run_verification():
    sources, settings = load_sources()
    rules = get_rules()
    data_files = load_data_files()
    cache = {}
    pending = [p for p in load_proposals() if p["status"] == "new"]
    pages, errors = fetch_pages({p["source_id"] for p in pending}, sources, settings)
    results = []
    for proposal in pending:
        page_text = pages.get(proposal["source_id"])
        if page_text is None:
            continue
        outcome = verify_one(proposal, page_text, sources, rules, data_files, cache)
        failed = [c["name"] for c in outcome["checks"] if not c["passed"]]
        note = "All checks passed." if not failed else "Failed: " + ", ".join(failed)
        verification = {**outcome, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        set_status(proposal["id"], outcome["status"], note, extra={"verification": verification})
        results.append((proposal, outcome))
    return results, errors


# Command-line entry: verifies new proposals and prints each outcome with the
# details of any check that did not pass.
def main():
    results, errors = run_verification()
    if not results and not errors:
        print("No new proposals to verify.")
    for proposal, outcome in results:
        print(f"\n[{proposal['id']}] {subject(proposal)} {proposal['target']}: {outcome['status'].upper()}")
        for check in outcome["checks"]:
            mark = "ok  " if check["passed"] else ("FAIL" if check["severity"] == "hard" else "WARN")
            print(f"  {mark} {check['name']}: {check['detail']}")
    for source_id, reason in errors.items():
        print(f"\n[{source_id}] could not fetch, proposals stay 'new' for next time: {reason}")
    if any(o["status"] in ("verified", "flagged") for _, o in results):
        print("\nNext: python -m backend.Agents.review")


if __name__ == "__main__":
    main()
