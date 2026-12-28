"""
This file runs the ingestion agent (Agent 1) from start to end. For every page
in data/sources.yaml it fetches the clean text (fetcher.py), asks Gemini to
copy out the brackets (extractor.py) or the single values listed for that page
(parameters.py), and compares them with our stored data (compare.py,
parameters.py). It then prints, for each page, the changes it found (old value,
new value, source link), any warnings (wrong year on the page, a
jurisdiction not found, brackets that look wrong) and any notices: upcoming
or mid-year changes a page only mentions in a sentence, which you should read
yourself because they are never turned into proposals.

For a draft year (made with the new_year command) it also sends every
unchanged value that is still unconfirmed to Agent 2 as a "confirmation", so
copied values get checked against the new year's pages too.

We need one command that does the whole check because you run it whenever you
want, instead of on a schedule. It never changes the tax data: each change is
saved as a proposal in data/proposals.json (status "new"), which Agent 2
verifies and you approve with the review command (backend/Agents/review.py).
A change that is already waiting is not saved twice. A page that fails
to load or extract is reported and skipped, and the other pages still run.
Run it with python -m backend.Agents.ingestion_agent (default year) or
python -m backend.Agents.ingestion_agent --year 2027.
"""

import sys

from backend.ingestion.compare import compare_brackets
from backend.ingestion.extractor import extract_brackets
from backend.ingestion.fetcher import fetch_all, load_sources
from backend.ingestion.parameters import compare_parameters, data_for_year, extract_parameters
from backend.ingestion.proposals import add_proposals, subject
from backend.ingestion.year_status import UNCONFIRMED, item_id, load_status
from backend.years import is_draft, year_from_args


# Reads one page with Gemini and compares the result with our data, using
# the bracket or the parameter path depending on the source's target.
# Returns (changes, warnings, notices); notices are upcoming or mid-year
# changes the page only mentions, which you should read yourself. With
# confirm=True (a draft year), unchanged values come back as confirmations.
def check_source(source, text, rules, data_files, confirm=False):
    if source["target"] == "brackets":
        extracted = extract_brackets(text, source["jurisdictions"])
        changes, warnings = compare_brackets(source, extracted, rules, confirm)
        return changes, warnings, list(extracted.announced_changes)
    if source["target"] == "parameters":
        values, notices = extract_parameters(text, source["fields"])
        changes, warnings = compare_parameters(source, values, data_files, confirm)
        return changes, warnings, notices
    return [], [f"{source['id']}: unknown target '{source['target']}'"], []


# Returns True if a confirmation is still useful: the value is listed as
# unconfirmed in the draft year's status file.
def needs_confirmation(change):
    status = load_status(change["tax_year"])
    if status is None:
        return False
    return status["items"].get(item_id(change), {}).get("state") == UNCONFIRMED


# Runs fetch, extract and compare for every source of one tax year (the
# default year when none is given), against that year's data files. A
# parameters source with no fields yet (being set up) is fetched but skipped. Returns all changes, all warnings and all notices; a
# page that fails at any stage, or a year with no data files, becomes a warning.
def run_ingestion(year=None):
    sources, _ = load_sources(year)
    pages, errors = fetch_all(year)
    years = {}
    changes, notices = [], []
    warnings = [f"{source_id}: could not fetch ({reason})" for source_id, reason in errors.items()]
    for source in sources:
        text = pages.get(source["id"])
        if text is None or (source["target"] == "parameters" and not source.get("fields")):
            continue
        try:
            rules, data_files = data_for_year(source["tax_year"], years)
        except ValueError as error:
            warnings.append(f"{source['id']}: {error}")
            continue
        draft = is_draft(source["tax_year"])
        try:
            found, problems, mentioned = check_source(source, text, rules, data_files, confirm=draft)
        except Exception as error:
            warnings.append(f"{source['id']}: Gemini extraction failed ({error})")
            continue
        if draft:
            found = [c for c in found if not c.get("confirm") or needs_confirmation(c)]
        changes.extend(found)
        warnings.extend(problems)
        notices.extend(f"{source['id']}: {note} ({source['url']})" for note in mentioned)
    return changes, warnings, notices


# Formats a bracket list for printing, for example "58,523 @ 14% | top @ 33%".
def describe_brackets(brackets):
    parts = []
    for b in brackets:
        limit = "top" if b["up_to"] is None else f"{b['up_to']:,}"
        parts.append(f"{limit} @ {b['rate'] * 100:g}%")
    return " | ".join(parts)


# Formats a proposal's old or new value for printing: a bracket list, a rate
# as a percent, an amount with thousands separators, or "(none)" for a value
# that does not exist yet.
def describe_value(proposal, value):
    if value is None:
        return "(none)"
    if proposal["target"] == "brackets":
        return describe_brackets(value)
    if proposal.get("kind") == "percent":
        return f"{value * 100:g}%"
    return f"{value:,}"


# Command-line entry: runs the agent for the year given with --year (or the
# default year), saves each new change as a proposal (status "new"), and
# prints the changes, warnings and notices. For a draft year it also saves
# confirmations of unchanged values (counted, not listed).
def main():
    year = year_from_args(sys.argv)
    changes, warnings, notices = run_ingestion(year)
    added = add_proposals(changes)
    confirmations = [c for c in added if c.get("confirm")]
    real = [c for c in added if not c.get("confirm")]
    print(f"\nChanges found: {len(changes) - len([c for c in changes if c.get('confirm')])} (new proposals saved: {len(real)})")
    if confirmations:
        print(f"Unchanged values sent to Agent 2 for confirmation (draft year): {len(confirmations)}")
    for change in real:
        print(f"\n[{change['id']}] {subject(change)} {change['target']} ({change['source_id']})")
        print(f"  old: {describe_value(change, change['old'])}")
        print(f"  new: {describe_value(change, change['new'])}")
        print(f"  source: {change['source_url']}")
    print(f"\nWarnings: {len(warnings)}")
    for warning in warnings:
        print(f"  - {warning}")
    print(f"\nNotices (changes the pages only mention; read the page yourself, nothing was proposed): {len(notices)}")
    for notice in notices:
        print(f"  - {notice}")
    if added:
        print("\nNext: Agent 2 verifies them, then review with python -m backend.Agents.review")


if __name__ == "__main__":
    main()