"""
This file is the one place that knows how tax years map to data files. Every
year has its own three files in data/: tax_rules_<year>.json (brackets),
tax_parameters_<year>.json (CPP, EI, RRSP, TFSA, Ontario figures) and
tax_credits_<year>.json (basic personal amounts and other credit amounts).
When nobody names a year, the latest year that has all three files is used,
so adding a complete new year switches the app to it automatically. Setting
DEFAULT_TAX_YEAR in .env pins a year instead (useful while a new year is
still being checked). data_path() builds a file's path for a
year, available_years() lists the years that have a rules file, and
resolve_year() turns "no year given" into the default and refuses a year with
no data, with a clear message.

We need this because people file last year's taxes while the new year has
already started, so several years must live side by side, and moving the
whole app to a new year should happen by adding its files, not by editing
code. Adding a year only means adding its three files (created from approved
agent proposals, never typed by hand); no code changes. A year made with the
new_year command is a draft (see year_status_<year>.json) until every value is
confirmed and it is finalized; drafts are never used for answers.
"""

import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path(__file__).parent.parent / "data"
KINDS = ("tax_rules", "tax_parameters", "tax_credits")
FALLBACK_YEAR = 2026


# Returns the path of a year's status file (data/year_status_<year>.json),
# which exists only for years created with the new_year command and records
# whether the year is still a draft and which values are confirmed.
def status_path(year, data_dir=None):
    return Path(data_dir or DATA_DIR) / f"year_status_{int(year)}.json"


# Returns True if a year is still a draft: its status file exists and says
# "draft": true. Years without a status file (like 2026) are not drafts.
def is_draft(year, data_dir=None):
    path = status_path(year, data_dir)
    if not path.exists():
        return False
    with open(path) as f:
        return bool(json.load(f).get("draft", False))


# Returns the latest year that has all three data files (rules, parameters
# and credits) and is not a draft, so a year whose files are only partly
# created or not yet confirmed is never picked. Returns None if none is ready.
def latest_complete_year(data_dir=None):
    complete = set(available_years(KINDS[0], data_dir))
    for kind in KINDS[1:]:
        complete &= set(available_years(kind, data_dir))
    ready = [year for year in complete if not is_draft(year, data_dir)]
    return max(ready) if ready else None


# Returns the default tax year: DEFAULT_TAX_YEAR from .env if it is set (to
# pin a year on purpose), otherwise the latest year with all three data
# files, otherwise 2026. Raises ValueError if the setting is not a whole year.
def default_year(data_dir=None):
    value = os.environ.get("DEFAULT_TAX_YEAR", "").strip()
    if value:
        if not value.isdigit():
            raise ValueError("DEFAULT_TAX_YEAR in .env must be a year such as 2026")
        return int(value)
    return latest_complete_year(data_dir) or FALLBACK_YEAR


# Returns the path of one data file for one year, for example
# data/tax_rules_2027.json for ("tax_rules", 2027).
def data_path(kind, year):
    if kind not in KINDS:
        raise ValueError(f"Unknown data file kind: {kind}")
    return Path(DATA_DIR) / f"{kind}_{int(year)}.json"


# Lists the tax years that have a data file of the given kind, oldest first,
# by looking at the file names in data/.
def available_years(kind="tax_rules", data_dir=None):
    pattern = re.compile(rf"^{kind}_(\d{{4}})\.json$")
    years = [int(m.group(1)) for f in Path(data_dir or DATA_DIR).iterdir() if (m := pattern.match(f.name))]
    return sorted(years)


# Returns the year to use: the default year when none is given, otherwise the
# year itself. Raises ValueError, naming the years we do have, if there is no
# file of the given kind for that year, or if the year is still a draft and
# allow_draft is False (only the agents and the year tools may read drafts).
def resolve_year(year=None, kind="tax_rules", allow_draft=False):
    chosen = default_year() if year is None else year
    if isinstance(chosen, bool) or not isinstance(chosen, int):
        raise ValueError("The tax year must be a whole year such as 2026")
    if not data_path(kind, chosen).exists():
        have = ", ".join(str(y) for y in available_years(kind)) or "none"
        raise ValueError(f"No {kind} data for {chosen}. Available years: {have}")
    if not allow_draft and is_draft(chosen):
        raise ValueError(
            f"{chosen} data is still a draft and cannot be used yet. "
            f"Check it with python -m backend.Agents.year_status {chosen}"
        )
    return chosen


# Reads "--year 2027" from a command line (a list such as sys.argv) and
# returns 2027, or None when no year is given. Raises ValueError for a value
# that is not a year.
def year_from_args(argv):
    if "--year" not in argv:
        return None
    index = argv.index("--year")
    if index + 1 >= len(argv) or not argv[index + 1].isdigit():
        raise ValueError("Use --year followed by a year, for example --year 2027")
    return int(argv[index + 1])
