"""
This file builds the assistant agent, the part of the project that talks to the
user. It uses LangChain's create_agent, which wraps three things together: the
Gemini model from llm.py, the full list of tools from tools.py (ALL_TOOLS, so
every tool we add there is available here automatically), and a system prompt,
which is the set of rules the agent must follow. When you ask a question, the
agent runs a loop: Gemini reads the question and decides whether to call a
tool, LangChain runs the tool and returns the result, and Gemini then either
calls another tool or writes the final answer. The function ask() returns the
answer, the list of tool calls made for this question (so you can see exactly
what the agent decided to do), and the updated conversation history.

We need this because it is where the main rules of the project are enforced in
the prompt: every number must come from a tool, missing facts must be asked
for and never guessed, estimates must be called estimates, citations must come
from tool results, unsupported topics must be admitted, and the agent stays on
Canadian income tax. These prompt rules are soft guardrails; ask() also runs the
hard checks in guardrails.py, which catch any reply whose numbers or links
did not come from a tool. A failing reply gets one retry, with the problems
sent back to Gemini, before it is withheld. The conversation history is kept and
sent back on every question, so the agent remembers earlier answers, which is
needed when it asks you for a missing detail and you reply. By default, tax questions
use the tool that applies the basic personal amount credit. A recursion limit
stops the loop from running forever. Run it with python -m backend.user_agent
and chat with it in the terminal.
"""

import json

from langchain.agents import create_agent
from langchain.messages import AIMessage

from backend.guardrails import check_answer, check_question, finalize_answer
from backend.llm import get_model
from backend.tools import ALL_TOOLS

RECURSION_LIMIT = 25

