"""
This file holds the hard guardrails: checks written in code that run before and
after the agent, so the most important rules no longer depend on Gemini
obeying the system prompt. check_question() runs before the agent and rejects
empty or very long input. check_answer() runs after the agent has written its
reply and compares that reply with the tool results of the same turn. Every
dollar amount, large number and percentage in the reply must match a number
that a tool returned or that the user typed (small rounding is allowed, and a
rate of 0.2297 matches "22.97%"). Every link in the reply must appear in a tool
result. The number of tool calls is capped. If any check fails, the reply is
withheld and replaced with a safe message, and the problems are returned so you
can see exactly what was caught. Every reply that passes gets a short
disclaimer.

We need this because the prompt only asks Gemini to behave. A tax assistant
that shows a made-up number or a made-up citation is the worst failure, and a
code check catches it even when the model ignores its instructions. The checks
are plain text matching, so they are deliberately simple and strict. Small
whole numbers under 100 that are not percentages (list numbers, ages, counts)
are not checked, and topic scope is still handled by the prompt, because a
keyword filter would block too many real tax questions.
"""

import re

MAX_QUESTION_CHARS = 2000
MAX_TOOL_CALLS = 8
DOLLAR_TOLERANCE = 1.0
SMALL_TOLERANCE = 0.051

DISCLAIMER = "General information only, not tax advice. Check with the CRA or a tax professional."
BLOCKED_ANSWER = (
    "I could not verify every figure or link in my answer against the calculator "
    "results, so I did not show it. Please ask again or rephrase the question."
)

NUMBER_PATTERN = re.compile(r"\d[\d,]*(?:\.\d+)?\s*%?")
URL_PATTERN = re.compile(r"https?://[^\s)\]>\"'`,]+")


# Runs BEFORE the agent. Checks that the user's question is not empty and not
# longer than MAX_QUESTION_CHARS. Returns a message to show the user if the
# question is rejected, or None if the question is fine.
def check_question(question):
    text = question.strip() if isinstance(question, str) else ""
    if not text:
        return "Please type a question."
    if len(text) > MAX_QUESTION_CHARS:
        return f"Please keep the question under {MAX_QUESTION_CHARS} characters."
    return None


# Finds every number in a piece of text, such as "$17,712.26", "90,000" or
# "22.97%". Removes commas and the % sign and returns a list of
# (value, is_percent) pairs, for example (17712.26, False) and (22.97, True).
def extract_numbers(text):
    values = []
    for match in NUMBER_PATTERN.finditer(text):
        raw = match.group().strip()
        is_percent = raw.endswith("%")
        digits = raw.rstrip("%").strip().rstrip(",").replace(",", "")
        try:
            values.append((float(digits), is_percent))
        except ValueError:
            continue
    return values


# Finds every web link (http or https) in a piece of text and returns them as a
# set, with trailing punctuation removed so "page.html." matches "page.html".
def extract_urls(text):
    return {url.rstrip(".;:/") for url in URL_PATTERN.findall(text)}


# Builds the set of numbers the answer is allowed to use: every number found in
# the tool results and in the user's own messages. A rate below 1 (like 0.2297)
# is also added as a percentage (22.97) because answers usually show rates as %.
def _allowed_numbers(sources):
    allowed = set()
    for text in sources:
        for value, _ in extract_numbers(text):
            allowed.add(value)
            if 0 < value < 1:
                allowed.add(round(value * 100, 4))
    return allowed


# Checks if one number from the answer matches an allowed number. Amounts of
# 100 or more may differ by up to 1 (so $17,712 matches 17712.26 after
# rounding); smaller values such as percentages may differ by about 0.05.
def _is_supported(value, allowed):
    tolerance = DOLLAR_TOLERANCE if value >= 100 else SMALL_TOLERANCE
    return any(abs(value - a) <= tolerance for a in allowed)


# Runs AFTER the agent. Compares Gemini's answer with the tool results of the
# conversation and returns a list of problems (empty means the answer passed):
# too many tool calls, any number not found in a tool result or the user's
# messages (small whole numbers under 100 are skipped), and any link that no
# tool returned.
def check_answer(answer, tool_results, user_texts, tool_call_count=0):
    problems = []
    if tool_call_count > MAX_TOOL_CALLS:
        problems.append(f"Too many tool calls ({tool_call_count}, limit {MAX_TOOL_CALLS}).")

    allowed = _allowed_numbers(list(tool_results) + list(user_texts))
    for value, is_percent in extract_numbers(answer):
        if not is_percent and value < 100 and value == int(value):
            continue
        if not _is_supported(value, allowed):
            shown = f"{value:g}%" if is_percent else f"{value:,.2f}"
            problems.append(f"Number not found in any tool result: {shown}")

    tool_urls = set()
    for text in tool_results:
        tool_urls |= extract_urls(text)
    for url in extract_urls(answer):
        if url not in tool_urls:
            problems.append(f"Link not returned by any tool: {url}")

    return problems


# Decides what the user sees. If there are problems, the answer is replaced
# with BLOCKED_ANSWER. Otherwise the answer is returned with the disclaimer
# added at the end (only once).
def finalize_answer(answer, problems):
    if problems:
        return BLOCKED_ANSWER
    if DISCLAIMER in answer:
        return answer
    return f"{answer}\n\n{DISCLAIMER}"