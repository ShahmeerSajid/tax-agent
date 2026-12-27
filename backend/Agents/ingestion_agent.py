"""
This file runs the ingestion agent (Agent 1) from start to end. For every page
in data/sources.yaml it fetches the clean text (fetcher.py), asks Gemini to
copy out the brackets (extractor.py), and compares them with our stored rules
(compare.py). It then prints, for each page, the changes it found (old value,
new value, source link) and any warnings (wrong year on the page, a
jurisdiction not found, brackets that look wrong).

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
from backend.ingestion.proposals import add_proposals


# Runs fetch, extract and compare for every source. Returns all changes and
# all warnings; a page that fails at any stage becomes a warning.
def run_ingestion():
    sources, _ = load_sources()
    pages, errors = fetch_all()
    rules = get_rules()
    changes = []
    warnings = [f"{source_id}: could not fetch ({reason})" for source_id, reason in errors.items()]
    for source in sources:
        text = pages.get(source["id"])
        if text is None or source["target"] != "brackets":
            continue
        try:
            extracted = extract_brackets(text, source["jurisdictions"])
        except Exception as error:
            warnings.append(f"{source['id']}: Gemini extraction failed ({error})")
            continue
        found, problems = compare_brackets(source, extracted, rules)
        changes.extend(found)
        warnings.extend(problems)
    return changes, warnings


# Formats a bracket list for printing, for example "58,523 @ 14% | top @ 33%".
def describe_brackets(brackets):
    parts = []
    for b in brackets:
        limit = "top" if b["up_to"] is None else f"{b['up_to']:,}"
        parts.append(f"{limit} @ {b['rate'] * 100:g}%")
    return " | ".join(parts)


# Command-line entry: runs the agent, saves each new change as a proposal
# (status "new"), and prints the changes and warnings.
def main():
    changes, warnings = run_ingestion()
    added = add_proposals(changes)
    print(f"\nChanges found: {len(changes)} (new proposals saved: {len(added)})")
    for change in added:
        print(f"\n[{change['id']}] {change['jurisdiction']} {change['target']} ({change['source_id']})")
        print(f"  old: {describe_brackets(change['old'])}")
        print(f"  new: {describe_brackets(change['new'])}")
        print(f"  source: {change['source_url']}")
    print(f"\nWarnings: {len(warnings)}")
    for warning in warnings:
        print(f"  - {warning}")
    if added:
        print("\nNext: Agent 2 verifies them, then review with python -m backend.Agents.review")


if __name__ == "__main__":
    main()
