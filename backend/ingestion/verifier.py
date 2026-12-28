"""
This file holds every check that Agent 2 (the verification agent) runs on a
proposal before you are allowed to see it. Each check is a small function that
returns a Check (name, passed, detail, and whether failing it is "hard" or
"soft"). verify_proposal() runs them all and decides the outcome: "rejected"
if any hard check fails, "flagged" if only soft checks fail (the change is
unusual but may be real, so you see it with a warning), "stale" if our stored
data no longer matches the proposal's old value, and "verified" if everything
passes. The detail of every check is kept so you can see exactly why.

We need this because Gemini can misread a page, and the extraction step only
checks the shape of what it returns. Most checks here use plain Python text
search, with no AI: every new number must appear on a freshly downloaded copy
of the page; each rate must sit on the same line as its bracket limit, inside
the right province's section; the source must be one in sources.yaml with the
same address and year. One check is a second, independent Gemini read with a
different prompt, which must give exactly the same brackets. Soft checks catch
unusual changes: a limit moving more than 15%, a rate moving more than 3
points, or a different number of brackets. The functions do no downloading or
Gemini calls themselves (those are passed in), so they can be fully tested.
The second half of the file holds the same kind of checks for single values
("parameters" such as the CPP maximum): the value must be on the page, on the
same line as its row label (usually the tax year), match a second read, and
an amount moving more than 15% or a rate moving more than half a point is
flagged.
"""

import hashlib
import re
from dataclasses import asdict, dataclass

from backend.ingestion.compare import same_brackets
from backend.ingestion.extractor import bracket_problems

HARD, SOFT = "hard", "soft"
MAX_LIMIT_CHANGE = 0.15
MAX_RATE_CHANGE_POINTS = 3.0
NUMBER_PATTERN = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(%?)")
HEADING_MAX_LENGTH = 60


@dataclass
class Check:
    name: str
    passed: bool
    detail: str
    severity: str = HARD


# Reads every number on one line of text. Returns (amounts, percents): plain
# numbers such as 58,523 or 58,523.01 go in amounts, numbers followed by % (such
# as 20.5%) go in percents. Commas are removed and values are rounded to 4
# decimals so 20.50% and 20.5% compare as equal.
def numbers_on_line(line):
    amounts, percents = set(), set()
    for whole, decimals, percent in NUMBER_PATTERN.findall(line):
        value = round(float(whole.replace(",", "") + ("." + decimals if decimals else "")), 4)
        (percents if percent else amounts).add(value)
    return amounts, percents


# Returns the percent value of a stored rate (0.205 -> 20.5), rounded so it
# can be compared with numbers read from the page.
def as_percent(rate):
    return round(rate * 100, 4)


# Returns True if a line looks like a section heading for the given
# jurisdiction: a short line that is the name itself (for example "Ontario"),
# or, for the federal government, a short line starting with "Federal".
def is_heading_for(line, name, code):
    text = line.strip().lower()
    if len(text) > HEADING_MAX_LENGTH:
        return False
    if code == "federal":
        return text.startswith("federal")
    return text == name.lower() or text.startswith(name.lower() + " ")


# Splits the page into candidate sections for one jurisdiction. A section
# starts at a heading for that jurisdiction and ends at the next heading for
# any other jurisdiction. A name can appear more than once (for example in a
# list of links), so every candidate is returned and the checks accept the
# one that holds the brackets. A page that covers only this one jurisdiction
# is a single section.
def find_sections(lines, code, names, single_jurisdiction):
    if single_jurisdiction:
        return [lines]
    sections = []
    for start, line in enumerate(lines):
        if not is_heading_for(line, names[code], code):
            continue
        end = len(lines)
        for index in range(start + 1, len(lines)):
            if any(is_heading_for(lines[index], names[other], other) for other in names if other != code):
                end = index
                break
        sections.append(lines[start:end])
    return sections


