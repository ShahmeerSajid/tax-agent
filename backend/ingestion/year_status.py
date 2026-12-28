"""
This file keeps track of a new tax year while it is being built. When the
new_year command copies last year's data into a draft, every value in the
draft is listed in data/year_status_<year>.json as an "item" with a state:
- "unconfirmed": copied from last year, not yet checked for the new year;
- "missing": a value the new year needs but does not have yet (for example
  the TFSA limit of the new year);
- "carried": a value about an earlier year that cannot change (for example
  the 2015 TFSA limit), so it is kept as it is;
- "confirmed": checked for the new year, either by Agent 2 against an
  official page, by your approval of a changed value, or by you by hand with
  an official source link.
Items are named like "tax_rules:ON" (Ontario's brackets) or
"tax_parameters:cpp.ympe". attention_items() lists the values whose latest
proposal Agent 2 rejected (or that went stale), with failure_reasons()
explaining why, so a rejection is never missed. finalize() turns the draft into a real year only
when no item is unconfirmed or missing and the files pass basic checks.

We need this because a draft starts as a copy of last year: without this list,
a 2026 number could quietly be used as a 2027 number. With it, every single
value must be confirmed for the new year before the app can use that year, and
you can see at any time exactly what is still open.
"""

import json
from datetime import datetime, timezone

from backend.years import KINDS, data_path, status_path

UNCONFIRMED, MISSING, CARRIED, CONFIRMED = "unconfirmed", "missing", "carried", "confirmed"
OPEN_STATES = (UNCONFIRMED, MISSING)


# Returns the current time in UTC as text.
def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# Returns the item name a proposal is about: "tax_rules:<code>" for brackets,
# "<file>:<key>" for a single value.
def item_id(proposal):
    if proposal["target"] == "brackets":
        return f"tax_rules:{proposal['jurisdiction']}"
    return f"{proposal['file']}:{proposal['key']}"


# Walks nested data and returns the dotted key of every number in it (lists
# use the item's position, e.g. ontario.health_premium.0.cap). True/False,
# text and empty values are skipped, and so is the top-level tax_year.
def number_keys(data, prefix=""):
    keys = []
    items = data.items() if isinstance(data, dict) else enumerate(data) if isinstance(data, list) else []
    for name, value in items:
        key = f"{prefix}.{name}" if prefix else str(name)
        if key == "tax_year":
            continue
        if isinstance(value, bool) or value is None or isinstance(value, str):
            continue
        if isinstance(value, (int, float)):
            keys.append(key)
        else:
            keys.extend(number_keys(value, key))
    return keys


# Returns True if a key is about an earlier year inside a "by year" table
# (for example tfsa.annual_limit_by_year.2015 while building 2027).
def is_historical(key, year):
    parts = key.split(".")
    for index, part in enumerate(parts[:-1]):
        nxt = parts[index + 1]
        if part.endswith("_by_year") and nxt.isdigit() and int(nxt) < year:
            return True
    return False


# Returns the dotted keys of every "by year" table in nested data, such as
# tfsa.annual_limit_by_year.
def by_year_tables(data, prefix=""):
    tables = []
    if isinstance(data, dict):
        for name, value in data.items():
            key = f"{prefix}.{name}" if prefix else name
            if name.endswith("_by_year") and isinstance(value, dict):
                tables.append((key, value))
            else:
                tables.extend(by_year_tables(value, key))
    return tables


# Builds the full item list for a draft year from its three data sets: one
# item per jurisdiction's brackets, one per number in the parameter and credit
# files (carried if it is about an earlier year), and a "missing" item for
# each "by year" table that has no entry for the new year yet.
def list_items(year, rules, parameters, credits):
    items = {}
    for code in rules["jurisdictions"]:
        items[f"tax_rules:{code}"] = {"state": UNCONFIRMED}
    for file, data in (("tax_parameters", parameters), ("tax_credits", credits)):
        for key in number_keys(data):
            state = CARRIED if is_historical(key, year) else UNCONFIRMED
            items[f"{file}:{key}"] = {"state": state}
        for table_key, table in by_year_tables(data):
            if str(year) not in table:
                items[f"{file}:{table_key}.{year}"] = {"state": MISSING}
    return items


