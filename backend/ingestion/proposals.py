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
earlier copy is still waiting for a decision. Two kinds are supported:
bracket changes (written to data/tax_rules_<year>.json) and single values
("parameters", written to tax_parameters_<year>.json or tax_credits_<year>.json
at their key, such as cpp.ympe), always in the files of the proposal's own
tax year.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.ingestion.year_status import item_id, mark_confirmed
from backend.years import data_path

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


# Returns what a proposal changes, as one text: the jurisdiction for brackets
# (e.g. "ON") or the file and key for a single value (e.g.
# "tax_parameters:cpp.ympe").
def subject(proposal):
    if proposal["target"] == "brackets":
        return proposal["jurisdiction"]
    return f"{proposal['file']}:{proposal['key']}"


# Returns True if an open proposal (new, verified or flagged) already
# describes the same change: same target, subject, tax year and new value.
def _already_open(change, proposals):
    for p in proposals:
        if (
            p["status"] in OPEN_STATUSES
            and p["target"] == change["target"]
            and subject(p) == subject(change)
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


# Writes JSON data back to a file in the project's standard format.
def _write_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


# Writes an approved bracket proposal into the rules file. Returns False (and
# marks the proposal stale) if the stored brackets are no longer the "old"
# value; otherwise replaces the brackets and source link.
def _apply_brackets(proposal, rules_path):
    with open(rules_path) as f:
        rules = json.load(f)
    if rules["tax_year"] != proposal["tax_year"]:
        raise ValueError("The proposal is for a different tax year than the rules file")
    entry = rules["jurisdictions"][proposal["jurisdiction"]]
    if entry["brackets"] != proposal["old"]:
        return False
    entry["brackets"] = proposal["new"]
    entry["source_url"] = proposal["source_url"]
    _write_json(rules_path, rules)
    return True


# Writes an approved single-value proposal into its data file. Returns False
# if the stored value is no longer the "old" value (for a new entry, old is
# None and the key must still be absent); otherwise sets the value (creating
# a new year in a "by year" table if needed) and adds the source page to that
# section's source list if it is missing.
def _apply_parameter(proposal, data_paths):
    from backend.ingestion.parameters import get_by_key, same_value, set_by_key

    path = data_paths[proposal["file"]]
    with open(path) as f:
        data = json.load(f)
    if data["tax_year"] != proposal["tax_year"]:
        raise ValueError("The proposal is for a different tax year than the data file")
    if proposal["old"] is None:
        try:
            get_by_key(data, proposal["key"])
            return False
        except KeyError:
            pass
    elif not same_value(get_by_key(data, proposal["key"]), proposal["old"]):
        return False
    set_by_key(data, proposal["key"], proposal["new"], create=proposal["old"] is None)
    section = data.get(proposal["key"].split(".")[0], {})
    if isinstance(section, dict) and isinstance(section.get("source_urls"), list):
        if proposal["source_url"] not in section["source_urls"]:
            section["source_urls"].append(proposal["source_url"])
    _write_json(path, data)
    return True


# Returns where each data file of one tax year lives, so a test can pass
# temporary copies instead.
def default_data_paths(year):
    return {"tax_parameters": data_path("tax_parameters", year), "tax_credits": data_path("tax_credits", year)}


# Applies an approved proposal (brackets or a single value) to the data files
# of the proposal's own tax year. It refuses a
# proposal that is not open (rejected, stale, declined or already approved).
# If the stored value is no longer the proposal's "old" value, it marks the
# proposal "stale" and writes nothing. On success it marks it "approved" and,
# for a draft year, marks the value confirmed in the year's status file.
def apply_proposal(proposal_id, path=PROPOSALS_PATH, rules_path=None, data_paths=None):
    proposal = next((p for p in load_proposals(path) if p["id"] == proposal_id), None)
    if proposal is None:
        raise ValueError(f"No proposal with id {proposal_id}")
    if proposal["status"] not in OPEN_STATUSES:
        raise ValueError(f"Proposal {proposal_id} is '{proposal['status']}' and cannot be applied")
    if proposal.get("confirm"):
        raise ValueError(f"Proposal {proposal_id} is a confirmation; it changes nothing and is not applied")
    year = proposal["tax_year"]
    if proposal["target"] == "brackets":
        applied = _apply_brackets(proposal, rules_path or data_path("tax_rules", year))
    elif proposal["target"] == "parameter":
        applied = _apply_parameter(proposal, data_paths or default_data_paths(year))
    else:
        raise ValueError(f"Applying '{proposal['target']}' changes is not supported")
    if not applied:
        set_status(proposal_id, "stale", "Stored value changed since the proposal was made.", path)
        return False
    set_status(proposal_id, "approved", "Applied to the data file.", path)
    mark_confirmed(year, item_id(proposal), proposal["source_url"], "approved change")
    return True