# Checks that the proposal names a source that is really in sources.yaml,
# with the same address and tax year, covering this jurisdiction.
def check_source(proposal, sources):
    source = next((s for s in sources if s["id"] == proposal["source_id"]), None)
    if source is None:
        return Check("source_in_allowlist", False, f"source {proposal['source_id']} is not in sources.yaml")
    problems = []
    if source["url"] != proposal["source_url"]:
        problems.append("address differs from sources.yaml")
    if source["tax_year"] != proposal["tax_year"]:
        problems.append("tax year differs from sources.yaml")
    if proposal["jurisdiction"] not in source.get("jurisdictions", []):
        problems.append(f"{proposal['jurisdiction']} is not listed for this source")
    if problems:
        return Check("source_in_allowlist", False, "; ".join(problems))
    return Check("source_in_allowlist", True, "source, address, year and jurisdiction match sources.yaml")


# Checks the proposal itself: supported target, new differs from old (or, for
# a confirmation of an unchanged value, equals it), and the new brackets pass
# the shape rules (limits increasing, top bracket open,
# rates between 0% and 100%).
def check_integrity(proposal):
    if proposal["target"] != "brackets":
        return Check("proposal_integrity", False, f"target '{proposal['target']}' is not supported")
    same = same_brackets(proposal["old"], proposal["new"])
    if proposal.get("confirm") and not same:
        return Check("proposal_integrity", False, "a confirmation must not change the value")
    if same and not proposal.get("confirm"):
        return Check("proposal_integrity", False, "new value is the same as the old value")
    problems = bracket_problems(proposal["new"])
    if problems:
        return Check("proposal_integrity", False, "; ".join(problems))
    return Check("proposal_integrity", True, "new brackets are well formed and differ from old")


# Checks that the page still shows the expected tax year.
def check_page_year(page_text, tax_year):
    if str(tax_year) in re.findall(r"\b20\d\d\b", page_text):
        return Check("page_year", True, f"page mentions {tax_year}")
    return Check("page_year", False, f"page does not mention {tax_year}")


# Checks that every new number appears somewhere on the page: each bracket
# limit as an amount and each rate as a percent.
def check_numbers_on_page(proposal, lines):
    amounts, percents = set(), set()
    for line in lines:
        a, p = numbers_on_line(line)
        amounts |= a
        percents |= p
    missing = []
    for b in proposal["new"]:
        if b["up_to"] is not None and float(b["up_to"]) not in amounts:
            missing.append(f"${b['up_to']:,}")
        if as_percent(b["rate"]) not in percents:
            missing.append(f"{as_percent(b['rate']):g}%")
    if missing:
        return Check("numbers_on_page", False, "not found on the page: " + ", ".join(missing))
    return Check("numbers_on_page", True, "every new limit and rate appears on the page")


# Checks one section line by line: every bracket except the top one needs a
# line with both its limit and its rate; the top bracket needs a line with its
# rate and the previous limit (or the previous limit + 0.01, as tables write
# "from $258,482.01"). Returns the list of brackets that could not be matched.
def unmatched_brackets(section, brackets):
    parsed = [numbers_on_line(line) for line in section]
    unmatched = []
    for index, b in enumerate(brackets):
        rate = as_percent(b["rate"])
        if b["up_to"] is not None:
            wanted = {float(b["up_to"])}
        elif index > 0:
            previous = float(brackets[index - 1]["up_to"])
            wanted = {previous, round(previous + 0.01, 4)}
        else:
            wanted = None
        found = any(rate in percents and (wanted is None or amounts & wanted) for amounts, percents in parsed)
        if not found:
            limit = "top" if b["up_to"] is None else f"${b['up_to']:,}"
            unmatched.append(f"{rate:g}% with {limit}")
    return unmatched