# Reads a year's status file, or returns None if the year has none.
def load_status(year, data_dir=None):
    path = status_path(year, data_dir)
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


# Writes a year's status file.
def save_status(status, data_dir=None):
    with open(status_path(status["tax_year"], data_dir), "w") as f:
        json.dump(status, f, indent=2)
        f.write("\n")


# Creates the status file of a new draft year with every item listed.
def create_status(year, from_year, rules, parameters, credits, data_dir=None):
    status = {
        "tax_year": year,
        "draft": True,
        "created_from": from_year,
        "created_at": _now(),
        "items": list_items(year, rules, parameters, credits),
    }
    save_status(status, data_dir)
    return status


# Marks one item confirmed, recording how and from which page. Does nothing
# for a year without a status file (such as 2026). An item that was not
# listed (for example a new next-year RRSP limit) is added as confirmed.
def mark_confirmed(year, item, source_url, how, data_dir=None):
    status = load_status(year, data_dir)
    if status is None:
        return False
    status["items"][item] = {"state": CONFIRMED, "how": how, "source_url": source_url, "at": _now()}
    save_status(status, data_dir)
    return True


# Returns the items that still block finalizing: unconfirmed or missing.
def open_items(status):
    return {name: info for name, info in status["items"].items() if info["state"] in OPEN_STATES}


# Checks a draft year's files before finalizing: all three exist, each says
# the right tax_year, and every jurisdiction's brackets are well formed.
# Returns a list of problems (empty means the files look right).
def file_problems(year):
    from backend.ingestion.extractor import bracket_problems

    problems = []
    for kind in KINDS:
        path = data_path(kind, year)
        if not path.exists():
            problems.append(f"{path.name} is missing")
            continue
        with open(path) as f:
            data = json.load(f)
        if data.get("tax_year") != year:
            problems.append(f"{path.name} says tax_year {data.get('tax_year')}")
        if kind == "tax_rules":
            for code, entry in data["jurisdictions"].items():
                found = bracket_problems(entry["brackets"])
                if found:
                    problems.append(f"{code} brackets: {'; '.join(found)}")
    return problems


# Turns a draft into a real year: refuses (returning the reasons) while any
# item is open or the files have problems; otherwise sets draft to false.
def finalize(year, data_dir=None):
    status = load_status(year, data_dir)
    if status is None:
        return [f"{year} has no status file; it was not created with new_year"]
    if not status["draft"]:
        return [f"{year} is already final"]
    reasons = [f"{name} is {info['state']}" for name, info in open_items(status).items()]
    reasons += file_problems(year)
    if reasons:
        return reasons
    status["draft"] = False
    status["finalized_at"] = _now()
    save_status(status, data_dir)
    return []


# Returns the problems you should look at for one year: for each value, its
# most recent proposal if that proposal was rejected by Agent 2 or became
# stale. A value whose latest proposal was later verified, approved or
# confirmed is not listed. Returns a list of proposals, oldest value first.
def attention_items(year, proposals):
    latest = {}
    for proposal in proposals:
        if proposal["tax_year"] == year:
            latest[item_id(proposal)] = proposal
    return [p for p in latest.values() if p["status"] in ("rejected", "stale")]


# Returns the reasons a proposal was rejected: the detail of every check that
# did not pass, or a note for a stale proposal.
def failure_reasons(proposal):
    if proposal["status"] == "stale":
        return ["the stored value changed after the proposal was made; run the agents again"]
    checks = proposal.get("verification", {}).get("checks", [])
    return [f"{c['name']}: {c['detail']}" for c in checks if not c["passed"]]
