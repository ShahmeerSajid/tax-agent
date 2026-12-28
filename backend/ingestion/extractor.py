"""
This file is the second piece of the ingestion agent: it asks Gemini to read
the clean text of a page (from fetcher.py) and copy out the tax brackets in a
fixed format. We use LangChain's with_structured_output, which forces Gemini to
answer with an object that matches our Pydantic classes below (a tax year and,
for each jurisdiction, a list of brackets), instead of free text we would have
to parse. Gemini only copies what is written: dollar limits exactly as shown
and rates as the percent shown on the page (for example 20.5). Python then
converts the percent to a decimal (0.205), so Gemini does no math at all.

We need this because a page's wording and layout can change, and a language
model can still find "the federal brackets" in new wording where fixed parsing
rules would break. Because a model can also misread, nothing here changes our
data: the result is checked in code (brackets must go up in order, the last
one must have no upper limit, rates must be between 0% and 100%) and anything
odd is returned as a warning. Gemini is also asked to list, separately, any
upcoming or mid-year change the page only mentions in a sentence; those are
shown to you as notices and never become proposals. Agent 2 uses second_read() for an independent
second copy of one jurisdiction, checks every number against the page text,
and you approve each change.
"""

from pydantic import BaseModel, Field

from backend.llm import get_model, get_verify_model

INSTRUCTIONS = """You copy Canadian income tax brackets from an official page.
Rules:
- Use ONLY the page text below. Never use your own knowledge.
- tax_year: the tax year the page's rates are for, as written on the page.
- For each requested jurisdiction, list every bracket from lowest to highest.
- up_to: the upper dollar limit of the bracket exactly as written, without $ or
  commas (for example 58523). Use null for the top bracket.
- rate_percent: the rate exactly as written, as a percent number (for example
  14 or 20.5). Do not convert it.
- If a jurisdiction is not on the page, leave it out. Never guess a number.
- announced_changes: if the page mentions any upcoming, proposed, future or
  mid-year change to these rates or amounts (for example "will change on
  July 1" or "proposed for 2027"), describe each one in one short sentence,
  with its effective date if given. Use an empty list if there are none. Do
  NOT use these to fill the other fields.
Requested jurisdictions: {jurisdictions}
Codes: federal, NL, PE, NS, NB, QC, ON, MB, SK, AB, BC, YT, NT, NU.

Page text:
{page_text}"""


class ExtractedBracket(BaseModel):
    up_to: float | None = Field(description="Upper dollar limit as written; null for the top bracket.")
    rate_percent: float = Field(description="Rate as the percent written on the page, e.g. 20.5.")


class ExtractedJurisdiction(BaseModel):
    code: str = Field(description="Jurisdiction code such as federal, ON or QC.")
    brackets: list[ExtractedBracket]


class ExtractedPage(BaseModel):
    tax_year: int = Field(description="Tax year the rates on the page are for.")
    jurisdictions: list[ExtractedJurisdiction]
    announced_changes: list[str] = Field(
        default_factory=list,
        description="Upcoming, proposed or mid-year changes mentioned on the page, one short sentence each.",
    )


class SingleJurisdictionRead(BaseModel):
    tax_year: int = Field(description="Tax year of the rates in the table that was read.")
    brackets: list[ExtractedBracket] = Field(description="Brackets of the one requested jurisdiction, lowest first.")


SECOND_READ_INSTRUCTIONS = """Read one table from the official Canadian tax page below.
Find the income tax table for: {name}. Ignore every other jurisdiction.
For each row of that table, from the lowest income to the highest, give:
- up_to: the highest income in that row, as the digits on the page without $
  or commas, or null if the row has no upper end;
- rate_percent: the percent shown in that row, copied as written (do not
  divide or round).
Also give tax_year: the year those rates apply to, as written on the page.
Copy only what is on the page. If the table is not there, return no brackets.

Page:
{page_text}"""


# Sends the page text to Gemini with the copying rules and returns an
# ExtractedPage object (tax year plus brackets for each jurisdiction found).
def extract_brackets(page_text, jurisdictions):
    model = get_model().with_structured_output(ExtractedPage)
    prompt = INSTRUCTIONS.format(jurisdictions=", ".join(jurisdictions), page_text=page_text)
    return model.invoke(prompt)


# Second, independent read used by Agent 2: asks a different Gemini model
# (see get_verify_model), with a different prompt and for one jurisdiction only, to copy that jurisdiction's table.
# Returns (tax_year, brackets in our JSON format) so it can be compared with
# the proposal.
def second_read(page_text, name):
    model = get_verify_model().with_structured_output(SingleJurisdictionRead)
    result = model.invoke(SECOND_READ_INSTRUCTIONS.format(name=name, page_text=page_text))
    return result.tax_year, to_rule_brackets(result.brackets)


# Converts Gemini's copied brackets into our JSON format: percent becomes a
# decimal (20.5 -> 0.205) and dollar limits become whole numbers.
def to_rule_brackets(extracted_brackets):
    return [
        {
            "up_to": None if b.up_to is None else int(round(b.up_to)),
            "rate": round(b.rate_percent / 100, 6),
        }
        for b in extracted_brackets
    ]


# Checks that a bracket list makes sense: not empty, limits going up, only the
# last bracket without a limit, and every rate between 0 and 1. Returns a list
# of problems (empty means the list looks valid).
def bracket_problems(brackets):
    if not brackets:
        return ["no brackets found"]
    problems = []
    limits = [b["up_to"] for b in brackets[:-1]]
    if any(limit is None for limit in limits):
        problems.append("a bracket other than the last has no upper limit")
    elif limits != sorted(limits) or len(set(limits)) != len(limits):
        problems.append("bracket limits are not strictly increasing")
    if brackets[-1]["up_to"] is not None:
        problems.append("the top bracket should have no upper limit")
    if any(not 0 < b["rate"] < 1 for b in brackets):
        problems.append("a rate is outside 0% to 100%")
    return problems