# Checks that each rate sits on the same line as its limit, inside a section
# of the page that belongs to this jurisdiction. Passes if at least one
# candidate section matches every bracket.
def check_rows_in_section(proposal, lines, names, single_jurisdiction):
    code = proposal["jurisdiction"]
    sections = find_sections(lines, code, names, single_jurisdiction)
    if not sections:
        return Check("rows_in_section", False, f"could not find a section for {names[code]} on the page")
    best = None
    for section in sections:
        unmatched = unmatched_brackets(section, proposal["new"])
        if not unmatched:
            return Check("rows_in_section", True, f"every rate is on the same line as its limit in the {names[code]} section")
        if best is None or len(unmatched) < len(best):
            best = unmatched
    return Check("rows_in_section", False, f"not found together in the {names[code]} section: " + ", ".join(best))


# Compares the proposal with a second, independent Gemini read of the same
# jurisdiction. Both must give exactly the same brackets and tax year.
def check_second_read(proposal, second_read):
    if second_read is None:
        return Check("second_read_matches", False, "the second read failed")
    year, brackets = second_read
    if year != proposal["tax_year"]:
        return Check("second_read_matches", False, f"second read found tax year {year}")
    if not same_brackets(brackets, proposal["new"]):
        return Check("second_read_matches", False, "second read gave different brackets")
    return Check("second_read_matches", True, "second independent read gave the same brackets")


# Soft check: flags changes that are unusually large (a limit moving more than
# 15%, a rate moving more than 3 points) or a change in the number of brackets.
# These can be real (a new bracket, a tax reform), so they flag, not reject.
def check_plausible(proposal):
    old, new = proposal["old"], proposal["new"]
    if len(old) != len(new):
        return Check("plausible_change", False, f"number of brackets changes from {len(old)} to {len(new)}", SOFT)
    notes = []
    for a, b in zip(old, new):
        if a["up_to"] and b["up_to"] and abs(b["up_to"] - a["up_to"]) / a["up_to"] > MAX_LIMIT_CHANGE:
            notes.append(f"limit {a['up_to']:,} -> {b['up_to']:,}")
        if abs(as_percent(b["rate"]) - as_percent(a["rate"])) > MAX_RATE_CHANGE_POINTS:
            notes.append(f"rate {as_percent(a['rate']):g}% -> {as_percent(b['rate']):g}%")
    if notes:
        return Check("plausible_change", False, "unusually large change: " + "; ".join(notes), SOFT)
    return Check("plausible_change", True, "change size is within normal yearly limits", SOFT)


# Runs every check on one proposal and returns the outcome: status (verified,
# flagged, rejected or stale), the list of checks with their details, and a
# fingerprint of the page text that was checked. second_read is (tax_year,
# brackets) from an independent Gemini read, or None if it failed.
def verify_proposal(proposal, page_text, sources, rules, second_read):
    names = {code: j["name"] for code, j in rules["jurisdictions"].items()}
    source = next((s for s in sources if s["id"] == proposal["source_id"]), {})
    single = len(source.get("jurisdictions", [])) == 1
    lines = page_text.splitlines()
    stored = rules["jurisdictions"].get(proposal["jurisdiction"], {}).get("brackets")

    checks = [
        check_source(proposal, sources),
        check_integrity(proposal),
        check_page_year(page_text, proposal["tax_year"]),
        check_numbers_on_page(proposal, lines),
        check_rows_in_section(proposal, lines, names, single),
        check_second_read(proposal, second_read),
        check_plausible(proposal),
    ]
    if stored is None or not same_brackets(stored, proposal["old"]):
        status = "stale"
    elif any(not c.passed and c.severity == HARD for c in checks):
        status = "rejected"
    elif any(not c.passed for c in checks):
        status = "flagged"
    else:
        status = "verified"
    return {
        "status": status,
        "checks": [asdict(c) for c in checks],
        "page_sha256": hashlib.sha256(page_text.encode("utf-8")).hexdigest(),
    }


# ---------------------------------------------------------------------------
# Checks for single-value proposals ("parameters", such as cpp.ympe).
# ---------------------------------------------------------------------------

MAX_RATE_CHANGE_POINTS_PARAMETER = 0.5


