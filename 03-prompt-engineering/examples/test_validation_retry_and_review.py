"""Tests for example 03 — validation-retry loop + drafter/reviewer."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("03_validation_retry_and_review")  # type: ignore[assignment]

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, TextBlock, ToolUseBlock  # noqa: E402


def _good() -> dict:
    return {
        "invoice_number": "INV-1",
        "issued_date": "2026-05-26",
        "currency": "USD",
        "currency_raw": "$",
        "total_amount": 50.0,
        "line_items": [{"description": "x", "quantity": 1, "unit_price": 50.0}],
        "confidence": 0.9,
        "extraction_notes": "",
    }


def _tu(input_dict: dict, tool_use_id: str = "t") -> ScriptedResponse:
    return ScriptedResponse(content=[ToolUseBlock(id=tool_use_id, name="record_invoice", input=input_dict)])


# ----- retry loop ----------------------------------------------------------- #


def test_retry_succeeds_on_second_attempt() -> None:
    bad = _good()
    bad["total_amount"] = -1  # violates minimum=0
    client = FakeClaudeClient(script=[_tu(bad, "t1"), _tu(_good(), "t2")])
    inv = ex.extract_with_retries(client, "raw")
    assert inv.invoice_number == "INV-1"
    assert len(client.calls) == 2


def test_retry_sends_tool_result_with_is_error_true() -> None:
    bad = _good()
    bad["total_amount"] = -1
    client = FakeClaudeClient(script=[_tu(bad, "t1"), _tu(_good(), "t2")])
    ex.extract_with_retries(client, "raw")

    second_call_messages = client.calls[1]["messages"]
    # last user message should contain a tool_result block with is_error=True
    last = second_call_messages[-1]
    assert last["role"] == "user"
    blocks = last["content"]
    assert any(
        isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error") is True
        for b in blocks
    )


def test_retry_raises_after_max_retries() -> None:
    bad = _good()
    bad["total_amount"] = -1
    # 3 bad attempts -> 1 initial + 2 retries -> still fails -> raise.
    client = FakeClaudeClient(script=[_tu(bad, "a"), _tu(bad, "b"), _tu(bad, "c")])
    with pytest.raises(ex.ExtractionError):
        ex.extract_with_retries(client, "raw", max_retries=2)
    assert len(client.calls) == 3


def test_retry_does_not_call_again_on_first_success() -> None:
    client = FakeClaudeClient(script=[_tu(_good(), "t1"), _tu(_good(), "t2")])
    ex.extract_with_retries(client, "raw")
    assert len(client.calls) == 1
    assert client.remaining_scripted() == 1


# ----- reviewer ------------------------------------------------------------- #


def _review_response(verdict: str = "ACCEPT") -> ScriptedResponse:
    return ScriptedResponse(
        content=[
            ToolUseBlock(
                id="rv",
                name="record_review",
                input={
                    "verdict": verdict,
                    "criteria": [{"name": "c1", "passed": verdict == "ACCEPT", "reason": "ok"}],
                    "required_changes": [] if verdict == "ACCEPT" else ["fix X"],
                },
            )
        ]
    )


def test_review_returns_structured_verdict() -> None:
    reviewer = FakeClaudeClient(script=[_review_response("ACCEPT")])
    r = ex.review(reviewer, task="t", answer="a", criteria=["c1"])
    assert r.accepted
    assert r.verdict == "ACCEPT"
    assert r.required_changes == []


def test_reviewer_session_does_not_share_messages_with_drafter() -> None:
    """Sanity: the reviewer's `messages` only contain the review prompt, not the drafter conversation."""
    reviewer = FakeClaudeClient(script=[_review_response("REJECT")])
    ex.review(reviewer, task="extract", answer="ANSWER_TEXT", criteria=["x"])
    msgs = reviewer.last_call["messages"]
    assert len(msgs) == 1
    assert msgs[0]["role"] == "user"
    assert "ANSWER_TEXT" in msgs[0]["content"]
    # The reviewer system prompt must not be the drafter's system prompt.
    assert "reviewer" in reviewer.last_call["system"].lower()


def test_reviewer_forces_record_review_tool() -> None:
    reviewer = FakeClaudeClient(script=[_review_response()])
    ex.review(reviewer, task="t", answer="a", criteria=["c1"])
    call = reviewer.last_call
    assert call["tool_choice"] == {"type": "tool", "name": "record_review"}
    assert call["temperature"] == 0.0


def test_reviewer_raises_if_model_does_not_call_tool() -> None:
    reviewer = FakeClaudeClient(script=[ScriptedResponse(text="I think it's fine")])
    with pytest.raises(RuntimeError):
        ex.review(reviewer, task="t", answer="a", criteria=["c1"])
