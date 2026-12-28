"""
This file extends the ingestion agent from brackets to single values
("parameters") such as the CPP maximum pensionable earnings, the EI premium
rate, the RRSP dollar limit or the TFSA annual limit. Each value we watch is
listed in data/sources.yaml as a field: a key (where it lives in our data, for
example cpp.ympe in tax_parameters_2026.json), a label that tells Gemini what
to look for, a kind ("amount" for dollars, "percent" for rates) and the text
that must appear on the same line of the page (by default the tax year, since
CRA tables have one row per year).

It holds four things: helpers to read and write a value by its key, the
Gemini extraction (and an independent second read with different wording),
the comparison with our stored data that turns differences into changes, and
the conversion between how a value is written on the page and how we store
it. The first read also lists any upcoming or mid-year change the page only
mentions in a sentence; those become notices for you, never proposals. Gemini only copies numbers as written (5.95 for a rate, 74600 for an
amount); Python converts a percent to a decimal (0.0595). As with brackets,
nothing here writes data: changes become proposals that Agent 2 checks and you
approve.
"""

from pydantic import BaseModel, Field

from backend.common import get_parameters
from backend.credits import load_credits
from backend.llm import get_model, get_verify_model

DATA_FILES = ("tax_parameters", "tax_credits")
PERCENT, AMOUNT, DECIMAL = "percent", "amount", "decimal"
RATE_KINDS = (PERCENT, DECIMAL)

FIRST_READ = """You copy official Canadian tax figures from the page below.
For each field, find the value described by its label and copy the number
exactly as written, without $ signs or commas (for example 74600 or 5.95).
For a percent or a rate, copy the number exactly as shown (5.95 or 0.0475),
never divide or multiply it.
If a field is not clearly on the page, set found to false and value to 0.
Never use your own knowledge and never guess.
- announced_changes: if the page mentions any upcoming, proposed, future or
  mid-year change to these rates or amounts (for example "will change on
  July 1" or "proposed for 2027"), describe each one in one short sentence,
  with its effective date if given. Use an empty list if there are none. Do
  NOT use these to fill the other fields.

Fields (key: label):
{fields}

Page text:
{page_text}"""

SECOND_READ = """Look carefully at this official Canadian government page.
Answer each question below with the number printed on the page, written
without $ or thousands separators, and exactly as shown (no rounding, and a
rate stays as printed, e.g. 1.63). Use found = false when the page does not
clearly answer the question. Use only the page.

Questions (key: what to find):
{fields}

Page:
{page_text}"""


class ExtractedValue(BaseModel):
    key: str = Field(description="The field key, copied exactly from the list.")
    found: bool = Field(description="True only if the value is clearly on the page.")
    value: float = Field(description="The number as written on the page, without $ or commas.")


class ExtractedValues(BaseModel):
    values: list[ExtractedValue]
    announced_changes: list[str] = Field(
        default_factory=list,
        description="Upcoming, proposed or mid-year changes mentioned on the page, one short sentence each.",
    )


# Loads the data files a parameter can live in, by name, for one tax year
# (the default year when none is given). A draft year is refused unless
# allow_draft is True.
def load_data_files(year=None, allow_draft=False):
    return {
        "tax_parameters": get_parameters(year, allow_draft),
        "tax_credits": load_credits(year=year, allow_draft=allow_draft),
    }


# Returns (rules, data files) for one tax year as the agents need them: always
# from the JSON files (the files the agents write to), drafts included, and
# loading each year only once per run (cache is a dictionary kept by the
# caller). Raises ValueError if the year has no data files yet.
def data_for_year(year, cache):
    from backend.calculator import load_rules

    if year not in cache:
        cache[year] = (load_rules(year=year, allow_draft=True), load_data_files(year, allow_draft=True))
    return cache[year]


# Reads a value from nested data by a dotted key such as "cpp.ympe",
# "rrsp.dollar_limit_by_year.2026" or "ontario.health_premium.0.cap" (a number
# picks an item of a list). Raises KeyError if it does not exist.
def get_by_key(data, key):
    value = data
    for part in key.split("."):
        if isinstance(value, list):
            if not part.isdigit() or int(part) >= len(value):
                raise KeyError(key)
            value = value[int(part)]
        elif isinstance(value, dict) and part in value:
            value = value[part]
        else:
            raise KeyError(key)
    return value


# Returns True if a missing key may be created: only a new year inside a
# "by year" table, such as tfsa.annual_limit_by_year.2027, where every
# existing key is a year. Any other missing key is treated as a typo.
def can_create(data, key):
    parts = key.split(".")
    if len(parts) < 2 or not parts[-1].isdigit() or len(parts[-1]) != 4:
        return False
    try:
        parent = get_by_key(data, ".".join(parts[:-1]))
    except KeyError:
        return False
    return isinstance(parent, dict) and bool(parent) and all(k.isdigit() for k in parent)


