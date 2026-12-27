"""
These tests check guardrails.py without calling Gemini. Each test gives
check_question, check_answer or finalize_answer a small made-up answer and a
fake tool result, and checks that correct answers pass, rounded answers pass,
and invented numbers or links are caught. Run them with pytest
tests/test_guardrails.py.
"""

from backend.guardrails import BLOCKED_ANSWER, DISCLAIMER, check_answer, check_question, finalize_answer

# A fake tool result and user question shared by the tests below. The tool
# result looks like what calculate_tax_after_basic_personal_credit returns.
TOOL = (
    "{'total_tax_after_basic_personal_credit': 17712.26, 'average_rate': 0.2297, "
    "'sources': ['https://www.canada.ca/en/revenue-agency/current-year.html']}"
)
USER = "How much tax do I pay on $90,000 in Ontario?"


# An empty or blank question must be rejected before the agent runs.
def test_empty_question_rejected():
    assert check_question("   ")


# An answer that uses only the tool's numbers, the user's numbers, the rate as
# a percentage and the tool's link must pass with no problems.
def test_matching_answer_passes():
    answer = (
        "You pay $17,712.26 on $90,000 (about 22.97%). "
        "Source: https://www.canada.ca/en/revenue-agency/current-year.html"
    )
    assert check_answer(answer, [TOOL], [USER]) == []


# Rounded figures ($17,712 and 23%) must still pass.
def test_rounded_amount_passes():
    assert check_answer("About $17,712 in total, roughly 23%.", [TOOL], [USER]) == []


# A number that no tool returned ($18,400) must be reported, and the answer
# must be replaced with the blocked message.
def test_invented_number_blocked():
    problems = check_answer("You pay $18,400.", [TOOL], [USER])
    assert problems and finalize_answer("You pay $18,400.", problems) == BLOCKED_ANSWER


# A link that no tool returned must be reported.
def test_invented_link_blocked():
    assert check_answer("See https://example.com/tax", [TOOL], [USER])


# An answer that passes must end with the disclaimer.
def test_disclaimer_added():
    assert finalize_answer("ok", []).endswith(DISCLAIMER)


# The exact mistake Gemini made in testing: it wrote 17,112.26 instead of the
# tool's 17,712.26. The check must catch it.
def test_digit_typo_blocked():
    assert check_answer("You pay $17,112.26.", [TOOL], [USER])