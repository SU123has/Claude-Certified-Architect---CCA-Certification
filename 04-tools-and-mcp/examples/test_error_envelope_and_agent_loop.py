"""Tests for example 02 — error envelope + agent loop."""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("02_error_envelope_and_agent_loop")

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock  # noqa: E402


# --- envelope helpers ------------------------------------------------------ #


def test_ok_envelope_is_not_error() -> None:
    assert ex.ok({"x": 1}) == {"isError": False, "data": {"x": 1}}


def test_err_default_retryability_table() -> None:
    e = ex.err("rate_limited", "slow down", retry_after_seconds=2)
    assert e["isError"] is True
    assert e["errorCategory"] == "rate_limited"
    assert e["isRetryable"] is True
    assert e["retryAfterSeconds"] == 2

    e2 = ex.err("invalid_input", "bad")
    assert e2["isRetryable"] is False

    e3 = ex.err("permission_denied", "no")
    assert e3["isRetryable"] is False


def test_err_includes_request_id_in_context() -> None:
    e = ex.err("internal_error", "x")
    assert "request_id" in e["context"]


# --- wrapper --------------------------------------------------------------- #


def test_wrapper_converts_value_error_to_invalid_input() -> None:
    def impl(args):
        raise ValueError("bad arg")

    out = ex.tool_wrapper("t", impl)({})
    assert out["isError"] is True
    assert out["errorCategory"] == "invalid_input"
    assert out["isRetryable"] is False


def test_wrapper_converts_rate_limited_with_retry_after() -> None:
    def impl(args):
        raise ex.RateLimited(retry_after=5)

    out = ex.tool_wrapper("t", impl)({})
    assert out["errorCategory"] == "rate_limited"
    assert out["isRetryable"] is True
    assert out["retryAfterSeconds"] == 5


def test_wrapper_passes_success_through() -> None:
    out = ex.tool_wrapper("t", lambda args: {"result": 1})({})
    assert out == {"isError": False, "data": {"result": 1}}


def test_wrapper_converts_unknown_exception_to_internal_error() -> None:
    def impl(args):
        raise RuntimeError("boom")

    out = ex.tool_wrapper("t", impl)({})
    assert out["errorCategory"] == "internal_error"


# --- agent loop ------------------------------------------------------------ #


def _make_tools_spec() -> list[dict]:
    return [
        {
            "name": "search_invoices",
            "description": "Search invoices. Do NOT use for billing accounts.",
            "input_schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"query": {"type": "string", "maxLength": 200}},
                "required": ["query"],
            },
        }
    ]


def test_loop_returns_text_when_model_says_end_turn() -> None:
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(content=[ToolUseBlock(id="t1", name="search_invoices", input={"query": "a"})]),
            ScriptedResponse(text="Found 1 invoice."),
        ]
    )

    def search(args):
        return [{"id": "INV-1"}]

    loop = ex.AgentLoop(
        client=client,
        tools_spec=_make_tools_spec(),
        tool_handlers={"search_invoices": ex.tool_wrapper("search_invoices", search)},
        system="sys",
    )
    answer = loop.run("find invoices")
    assert answer == "Found 1 invoice."
    assert len(client.calls) == 2  # one tool call + one final


def test_loop_posts_tool_result_with_envelope_json() -> None:
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(content=[ToolUseBlock(id="t1", name="search_invoices", input={"query": "x"})]),
            ScriptedResponse(text="done"),
        ]
    )

    def search(args):
        return [{"id": "INV-1"}]

    loop = ex.AgentLoop(
        client=client,
        tools_spec=_make_tools_spec(),
        tool_handlers={"search_invoices": ex.tool_wrapper("search_invoices", search)},
        system="sys",
    )
    loop.run("find x")

    # The second LLM call's messages should end with a user/tool_result block.
    second_call_messages = client.calls[1]["messages"]
    last = second_call_messages[-1]
    assert last["role"] == "user"
    tool_result = last["content"][0]
    assert tool_result["type"] == "tool_result"
    assert tool_result["tool_use_id"] == "t1"
    assert tool_result["is_error"] is False
    payload = json.loads(tool_result["content"])
    assert payload["data"] == [{"id": "INV-1"}]


def test_loop_marks_tool_result_is_error_when_envelope_is_error() -> None:
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(content=[ToolUseBlock(id="t1", name="search_invoices", input={"query": ""})]),
            ScriptedResponse(text="sorry"),
        ]
    )

    def search(args):
        if not args.get("query"):
            raise ValueError("empty query")
        return []

    loop = ex.AgentLoop(
        client=client,
        tools_spec=_make_tools_spec(),
        tool_handlers={"search_invoices": ex.tool_wrapper("search_invoices", search)},
        system="sys",
    )
    loop.run("find")

    tool_result = client.calls[1]["messages"][-1]["content"][0]
    assert tool_result["is_error"] is True
    payload = json.loads(tool_result["content"])
    assert payload["errorCategory"] == "invalid_input"


def test_loop_raises_when_unknown_tool_called() -> None:
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(content=[ToolUseBlock(id="t1", name="nope", input={})]),
            ScriptedResponse(text="x"),
        ]
    )
    loop = ex.AgentLoop(
        client=client,
        tools_spec=_make_tools_spec(),
        tool_handlers={},  # nothing registered
        system="sys",
    )
    # Unknown tool isn't fatal at the loop level: it surfaces as an
    # error-envelope tool_result; the model then ends the turn. So no raise.
    loop.run("x")
    tool_result = client.calls[1]["messages"][-1]["content"][0]
    payload = json.loads(tool_result["content"])
    assert payload["errorCategory"] == "invalid_input"


def test_loop_terminates_on_max_steps() -> None:
    # Model keeps demanding tool calls; tool keeps succeeding; eventually
    # we hit max_steps and raise.
    script = []
    for i in range(6):
        script.append(ScriptedResponse(content=[ToolUseBlock(id=f"t{i}", name="search_invoices", input={"query": "x"})]))
    client = FakeClaudeClient(script=script)

    loop = ex.AgentLoop(
        client=client,
        tools_spec=_make_tools_spec(),
        tool_handlers={"search_invoices": ex.tool_wrapper("search_invoices", lambda a: [])},
        system="sys",
        max_steps=3,
    )
    with pytest.raises(ex.AgentLoopError):
        loop.run("loop forever")
