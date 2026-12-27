"""
This file stores and applies proposals. A proposal is one change the ingestion
agent found (for example "Ontario brackets: old list -> new list, from this
page"), saved in data/proposals.json together with a status that tracks its
life: "new" when Agent 1 creates it, "verified", "flagged" (unusual, shown with a
warning) or "rejected" once Agent 2 has checked it against the page, then "approved" (and applied to the data) or
"declined" by you. Proposals are never deleted, so the file is also a history
of every change and who accepted it.

We need this because the agents must never edit the tax data directly. Only
apply_proposal() writes to the data, and only for a proposal you approved. It
first checks that the stored value is still the "old" value the proposal was
built from; if the data changed in the meantime, the proposal is marked
"stale" and nothing is written. The same change is never saved twice while an
earlier copy is still waiting for a decision. Right now only bracket changes
(written to data/tax_rules_2026.json) are supported.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.calculator import RULES_PATH

PROPOSALS_PATH = Path(__file__).parent.parent.parent / "data" / "proposals.json"
OPEN_STATUSES = ("new", "verified", "flagged")


# Reads data/proposals.json and returns the list of proposals (an empty list
# if the file does not exist yet).
def load_proposals(path=PROPOSALS_PATH):
    if not Path(path).exists():
        return []
    with open(path) as f:
        return json.load(f)


# Writes the full list of proposals back to data/proposals.json.
def save_proposals(proposals, path=PROPOSALS_PATH):
    with open(path, "w") as f:
        json.dump(proposals, f, indent=2)
        f.write("\n")


# Returns the current time in UTC as text, used to date each status change.
def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# Returns True if an open proposal (new or verified) already describes the
# same change: same target, jurisdiction, tax year and new value.
def _already_open(change, proposals):
    for p in proposals:
        if (
            p["status"] in OPEN_STATUSES
            and p["target"] == change["target"]
            and p["jurisdiction"] == change["jurisdiction"]
            and p["tax_year"] == change["tax_year"]
            and p["new"] == change["new"]
        ):
            return True
    return False


# Saves each change from the ingestion agent as a new proposal with a short
# id and status "new", skipping changes that are already waiting. Returns the
# proposals that were added.
def add_proposals(changes, path=PROPOSALS_PATH):
    proposals = load_proposals(path)
    added = []
    for change in changes:
        if _already_open(change, proposals):
            continue
        proposal = {
            "id": uuid.uuid4().hex[:8],
            "status": "new",
            "created_at": _now(),
            **change,
            "history": [{"status": "new", "at": _now()}],
        }
        proposals.append(proposal)
        added.append(proposal)
    save_proposals(proposals, path)
    return added


# Changes one proposal's status (for example to "verified" or "declined"),
# records when and why in its history, stores any extra fields (such as the
# verification results) on the proposal, and saves the file.
def set_status(proposal_id, status, note="", path=PROPOSALS_PATH, extra=None):
    proposals = load_proposals(path)
    for p in proposals:
        if p["id"] == proposal_id:
            p["status"] = status
            p.update(extra or {})
            p["history"].append({"status": status, "at": _now(), "note": note})
            save_proposals(proposals, path)
            return p
    raise ValueError(f"No proposal with id {proposal_id}")


# Writes an approved bracket proposal into the rules file. It refuses a
# proposal that is not open (rejected, stale, declined or already approved).
# It then checks
# that the stored brackets still equal the proposal's "old" value; if not, the
# proposal is marked "stale" and nothing is written. On success the brackets
# and source link are replaced and the proposal is marked "approved".
def apply_proposal(proposal_id, path=PROPOSALS_PATH, rules_path=RULES_PATH):
    proposal = next((p for p in load_proposals(path) if p["id"] == proposal_id), None)
    if proposal is None:
        raise ValueError(f"No proposal with id {proposal_id}")
    if proposal["status"] not in OPEN_STATUSES:
        raise ValueError(f"Proposal {proposal_id} is '{proposal['status']}' and cannot be applied")
    if proposal["target"] != "brackets":
        raise ValueError(f"Applying '{proposal['target']}' changes is not supported yet")
    with open(rules_path) as f:
        rules = json.load(f)
    if rules["tax_year"] != proposal["tax_year"]:
        raise ValueError("The proposal is for a different tax year than the rules file")
    entry = rules["jurisdictions"][proposal["jurisdiction"]]
    if entry["brackets"] != proposal["old"]:
        set_status(proposal_id, "stale", "Stored brackets changed since the proposal was made.", path)
        return False
    entry["brackets"] = proposal["new"]
    entry["source_url"] = proposal["source_url"]
    with open(rules_path, "w") as f:
        json.dump(rules, f, indent=2)
        f.write("\n")
    set_status(proposal_id, "approved", "Applied to the rules file.", path)
    return True