# Returns True if a line contains the given text as a whole word or number
# (so "2026" matches "2026 | $74,600" but not "$2,026" or "20265").
def line_has_text(line, text):
    return re.search(r"(?<![\w,.])" + re.escape(text) + r"(?![\w])", line) is not None


# Checks that the proposal's source is in sources.yaml with the same address,
# year, target and data file, and that it lists this key with the same kind.
def check_parameter_source(proposal, sources):
    source = next((s for s in sources if s["id"] == proposal["source_id"]), None)
    if source is None:
        return Check("source_in_allowlist", False, f"source {proposal['source_id']} is not in sources.yaml")
    field = next((f for f in source.get("fields", []) if f["key"] == proposal["key"]), None)
    problems = []
    if source["url"] != proposal["source_url"]:
        problems.append("address differs from sources.yaml")
    if source["tax_year"] != proposal["tax_year"]:
        problems.append("tax year differs from sources.yaml")
    if source.get("target") != "parameters":
        problems.append("target differs from sources.yaml")
    if field is not None and field.get("file", source.get("file")) != proposal["file"]:
        problems.append("data file differs from sources.yaml")
    if field is None:
        problems.append(f"{proposal['key']} is not a field of this source")
    elif field["kind"] != proposal["kind"]:
        problems.append("kind differs from sources.yaml")
    if problems:
        return Check("source_in_allowlist", False, "; ".join(problems))
    return Check("source_in_allowlist", True, "source, address, year, file and field match sources.yaml")


# Checks the value itself: it changes something (or, for a confirmation,
# nothing), it is positive, and a rate is below 100%. An old value of None
# means a new entry, such as the new year's TFSA limit.
def check_parameter_integrity(proposal):
    new, old = proposal["new"], proposal["old"]
    same = old is not None and abs(float(new) - float(old)) < 1e-9
    if proposal.get("confirm") and not same:
        return Check("proposal_integrity", False, "a confirmation must not change the value")
    if same and not proposal.get("confirm"):
        return Check("proposal_integrity", False, "new value is the same as the old value")
    if new <= 0:
        return Check("proposal_integrity", False, "new value is not positive")
    if proposal["kind"] in ("percent", "decimal") and new >= 1:
        return Check("proposal_integrity", False, "a rate of 100% or more is not possible")
    return Check("proposal_integrity", True, "new value is valid and differs from old")


# Returns the value as it should be written on the page (5.95 for a rate
# stored as 0.0595, 74600 for an amount).
def written_value(proposal):
    stored = proposal["new"]
    return round(stored * 100, 4) if proposal["kind"] == "percent" else round(float(stored), 4)


# Checks that the value appears somewhere on the page (with or without a %).
def check_value_on_page(proposal, lines):
    written = written_value(proposal)
    for line in lines:
        amounts, percents = numbers_on_line(line)
        if written in amounts or written in percents:
            return Check("numbers_on_page", True, f"{written:g} appears on the page")
    return Check("numbers_on_page", False, f"{written:g} not found on the page")


# Returns the lines of one section of a page: from the first line that is
# exactly the start text (or, if none is, the first line containing it) up to
# the line before the end text (found the same way), or up to the next line
# starting with "Table " that is not the start line repeated. Returns all
# lines when no start text is given, and an empty list if it is not found.
def section_lines(lines, start=None, end=None):
    if not start:
        return lines
    stripped = [line.strip() for line in lines]

    def find(text, after):
        exact = [i for i in range(after, len(lines)) if stripped[i] == text]
        if exact:
            return exact[0]
        return next((i for i in range(after, len(lines)) if text in stripped[i]), None)

    first = find(start, 0)
    if first is None:
        return []
    if end:
        last = find(end, first + 1)
    else:
        last = next(
            (i for i in range(first + 1, len(lines)) if stripped[i].startswith("Table ") and start not in stripped[i]),
            None,
        )
    return lines[first: last if last is not None else len(lines)]