# Writes a value into nested data at a dotted key. The key must already
# exist, so a typo can never create a new field; with create=True a new year
# may be added to a "by year" table (see can_create).
def set_by_key(data, key, value, create=False):
    parts = key.split(".")
    parent = get_by_key(data, ".".join(parts[:-1])) if len(parts) > 1 else data
    last = parts[-1]
    if isinstance(parent, list):
        if not last.isdigit() or int(last) >= len(parent):
            raise KeyError(key)
        parent[int(last)] = value
        return
    if last not in parent and not (create and can_create(data, key)):
        raise KeyError(key)
    parent[last] = value


# Converts a number as written on the page into how we store it: a percent
# such as 5.95 becomes 0.0595; a decimal rate (written 0.0475 on the page)
# stays as it is; an amount stays as it is (whole numbers become int, so
# 74600.0 is stored as 74600).
def to_stored(kind, written):
    if kind == PERCENT:
        return round(written / 100, 6)
    if kind == DECIMAL:
        return round(written, 6)
    return int(written) if float(written).is_integer() else round(written, 2)


# Converts a stored value back to how it is written on the page (0.0595 ->
# 5.95 for a percent; decimals and amounts unchanged), so it can be searched
# for in the page text.
def as_written(kind, stored):
    return round(stored * 100, 4) if kind == PERCENT else round(float(stored), 4)


# Returns the data file a field is stored in: its own "file" if it has one,
# otherwise the source's file.
def field_file(field, source):
    return field.get("file", source["file"])


# Returns the text that must appear on the same line as a field's value: the
# field's own same_line if set (an empty text means no line requirement, for
# values that only need to be inside their section), otherwise the source's
# tax year.
def same_line_text(field, source):
    return str(field.get("same_line", source["tax_year"]))


# Formats the field list for a prompt, one "key: label" per line.
def _field_list(fields):
    return "\n".join(f"- {f['key']}: {f['label']}" for f in fields)


# First read (Agent 1): asks Gemini to copy every field's value from the page.
# Returns (values, notices): a dictionary key -> number as written for the
# fields it found, and the list of upcoming or mid-year changes the page
# mentions (shown to you, never turned into proposals).
def extract_parameters(page_text, fields):
    model = get_model().with_structured_output(ExtractedValues)
    result = model.invoke(FIRST_READ.format(fields=_field_list(fields), page_text=page_text))
    return {v.key: v.value for v in result.values if v.found}, list(result.announced_changes)


# Second, independent read (Agent 2) with different wording and a different
# Gemini model (see get_verify_model). Same return shape.
def second_read_parameters(page_text, fields):
    model = get_verify_model().with_structured_output(ExtractedValues)
    result = model.invoke(SECOND_READ.format(fields=_field_list(fields), page_text=page_text))
    return {v.key: v.value for v in result.values if v.found}


# Returns True if two stored values are equal, allowing for tiny rounding.
def same_value(a, b):
    return abs(float(a) - float(b)) < 1e-9


# Compares the values read from one page with our stored data. Returns
# (changes, warnings). A field that was not found, has an impossible value or
# points to a key we do not have becomes a warning and nothing changes. A
# missing new year in a "by year" table (for example the TFSA limit of the
# year being built) becomes a change with old = None. With confirm=True (used
# while a new year is a draft), a value that did not change also becomes a
# "confirmation" (confirm: True, new equal to old), so Agent 2 can check it
# against the page before the year is finalized.
def compare_parameters(source, extracted, data_files, confirm=False):
    changes, warnings = [], []
    for field in source["fields"]:
        key, kind, file = field["key"], field["kind"], field_file(field, source)
        data = data_files[file]
        if data["tax_year"] != source["tax_year"]:
            warnings.append(f"{source['id']}: {file} is for {data['tax_year']}, source expects {source['tax_year']}.")
            continue
        if key not in extracted:
            warnings.append(f"{source['id']}: {key} not found on the page; stored value kept.")
            continue
        new = to_stored(kind, extracted[key])
        if new <= 0 or (kind in RATE_KINDS and new >= 1):
            warnings.append(f"{source['id']}: {key} read as {extracted[key]}, which is not possible; stored value kept.")
            continue
        try:
            old = get_by_key(data, key)
        except KeyError:
            if not can_create(data, key):
                warnings.append(f"{source['id']}: {key} does not exist in {file}; check sources.yaml.")
                continue
            old = None
        unchanged = old is not None and same_value(old, new)
        if unchanged and not confirm:
            continue
        change = {
            "source_id": source["id"],
            "source_url": source["url"],
            "tax_year": source["tax_year"],
            "target": "parameter",
            "file": file,
            "key": key,
            "kind": kind,
            "old": old,
            "new": new,
        }
        if unchanged:
            change["confirm"] = True
        changes.append(change)
    return changes, warnings