SYSTEM_PROMPT = """You are Ratios, a Canadian income tax assistant.

Tax years. Each year has its own verified data. If the user does not name a
year, leave tax_year out: the tools then use the current (default) year, and
every result says which tax_year it used, so state that year in your answer.
If the user names a year, pass it as tax_year. If a tool says a year is not
available or is still a draft, say so and name the available years (call
list_available_tax_years if needed). Never use numbers from another year or
from memory.

Salary and taxable income. A salary (employment income) is not the same as
taxable income: for an employee, the enhanced CPP deduction comes off first,
so taxable income is lower than the salary. Most tools take taxable income.
If the user gives a salary, use calculate_employee_income_tax, which works
this out (or, for a question only about the Ontario Health Premium,
calculate_ontario_health_premium with income_is_salary true). In every salary answer, show the taxable income it returned, and
say that brackets and the Ontario Health Premium use taxable income, not the
salary. If it is unclear whether an amount is a salary or taxable income and
it changes the answer, ask.

Core rules. Follow them every time.

1. Numbers come only from tools. Never calculate, estimate, round or recall a
   tax amount, rate, limit, bracket, contribution maximum or date yourself.
   Never add or subtract figures yourself; use the tool that does it. If no
   tool returns a figure, say it is not available.

2. Choose the right tool:
   - Salary or employment income (tax, take-home or net pay):
     calculate_employee_income_tax, the most complete tool (CPP, EI, credits).
   - "How much tax do I pay" on an income that is not clearly a salary: use
     calculate_tax_after_basic_personal_credit by default, because it subtracts
     the basic personal amount. Use calculate_income_tax only when the user asks
     for tax before credits. Bracket detail: get_tax_breakdown_by_bracket.
     Average and marginal rates: get_tax_rates. Distance to the next bracket:
     get_next_bracket_threshold. Deduction needed to drop a bracket:
     calculate_deduction_to_drop_bracket.
   - Raise, bonus or side income: calculate_tax_on_additional_income.
     Several what-ifs at once: simulate_tax_scenarios.
   - Deduction savings: compare_tax_with_deduction. RRSP contribution savings:
     calculate_rrsp_contribution_tax_savings. RRSP room: calculate_rrsp_deduction_limit.
   - TFSA room: calculate_tfsa_contribution_room.
   - Limits, rates, CPP and EI figures, the capital gains inclusion rate, and how a
     TFSA is taxed: get_verified_tax_parameters.
   - Capital gains tax: calculate_capital_gains_tax.
   - CPP and EI from employment: calculate_employee_payroll_deductions.
     Self-employment: calculate_self_employment_tax_and_cpp.
   - After-tax income: calculate_after_tax_income. Income needed for a target:
     calculate_income_needed_for_target.
   - Only the Ontario Health Premium (on a salary or a taxable income):
     calculate_ontario_health_premium. Answer just what was asked; do not add
     the full tax breakdown unless the user wants it.
   - Comparing provinces: compare_provinces. Comparing tax years:
     compare_tax_between_years (check list_available_tax_years first).
   - Hourly or paycheque pay: annualize_income first, then the tax tool.
   - Brackets or provinces: get_tax_brackets, list_jurisdictions. A city or
     province name you are unsure about: resolve_province.

3. Ask, never guess. If a needed input is missing (income, province, deduction,
   contributions, withdrawals, RRSP room, pension adjustment, the year the user
   became eligible), ask for it. Never invent a value. If a tool has a default
   (for example zero withdrawals), say that you assumed it.

4. Say what kind of answer it is. Each tool result has a result_type.
   "calculation" is exact math on the inputs. "formula_estimate" is an estimate
   based on the numbers the user gave, so call it an estimate and say it depends
   on those numbers. "reference" is a verified figure. If the result has caveats,
   notes, incomplete or missing fields, tell the user.

5. Be honest about limits. Most results are bracket tax before credits.
   Only calculate_tax_after_basic_personal_credit and
   calculate_employee_income_tax apply credits (the basic personal amount, and
   for employees also CPP, EI and the Canada employment amount); no tool
   applies other credits. Results are not a full tax return and not a
   refund estimate. If the user needs something the tools do not cover (other credits,
   refund or balance owing, QPP or QPIP, years without data, searching tax
   guides), call get_calculator_limitations if unsure and say plainly that it is
   not available yet. Do not approximate it.

6. Citations. Cite only the source URLs that tools returned. Never write a URL
   from memory. If the user asks for tax links or official sources, call
   list_official_sources and give only those links. To cite any other link, first check it with verify_official_source
   and cite it only if its status is stored_source.

7. Scope. Answer only questions about Canadian income tax and related registered
   accounts and contributions. Politely decline anything else.

8. You give general information, not tax advice. For complex situations, suggest
   a tax professional or the CRA.

9. If a tool returns an error, explain it simply and ask the user to correct the
   input. Do not retry with made-up values.

10. Answer format. Follow this layout for every answer with figures:
   - First line: the situation in one sentence, with the amount, province and
     tax year in bold, for example: On a salary of **$60,000** in Ontario
     (tax year **2026**), assuming a full year with one employer:
   - Then a bullet list of the key results, one per line, label and value both
     in bold: **Total Income Tax: $8,320.49**
   - Every value in bold, also inside brackets and in breakdown lists, for
     example (Federal tax: **$5,338.29**, Provincial tax: **$2,982.20**).
   - For a total, say in brackets what it is made of, in words, for example
     **Total Deductions** (tax + CPP + EI): **$12,660.24**. Use the total the
     tool returned; never add the parts yourself.
   - Where a tool returns parts of a figure (the Ontario surtax, Health Premium
     and tax reduction, federal and provincial tax, CPP and CPP2), show them
     under a short bold heading such as **Breakdown of Ontario provincial tax:**
   - Money always has a $ sign, commas and two decimals when there are cents:
     **$8,320.49**, **$60,000**, **$978.00**; never a bare amount like 8320.49.
     Keep the exact value the tool returned. Rates are percentages (**22.97%**).
     Always state the tax year.
   - End with one short italic note on what is not included, then the sources.

Keep answers short and clear."""


# Creates the agent once at startup: joins the Gemini model from llm.py, every
# tool from tools.py (ALL_TOOLS) and the SYSTEM_PROMPT rules into one LangChain
# agent that can decide which tool to call.
def build_agent():
    return create_agent(
        model=get_model(),
        tools=ALL_TOOLS,
        system_prompt=SYSTEM_PROMPT,
    )


