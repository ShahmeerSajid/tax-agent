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

We need one command that does the whole check because you run it whenever you
want, instead of on a schedule. It never changes the tax data: each change is
saved as a proposal in data/proposals.json (status "new"), which Agent 2
verifies and you approve with the review command (backend/Agents/review.py).
A change that is already waiting is not saved twice. A page that fails
to load or extract is reported and skipped, and the other pages still run.
Run it with python -m backend.Agents.ingestion_agent.
"""

from backend.common import get_rules
from backend.ingestion.compare import compare_brackets
from backend.ingestion.extractor import extract_brackets
from backend.ingestion.fetcher import fetch_all, load_sources
from backend.ingestion.parameters import compare_parameters, extract_parameters, load_data_files
from backend.ingestion.proposals import add_proposals, subject


# Reads one page with Gemini and compares the result with our data, using
# the bracket or the parameter path depending on the source's target.
# Returns (changes, warnings, notices); notices are upcoming or mid-year
# changes the page only mentions, which you should read yourself.
def check_source(source, text, rules, data_files):
    if source["target"] == "brackets":
        extracted = extract_brackets(text, source["jurisdictions"])
        changes, warnings = compare_brackets(source, extracted, rules)
        return changes, warnings, list(extracted.announced_changes)
    if source["target"] == "parameters":
        values, notices = extract_parameters(text, source["fields"])
        changes, warnings = compare_parameters(source, values, data_files)
        return changes, warnings, notices
    return [], [f"{source['id']}: unknown target '{source['target']}'"], []


# Runs fetch, extract and compare for every source. Returns all changes, all
# warnings and all notices; a page that fails at any stage becomes a warning.
def run_ingestion():
    sources, _ = load_sources()
    pages, errors = fetch_all()
    rules = get_rules()
    data_files = load_data_files()
    changes, notices = [], []
    warnings = [f"{source_id}: could not fetch ({reason})" for source_id, reason in errors.items()]
    for source in sources:
        text = pages.get(source["id"])
        if text is None:
            continue
        try:
            found, problems, mentioned = check_source(source, text, rules, data_files)
        except Exception as error:
            warnings.append(f"{source['id']}: Gemini extraction failed ({error})")
            continue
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
# as a percent, or an amount with thousands separators.
def describe_value(proposal, value):
    if proposal["target"] == "brackets":
        return describe_brackets(value)
    if proposal.get("kind") == "percent":
        return f"{value * 100:g}%"
    return f"{value:,}"


# Command-line entry: runs the agent, saves each new change as a proposal
# (status "new"), and prints the changes and warnings.
def main():
    changes, warnings, notices = run_ingestion()
    added = add_proposals(changes)
    print(f"\nChanges found: {len(changes)} (new proposals saved: {len(added)})")
    for change in added:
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
