"""Tests for example 01 — explicit-state-machine agent loop."""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("01_agent_state_machine")

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock  # noqa: E402


def _spec() -> list[dict]:
    return [
        {
            "name": "echo",
            "description": "Echo. Do NOT use for anything else.",
            "input_schema": {
                "type": "object", "additionalProperties": False,
                "properties": {"q": {"type": "string", "maxLength": 50}},
                "required": ["q"],
            },
        }
    ]


def _handlers():
    return {"echo": lambda args: {"isError": False, "data": args.get("q")}}


def _loop(client, **kw):
    return ex.AgentLoop(
        client=client, tools_spec=_spec(), tool_handlers=_handlers(),
        system="sys", **kw,
    )


def test_happy_path_end_turn_returns_text() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="hello")])
    assert _loop(client).run("hi") == "hello"


def test_tool_use_then_end_turn() -> None:
    client = FakeClaudeClient(script=[
        ScriptedResponse(content=[ToolUseBlock(id="t1", name="echo", input={"q": "x"})]),
        ScriptedResponse(text="done"),
    ])
    loop = _loop(client)
    assert loop.run("go") == "done"
    assert len(loop.trace) == 2
    assert loop.trace[0].stop_reason == "tool_use"
    assert loop.trace[0].tool_calls == ["echo"]
    assert loop.trace[1].stop_reason == "end_turn"


def test_refusal_raises_model_refused() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="no", stop_reason="refusal")])
    with pytest.raises(ex.ModelRefused):
        _loop(client).run("hi")


def test_unknown_stop_reason_raises() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="x", stop_reason="weird")])
    with pytest.raises(ex.UnexpectedStopReason):
        _loop(client).run("hi")


def test_max_tokens_raises() -> None:
    # Long text overflows; FakeClaudeClient sets stop_reason=max_tokens.
    client = FakeClaudeClient(script=[ScriptedResponse(text="x" * 10_000, output_tokens=99999)])
    with pytest.raises(ex.UnexpectedStopReason):
        _loop(client).run("hi")


def test_step_budget_exhaustion() -> None:
    # 5 tool-use responses in a row, max_steps=3 → exhaust.
    script = [
        ScriptedResponse(content=[ToolUseBlock(id=f"t{i}", name="echo", input={"q": "x"})])
        for i in range(5)
    ]
    client = FakeClaudeClient(script=script)
    with pytest.raises(ex.StepBudgetExceeded):
        _loop(client, max_steps=3).run("loop")


def test_deadline_exceeded() -> None:
    # Make the deadline impossibly small.
    client = FakeClaudeClient(script=[ScriptedResponse(text="x")])
    loop = _loop(client, deadline_seconds=0.0)
    # Sleep to ensure elapsed > 0 on entry.
    time.sleep(0.01)
    with pytest.raises(ex.DeadlineExceeded):
        loop.run("hi")


def test_unknown_tool_yields_envelope_then_loop_continues() -> None:
    client = FakeClaudeClient(script=[
        ScriptedResponse(content=[ToolUseBlock(id="t1", name="not_a_tool", input={})]),
        ScriptedResponse(text="ok"),
    ])
    loop = _loop(client)
    loop.run("go")
    # The tool_result block carries the invalid_input envelope.
    import json
    last_user_msg = client.calls[1]["messages"][-1]
    tr = last_user_msg["content"][0]
    assert tr["is_error"] is True
    payload = json.loads(tr["content"])
    assert payload["errorCategory"] == "invalid_input"


def test_trace_records_state_per_turn() -> None:
    client = FakeClaudeClient(script=[
        ScriptedResponse(content=[ToolUseBlock(id="t1", name="echo", input={"q": "x"})]),
        ScriptedResponse(text="done"),
    ])
    loop = _loop(client)
    loop.run("go")
    assert [ev.step for ev in loop.trace] == [0, 1]
    assert loop.trace[0].state == ex.AgentState.INSPECTING_RESPONSE
    assert loop.trace[-1].state == ex.AgentState.INSPECTING_RESPONSE
