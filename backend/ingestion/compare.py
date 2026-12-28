"""
This file is the third piece of the ingestion agent: it compares what was read
from a page with what our data currently stores, and describes every
difference as a "change". It does no fetching and no Gemini calls, only plain
comparisons, so it is easy to test. For brackets, each jurisdiction's whole
list is compared: if any limit or rate differs, or a bracket was added or
removed, one change is produced holding the old list, the new list and the
source page. It also produces warnings instead of changes when something is
off: the page shows a different tax year than expected, a requested
jurisdiction was not found, or the extracted brackets fail the sanity checks.

We need this because the agent must never edit data directly. A change found
here is only a suggestion; the next steps save it as a proposal, Agent 2
verifies it against the page, and you approve it before anything is written.
When there is a warning for a jurisdiction, no change is made for it, so the
stored values stay as they are.
"""

from backend.ingestion.extractor import bracket_problems, to_rule_brackets

RATE_TOLERANCE = 1e-9


# Returns True if two bracket lists are the same: same length, same limits and
# the same rates (allowing for tiny rounding differences in rates).
def same_brackets(old, new):
    if len(old) != len(new):
        return False
    for a, b in zip(old, new):
        if a["up_to"] != b["up_to"] or abs(a["rate"] - b["rate"]) > RATE_TOLERANCE:
            return False
    return True


# Compares the brackets Gemini read from one page with the stored rules.
# Returns (changes, warnings): a change for each jurisdiction whose brackets
# differ, and a warning for a wrong page year, a missing jurisdiction or
# brackets that fail the sanity checks. With confirm=True (used while a new
# year is a draft), unchanged brackets also become a "confirmation" (confirm:
# True), so Agent 2 can check them against the page.
def compare_brackets(source, extracted, rules, confirm=False):
    changes, warnings = [], []
    if extracted.tax_year != source["tax_year"]:
        warnings.append(
            f"{source['id']}: page shows tax year {extracted.tax_year}, expected "
            f"{source['tax_year']}. Nothing proposed from this page."
        )
        return changes, warnings

    found = {j.code: j for j in extracted.jurisdictions}
    for code in source["jurisdictions"]:
        if code not in found:
            warnings.append(f"{source['id']}: {code} not found on the page; stored values kept.")
            continue
        new = to_rule_brackets(found[code].brackets)
        problems = bracket_problems(new)
        if problems:
            warnings.append(f"{source['id']}: {code} brackets look wrong ({'; '.join(problems)}); stored values kept.")
            continue
        old = rules["jurisdictions"][code]["brackets"]
        unchanged = same_brackets(old, new)
        if unchanged and not confirm:
            continue
        change = {
            "source_id": source["id"],
            "source_url": source["url"],
            "tax_year": source["tax_year"],
            "target": "brackets",
            "jurisdiction": code,
            "old": old,
            "new": new,
        }
        if unchanged:
            change["confirm"] = True
        changes.append(change)
    return changes, warnings
