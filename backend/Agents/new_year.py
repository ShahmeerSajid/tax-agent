"""
This file is the new_year command, the first step of adding a tax year. It
copies the three data files of the previous year (rules, parameters, credits)
into new files for the new year, sets their tax_year, and creates the year's
status file (data/year_status_<year>.json) that lists every value as
unconfirmed, missing or carried (see backend/ingestion/year_status.py). The
new year starts as a draft, so the app never uses it until it is finalized.

We need this because a new year is mostly last year's structure with some
numbers changed, and starting from a copy means the agents only have to
confirm or update each value instead of building files from nothing. Marking
everything as a draft keeps the copied numbers from ever being shown as the
new year's. The command refuses to overwrite a year that already has files,
and refuses to copy from a draft. Run it with
python -m backend.Agents.new_year 2027 (copies from 2026), or add
--from 2025 to copy from another year. Then run the agents with --year 2027.
"""

import json
import sys

from backend.ingestion.year_status import create_status, open_items
from backend.years import KINDS, data_path, is_draft, status_path


# Reads a year from the command line: the first argument, or the value after
# --from. Returns None when it is not there; raises ValueError if not a year.
def read_year(argv, flag=None):
    if flag:
        if flag not in argv:
            return None
        index = argv.index(flag) + 1
        value = argv[index] if index < len(argv) else ""
    else:
        value = argv[1] if len(argv) > 1 else ""
    if not value.isdigit() or len(value) != 4:
        raise ValueError("Use a four-digit year, for example: python -m backend.Agents.new_year 2027")
    return int(value)


# Creates the draft files and the status file for a new year from an earlier
# year. Refuses if the new year already has any file, or if the source year is
# missing or still a draft. Returns the status that was created.
def create_year(year, from_year):
    existing = [data_path(kind, year).name for kind in KINDS if data_path(kind, year).exists()]
    if existing or status_path(year).exists():
        raise ValueError(f"{year} already has files ({', '.join(existing) or 'a status file'}); nothing was changed")
    for kind in KINDS:
        if not data_path(kind, from_year).exists():
            raise ValueError(f"Cannot copy from {from_year}: {data_path(kind, from_year).name} is missing")
    if is_draft(from_year):
        raise ValueError(f"Cannot copy from {from_year}: it is still a draft")

    copies = {}
    for kind in KINDS:
        with open(data_path(kind, from_year)) as f:
            data = json.load(f)
        data["tax_year"] = year
        copies[kind] = data
    status = create_status(year, from_year, copies["tax_rules"], copies["tax_parameters"], copies["tax_credits"])
    for kind in KINDS:
        with open(data_path(kind, year), "w") as f:
            json.dump(copies[kind], f, indent=2, ensure_ascii=False)
            f.write("\n")
    return status


# Command-line entry: creates the draft year and prints what to do next.
def main():
    year = read_year(sys.argv)
    from_year = read_year(sys.argv, "--from") or year - 1
    status = create_year(year, from_year)
    open_count = len(open_items(status))
    print(f"Created draft {year} from {from_year}: {len(status['items'])} values listed, {open_count} to confirm.")
    print("Next:")
    print(f"  1. python -m backend.Agents.ingestion_agent --year {year}")
    print("  2. python -m backend.Agents.verification_agent")
    print("  3. python -m backend.Agents.review")
    print(f"  4. python -m backend.Agents.year_status {year}   (see what is still open; finalize when ready)")


if __name__ == "__main__":
    main()