# Checks that the value sits inside its section of the page (if the field
# names one) and on a line together with the required text (by default the
# tax year, i.e. the right row of a one-row-per-year table; an empty text
# means any line of the section).
def check_value_same_line(proposal, lines, same_text, section=None, section_end=None):
    written = written_value(proposal)
    part = section_lines(lines, section, section_end)
    where = f" in section '{section}'" if section else ""
    if section and not part:
        return Check("rows_in_section", False, f"section '{section}' not found on the page")
    for line in part:
        amounts, percents = numbers_on_line(line)
        if (written in amounts or written in percents) and (not same_text or line_has_text(line, same_text)):
            target = f" on a line with '{same_text}'" if same_text else ""
            return Check("rows_in_section", True, f"{written:g} is{target}{where}")
    target = f" on any line with '{same_text}'" if same_text else ""
    return Check("rows_in_section", False, f"{written:g} is not{target}{where}")


# Compares the proposal with the independent second read of the same field.
# second_values is key -> number as written, or None if the read failed.
def check_second_read_value(proposal, second_values):
    if second_values is None:
        return Check("second_read_matches", False, "the second read failed")
    if proposal["key"] not in second_values:
        return Check("second_read_matches", False, "the second read did not find this value")
    seen = second_values[proposal["key"]]
    if abs(seen - written_value(proposal)) > 1e-6:
        return Check("second_read_matches", False, f"second read found {seen:g}, not {written_value(proposal):g}")
    return Check("second_read_matches", True, "second independent read found the same value")


# Soft check: flags an amount moving more than 15%, or a rate moving more than
# half a percentage point, since yearly updates are usually smaller.
def check_parameter_plausible(proposal):
    if proposal["old"] is None:
        return Check("plausible_change", True, "new entry with no earlier value to compare", SOFT)
    old, new = float(proposal["old"]), float(proposal["new"])
    if proposal["kind"] in ("percent", "decimal"):
        points = abs(new - old) * 100
        if points > MAX_RATE_CHANGE_POINTS_PARAMETER:
            return Check("plausible_change", False, f"rate moves {points:.2f} points", SOFT)
    elif old and abs(new - old) / old > MAX_LIMIT_CHANGE:
        return Check("plausible_change", False, f"amount moves {abs(new - old) / old:.0%}", SOFT)
    return Check("plausible_change", True, "change size is within normal yearly limits", SOFT)


# Runs every check on one parameter proposal and returns the outcome, in the
# same shape as verify_proposal(). data_files maps a file name to its data;
# second_values is the second read for this page (key -> number as written).
def verify_parameter_proposal(proposal, page_text, sources, data_files, second_values):
    from backend.ingestion.parameters import get_by_key, same_line_text

    source = next((s for s in sources if s["id"] == proposal["source_id"]), None)
    field = next((f for f in (source or {}).get("fields", []) if f["key"] == proposal["key"]), {})
    same_text = same_line_text(field, source) if source else str(proposal["tax_year"])
    lines = page_text.splitlines()
    checks = [
        check_parameter_source(proposal, sources),
        check_parameter_integrity(proposal),
        check_page_year(page_text, proposal["tax_year"]),
        check_value_on_page(proposal, lines),
        check_value_same_line(proposal, lines, same_text, field.get("section"), field.get("section_end")),
        check_second_read_value(proposal, second_values),
        check_parameter_plausible(proposal),
    ]
    try:
        stored = get_by_key(data_files[proposal["file"]], proposal["key"])
        is_stale = proposal["old"] is None or abs(float(stored) - float(proposal["old"])) > 1e-9
    except KeyError:
        is_stale = proposal["old"] is not None
    except TypeError:
        is_stale = True
    if is_stale:
        status = "stale"
    elif any(not c.passed and c.severity == HARD for c in checks):
        status = "rejected"
    elif any(not c.passed for c in checks):
        status = "flagged"
    else:
        status = "verified"
    return {
        "status": status,
        "checks": [asdict(c) for c in checks],
        "page_sha256": hashlib.sha256(page_text.encode("utf-8")).hexdigest(),
    }
