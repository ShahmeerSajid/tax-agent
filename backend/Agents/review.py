"""
This file is the review command: the step where you, a human, accept or
decline the changes the agents found. It lists every open proposal from
data/proposals.json, shows the old value, the new value and the source page,
and asks you to type y (approve), n (decline) or s (skip for now). Approving
calls apply_proposal(), which writes the change into the data file only if the
stored value is still what the proposal expected. Declining keeps the data as
it is and records your decision.

We need this because no tax number should change without a person looking at
it first. Only proposals that Agent 2 marked "verified" or "flagged" are
shown, with Agent 2's result; a flagged one shows its warning (for example an
unusually large change) so you can look closer. Rejected proposals are never
shown. --include-unverified also shows unchecked "new" proposals, for testing
only. If the project reads rules
from Neon (RULES_SOURCE=db), approved changes are written to the JSON file, so
the command reminds you to reload the database with backend.load_data. Run it
with python -m backend.Agents.review.


review.py is the human approval stage. It displays proposals that Agent 2 has verified or flagged for review, including the old value, new value and official source link.

You can:
- y — Approve and update the JSON.
- n — Decline the change.
- s — Skip for now.
Rejected proposals do not appear in review.py.





Agent 1 finds a change → it's saved as a proposal.
Agent 2 rechecks it:
Passes → it appears in review, you approve it, and it's written to the JSON file.
Fails → it's rejected, nothing changes, and you get the NEEDS YOUR ATTENTION message with both numbers, the reason and the link. It shows in verification_agent and again in year_status until it's resolved.

"""

import os
import sys

from backend.Agents.ingestion_agent import describe_value
from backend.ingestion.proposals import apply_proposal, load_proposals, set_status, subject


# Returns the proposals to review: "verified" and "flagged" ones (checked by
# Agent 2), plus unchecked "new" ones when include_unverified is True.
# Confirmations of unchanged values are never shown: they change nothing.
def reviewable(include_unverified):
    statuses = ("verified", "flagged", "new") if include_unverified else ("verified", "flagged")
    return [p for p in load_proposals() if p["status"] in statuses and not p.get("confirm")]


# Prints one proposal in a readable form: id, status, what it changes, the old
# and new values, the source link and Agent 2's result (any warning in full).
def show(proposal):
    print(f"\n[{proposal['id']}] {proposal['status']}: {subject(proposal)} "
          f"{proposal['target']} ({proposal['tax_year']})")
    print(f"  old: {describe_value(proposal, proposal['old'])}")
    print(f"  new: {describe_value(proposal, proposal['new'])}")
    print(f"  source: {proposal['source_url']}")
    checks = proposal.get("verification", {}).get("checks", [])
    if not checks:
        print("  WARNING: not checked by Agent 2.")
    for check in checks:
        if not check["passed"]:
            print(f"  WARNING ({check['name']}): {check['detail']}")
    if checks and all(c["passed"] for c in checks):
        print(f"  Agent 2: all {len(checks)} checks passed.")


# Asks until you type y, n or s, and returns the answer.
def ask_decision():
    while True:
        answer = input("  Approve? (y = yes, n = no, s = skip): ").strip().lower()
        if answer in ("y", "n", "s"):
            return answer


# Command-line entry: shows each open proposal, records your decision and
# applies approved ones. Prints a summary at the end.
def main():
    include_unverified = "--include-unverified" in sys.argv
    pending = reviewable(include_unverified)
    if not pending:
        print("No proposals waiting for review.")
        return
    applied = 0
    for proposal in pending:
        show(proposal)
        answer = ask_decision()
        if answer == "y":
            if apply_proposal(proposal["id"]):
                applied += 1
                print("  Applied.")
            else:
                print("  Not applied: the stored data changed since this proposal was made (marked stale).")
        elif answer == "n":
            set_status(proposal["id"], "declined", "Declined in review.")
            print("  Declined.")
    print(f"\nDone. {applied} change(s) applied.")
    if applied and os.environ.get("RULES_SOURCE", "json").strip().lower() == "db":
        print("Rules are read from Neon: run python -m backend.load_data to load the update.")


if __name__ == "__main__":
    main()
