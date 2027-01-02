"""
These tests check that the assistant attaches each tool's own result to its
tool call, matched by the call's id, without calling Gemini: a fake agent
returns a ready-made conversation. They also check that tool results written
as JSON text are read back into data. Run them with
pytest tests/test_tool_results.py.
"""

import json

import pytest

pytest.importorskip("langchain")
from langchain.messages import AIMessage, HumanMessage, ToolMessage

from backend.Agents import user_agent


# A stand-in agent: whatever it is asked, it returns the question plus a tool
# call, that tool's JSON result, and a final answer.
class FakeAgent:
    def invoke(self, state, config=None):
        call = {"name": "calculate_income_tax", "args": {"income": 90000}, "id": "call-1"}
        return {
            "messages": state["messages"]
            + [
                AIMessage(content="", tool_calls=[call]),
                ToolMessage(content=json.dumps({"total_tax": 17033.56}), tool_call_id="call-1"),
                AIMessage(content="Your tax is $17,033.56."),
            ]
        }


# JSON text becomes data; anything else becomes None.
def test_tool_result_data():
    assert user_agent.tool_result_data('{"a": 1}') == {"a": 1}
    assert user_agent.tool_result_data("not json") is None


# Each tool call gets the result with the same id.
def test_results_attached_to_calls():
    _, answer, calls, _ = user_agent._run_agent(FakeAgent(), [HumanMessage(content="tax on 90000?")])
    assert answer == "Your tax is $17,033.56."
    assert calls[0]["name"] == "calculate_income_tax"
    assert calls[0]["result"] == {"total_tax": 17033.56}
