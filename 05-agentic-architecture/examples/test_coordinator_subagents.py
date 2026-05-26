"""Tests for example 03 — coordinator + subagents."""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("03_coordinator_subagents")

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse  # noqa: E402


def _sa(name: str, text: str, *, delay: float = 0.0) -> ex.SubAgent:
    def handler(call_args):
        if delay:
            time.sleep(delay)
        return ScriptedResponse(text=text)
    return ex.SubAgent(
        name=name,
        client=FakeClaudeClient(handler=handler),
        system=f"You are {name}.",
    )


def test_fan_out_returns_results_in_dispatch_order() -> None:
    coord = ex.Coordinator(subagents={
        "a": _sa("a", "a-result"),
        "b": _sa("b", "b-result"),
        "c": _sa("c", "c-result"),
    })
    out = coord.fan_out([("a", "do a"), ("b", "do b"), ("c", "do c")])
    assert [r["summary"] for r in out] == ["a-result", "b-result", "c-result"]
    assert all(not r["isError"] for r in out)


def test_unknown_subagent_yields_invalid_input_envelope() -> None:
    coord = ex.Coordinator(subagents={"a": _sa("a", "x")})
    out = coord.fan_out([("a", "x"), ("nope", "y")])
    assert out[0]["isError"] is False
    assert out[1]["isError"] is True
    assert out[1]["errorCategory"] == "invalid_input"


def test_fan_out_runs_in_parallel() -> None:
    # Three subagents that each sleep 0.2s. Parallel wall-clock should be
    # ~0.2s, not 0.6s.
    coord = ex.Coordinator(subagents={
        "a": _sa("a", "a", delay=0.2),
        "b": _sa("b", "b", delay=0.2),
        "c": _sa("c", "c", delay=0.2),
    }, max_workers=3)
    t0 = time.monotonic()
    out = coord.fan_out([("a", "x"), ("b", "x"), ("c", "x")])
    elapsed = time.monotonic() - t0
    assert all(r["isError"] is False for r in out)
    # Allow some slack for thread startup; comfortably less than 0.5.
    assert elapsed < 0.5, f"expected parallel ~0.2s, got {elapsed:.2f}s"


def test_deadline_propagation_passes_remaining_budget() -> None:
    # Build a subagent that does a tool_use loop, giving it many chances to
    # check the deadline. With an aggressive coordinator deadline, the
    # subagent's loop should see remaining<=0 on a later iteration and bail.
    from lib.anthropic_client import ToolUseBlock

    def slow_handler(call_args):
        # Each model call sleeps 0.05s; with deadline 0.10s the third
        # iteration must see deadline exceeded.
        time.sleep(0.05)
        return ScriptedResponse(content=[ToolUseBlock(id="t", name="echo", input={})])

    sa = ex.SubAgent(
        name="slow",
        client=FakeClaudeClient(handler=slow_handler),
        system="x",
        tools_spec=[{
            "name": "echo",
            "description": "echo. Do NOT use for anything but this test.",
            "input_schema": {"type": "object", "additionalProperties": False, "properties": {}},
        }],
        tool_handlers={"echo": lambda a: {"isError": False, "data": None}},
        max_steps=20,
    )
    coord = ex.Coordinator(subagents={"slow": sa}, deadline_seconds=0.10)
    out = coord.fan_out([("slow", "go")])
    assert out[0]["isError"] is True
    assert out[0]["errorCategory"] == "timeout"


def test_aggregate_splits_successes_and_failures() -> None:
    results = [
        {"subagent": "a", "isError": False, "summary": "ok"},
        {"subagent": "b", "isError": True, "errorCategory": "internal_error", "message": "x"},
        {"subagent": "c", "isError": False, "summary": "fine"},
    ]
    agg = ex.Coordinator.aggregate(results)
    assert agg["ok_count"] == 2
    assert agg["fail_count"] == 1
    assert agg["summaries"] == ["ok", "fine"]
    assert len(agg["failures"]) == 1


def test_subagent_step_budget_exhaustion_returns_envelope() -> None:
    # Subagent that keeps emitting tool_use forever; step budget will trip.
    from lib.anthropic_client import ToolUseBlock

    script = [
        ScriptedResponse(content=[ToolUseBlock(id=f"t{i}", name="echo", input={})])
        for i in range(10)
    ]
    sa = ex.SubAgent(
        name="x",
        client=FakeClaudeClient(script=script),
        system="x",
        tools_spec=[{
            "name": "echo",
            "description": "echo. Do NOT use for anything else, this is a test tool.",
            "input_schema": {"type": "object", "additionalProperties": False, "properties": {}},
        }],
        tool_handlers={"echo": lambda a: {"isError": False, "data": None}},
        max_steps=3,
    )
    coord = ex.Coordinator(subagents={"x": sa}, deadline_seconds=5.0)
    out = coord.fan_out([("x", "go")])
    assert out[0]["isError"] is True
    assert out[0]["errorCategory"] == "internal_error"


def test_subagents_use_independent_messages_lists() -> None:
    # If subagents share state we'd see one's messages in the other; we check
    # by running two with the SAME goal but different scripts and confirming
    # they each return their own text.
    coord = ex.Coordinator(subagents={
        "a": _sa("a", "AAA"),
        "b": _sa("b", "BBB"),
    })
    out = coord.fan_out([("a", "same goal"), ("b", "same goal")])
    assert out[0]["summary"] == "AAA"
    assert out[1]["summary"] == "BBB"
