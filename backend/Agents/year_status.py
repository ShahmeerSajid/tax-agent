"""
This file is the year_status command: it shows how far a draft tax year is,
lets you confirm a value by hand, and finalizes the year. With only a year it
prints a summary (how many values are confirmed, carried, unconfirmed and
missing) and lists every open value grouped by file, so you know exactly what
still needs a source. With --confirm ITEM --source URL you confirm one value
yourself: you checked the value now stored in the draft against that official
page (the link must be on an allowed government domain). With --finalize the
year becomes real, but only if nothing is open and the files pass their checks;
otherwise it prints what blocks it. Open values whose latest proposal Agent 2
rejected are listed first under "Needs your attention", with the reason and
the page to check.

We need this because the agents only watch some pages. Values without a
watched page (for example the capital gains inclusion rate) must still be
confirmed for the new year, either by adding a page to sources.yaml or by a
person, and the year must never go live with a value that nobody checked.
Examples:
python -m backend.Agents.year_status 2027
python -m backend.Agents.year_status 2027 --confirm tax_parameters:cpp.basic_exemption --source https://www.canada.ca/...
python -m backend.Agents.year_status 2027 --finalize
"""

import sys

from backend.ingestion.fetcher import is_allowed_domain, load_sources
from backend.Agents.ingestion_agent import describe_value
from backend.ingestion.proposals import load_proposals
from backend.ingestion.year_status import (
    CARRIED,
    CONFIRMED,
    MISSING,
    UNCONFIRMED,
    attention_items,
    failure_reasons,
    finalize,
    item_id,
    load_status,
    mark_confirmed,
    open_items,
)
from backend.Agents.new_year import read_year


# Returns the value that follows a flag on the command line, or None.
def option(argv, flag):
    if flag not in argv:
        return None
    index = argv.index(flag) + 1
    return argv[index] if index < len(argv) else None


# Prints the summary of a year: counts per state, a "Needs your attention"
# list of open values whose latest proposal Agent 2 rejected (with why and the
# page to check), and every open item, grouped by file.
def show(year, status):
    counts = {state: 0 for state in (CONFIRMED, CARRIED, UNCONFIRMED, MISSING)}
    for info in status["items"].values():
        counts[info["state"]] += 1
    label = "DRAFT" if status["draft"] else "FINAL"
    print(f"{year} ({label}, copied from {status['created_from']})")
    print("  " + ", ".join(f"{state}: {count}" for state, count in counts.items()))
    still_open = open_items(status)
    if not still_open:
        print("  Nothing open." + (f" Ready: python -m backend.Agents.year_status {year} --finalize" if status["draft"] else ""))
        return
    problems = {item_id(p): p for p in attention_items(year, load_proposals()) if item_id(p) in still_open}
    if problems:
        print(f"  NEEDS YOUR ATTENTION ({len(problems)}): the agents found a value but Agent 2 rejected it.")
        for name, p in problems.items():
            print(f"   - {name}: stored {describe_value(p, p['old'])}, read {describe_value(p, p['new'])}")
            for reason in failure_reasons(p):
                print(f"       why: {reason}")
            print(f"       check: {p['source_url']}")
    print("  Still open:")
    for file in ("tax_rules", "tax_parameters", "tax_credits"):
        names = sorted(n for n in still_open if n.startswith(file + ":"))
        if names:
            print(f"   {file}:")
            for name in names:
                print(f"     - {name.split(':', 1)[1]} ({still_open[name]['state']})")


# Confirms one value by hand after checks: the year must be a draft, the item
# must exist and be unconfirmed (a missing value has no number to confirm),
# and the source must be an https link on an allowed official domain.
def confirm_by_hand(year, status, item, source):
    if not status["draft"]:
        raise ValueError(f"{year} is already final")
    if item not in status["items"]:
        raise ValueError(f"No item named {item}. Run year_status {year} to see the names")
    if status["items"][item]["state"] == MISSING:
        raise ValueError(f"{item} has no value yet; it must come from an approved agent proposal")
    _, settings = load_sources(year)
    if not source or not is_allowed_domain(source, settings["allowed_domains"]):
        raise ValueError("--source must be an https link on an official domain (canada.ca, gc.ca, revenuquebec.ca)")
    mark_confirmed(year, item, source, "confirmed by hand")


# Command-line entry: summary, --confirm or --finalize.
def main():
    year = read_year(sys.argv)
    status = load_status(year)
    if status is None:
        print(f"{year} has no status file. Create it with python -m backend.Agents.new_year {year}")
        return
    if "--confirm" in sys.argv:
        item = option(sys.argv, "--confirm")
        confirm_by_hand(year, status, item, option(sys.argv, "--source"))
        print(f"Confirmed {item}.")
        status = load_status(year)
    if "--finalize" in sys.argv:
        reasons = finalize(year)
        if reasons:
            print(f"{year} cannot be finalized yet:")
            for reason in reasons:
                print(f"  - {reason}")
        else:
            print(f"{year} is final. The app now uses it as the default year (unless DEFAULT_TAX_YEAR pins another).")
        status = load_status(year)
    show(year, status)


if __name__ == "__main__":
    main()