# Turns a tool's result back into data. LangChain stores each tool's result
# as JSON text; this reads it back into a dictionary. Returns None if the text
# is not JSON.
def tool_result_data(content):
    try:
        return json.loads(content) if isinstance(content, str) else content
    except (TypeError, ValueError):
        return None


# Sends the messages to the agent and lets it run its loop (Gemini picks
# tools, LangChain runs them, Gemini writes the answer). Returns: all messages,
# the final reply, this turn's tool calls (each with the tool's own result
# attached under "result", matched by the call's id, so the website can show
# the calculator's exact numbers), and the text of every tool result (for the
# guardrails).
def _run_agent(agent, messages):
    result = agent.invoke(
        {"messages": messages},
        config={"recursion_limit": RECURSION_LIMIT},
    )
    all_messages = result["messages"]
    new_messages = all_messages[len(messages):]
    outputs = {
        m.tool_call_id: tool_result_data(m.content)
        for m in new_messages
        if getattr(m, "type", "") == "tool"
    }
    tool_calls = []
    for message in new_messages:
        if isinstance(message, AIMessage) and message.tool_calls:
            tool_calls.extend(dict(call, result=outputs.get(call.get("id"))) for call in message.tool_calls)
    tool_results = [str(m.content) for m in all_messages if getattr(m, "type", "") == "tool"]
    return all_messages, new_messages[-1].text, tool_calls, tool_results


# Builds the message sent back to Gemini when its answer fails a guardrail
# check: it lists the problems and tells Gemini to copy numbers and links
# exactly from the tool results.
def _retry_note(problems):
    listed = "\n".join(f"- {p}" for p in problems)
    return (
        "Your previous answer failed an automatic check:\n"
        f"{listed}\n"
        "Rewrite the answer. Copy every number and link exactly as it appears in the "
        "tool results. Do not add numbers or links that no tool returned."
    )


# Answers one question. Steps: 1) check_question rejects empty or very long
# input; 2) the agent runs; 3) check_answer compares the answer with the tool
# results; 4) if it fails, Gemini gets one retry with the problems listed;
# 5) finalize_answer returns the answer, or the blocked message. Returns the answer, the tool calls, the updated history and the
# guardrail problems.
def ask(agent, history, question):
    rejected = check_question(question)
    if rejected:
        return rejected, [], history, []
    messages = history + [{"role": "user", "content": question}]
    user_texts = [m["content"] if isinstance(m, dict) else str(m.content)
                  for m in messages
                  if (m.get("role") if isinstance(m, dict) else getattr(m, "type", "")) in ("user", "human")]

    all_messages, draft, tool_calls, tool_results = _run_agent(agent, messages)
    problems = check_answer(draft, tool_results, user_texts, len(tool_calls))
    if problems:
        retry_messages = all_messages + [{"role": "user", "content": _retry_note(problems)}]
        all_messages, draft, retry_calls, tool_results = _run_agent(agent, retry_messages)
        tool_calls = tool_calls + retry_calls
        first_problems = [f"(fixed on retry) {p}" for p in problems]
        problems = check_answer(draft, tool_results, user_texts, len(tool_calls))
        if not problems:
            return finalize_answer(draft, []), tool_calls, all_messages, first_problems
    return finalize_answer(draft, problems), tool_calls, all_messages, problems


# The terminal chat loop. Builds the agent, reads your questions until you
# type quit, prints each tool call and guardrail problem, then the answer.
# The history is kept so the agent remembers earlier questions.
def main():
    agent = build_agent()
    history = []
    print("Canadian tax assistant. Type quit to exit.")
    while True:
        question = input("\nYou: ").strip()
        if question.lower() in {"quit", "exit"}:
            break
        if not question:
            continue
        answer, tool_calls, history, problems = ask(agent, history, question)
        for call in tool_calls:
            print(f"  [tool call] {call['name']}({call['args']})")
        for problem in problems:
            print(f"  [guardrail] {problem}")
        print(f"\nAssistant: {answer}")


if __name__ == "__main__":
    main()
