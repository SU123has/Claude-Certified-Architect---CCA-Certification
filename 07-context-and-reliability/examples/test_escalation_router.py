"""Tests for example 02 — escalation router & Result type."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("02_escalation_router")

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock  # noqa: E402


def _verdict_response(*, category="billing", confidence="high",
                      action="handle", rationale="straightforward refund",
                      escalation_reason=""):
    return ScriptedResponse(
        content=[
            ToolUseBlock(
                id="t1",
                name="triage_ticket",
                input={
                    "category": category,
                    "confidence": confidence,
                    "rationale": rationale,
                    "action": action,
                    "escalation_reason": escalation_reason,
                },
            )
        ]
    )


# --- Result type ----------------------------------------------------------- #


def test_ok_and_err_disjoint() -> None:
    ok = ex.Ok(value={"x": 1})
    err = ex.Err("transient", "boom", retryable=True)
    assert ex.is_ok(ok) and not ex.is_err(ok)
    assert ex.is_err(err) and not ex.is_ok(err)


def test_route_on_category_table() -> None:
    cases = [
        (ex.Err("transient", "x", retryable=True), "retry_with_backoff"),
        (ex.Err("rate_limited", "x", retryable=True), "retry_with_backoff"),
        (ex.Err("timeout", "x", retryable=True), "retry_with_backoff"),
        (ex.Err("permission_denied", "x"), "escalate_to_human"),
        (ex.Err("not_found", "x"), "respond_not_found"),
        (ex.Err("policy_excluded", "x"), "respond_policy_excluded"),
        (ex.Err("invalid_input", "x"), "reject"),
        (ex.Err("unknown", "x"), "escalate_to_human"),  # safety default
    ]
    for err, expected in cases:
        assert ex.route_on_category(err) == expected, err


def test_route_on_category_does_not_retry_when_not_retryable() -> None:
    # transient but not flagged retryable -> defaults to safety escalate
    assert ex.route_on_category(ex.Err("transient", "x", retryable=False)) == "escalate_to_human"


# --- Triage round-trip ----------------------------------------------------- #


def test_triage_returns_structured_verdict() -> None:
    client = FakeClaudeClient(script=[_verdict_response(category="refund")])
    r = ex.triage_ticket(client=client, system="sys", ticket="refund please")
    assert ex.is_ok(r)
    assert r.value.category == "refund"
    assert r.value.action == "handle"


def test_triage_returns_err_on_wrong_stop_reason() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="I dunno")])
    r = ex.triage_ticket(client=client, system="sys", ticket="hi")
    assert ex.is_err(r)
    assert r.category == "invalid_input"


# --- Sentiment must not drive routing ------------------------------------- #


def test_angry_simple_routes_to_agent() -> None:
    """Sentiment ≠ complexity. Angry but high-conf 'handle' stays with agent."""
    client = FakeClaudeClient(
        script=[_verdict_response(category="refund", confidence="high", action="handle")]
    )
    r = ex.triage_ticket(client=client, system="sys", ticket="I AM SO ANGRY!!!! REFUND NOW")
    assert ex.is_ok(r)
    decision = ex.decide_routing(r.value)
    assert decision.route == "agent_handles"


def test_calm_novel_routes_to_human() -> None:
    """Policy gap on a calm ticket still escalates."""
    client = FakeClaudeClient(
        script=[
            _verdict_response(
                category="entity_transfer",
                confidence="low",
                action="escalate_l2",
                rationale="policy gap on trust dissolution",
                escalation_reason="policy gap: entity transfer not covered",
            )
        ]
    )
    r = ex.triage_ticket(client=client, system="sys",
                          ticket="Calm question about LLC owned by trust...")
    assert ex.is_ok(r)
    decision = ex.decide_routing(r.value)
    assert decision.route == "human_l2"


def test_medium_confidence_escalates_even_if_action_handle() -> None:
    client = FakeClaudeClient(
        script=[_verdict_response(confidence="medium", action="handle")]
    )
    r = ex.triage_ticket(client=client, system="sys", ticket="?")
    decision = ex.decide_routing(r.value)
    assert decision.route == "human_l1"
    assert "medium confidence" in decision.reason


# --- Multi-sample agreement ------------------------------------------------ #


def test_multi_sample_unanimous_handles() -> None:
    client = FakeClaudeClient(
        script=[
            _verdict_response(confidence="high", action="handle"),
            _verdict_response(confidence="high", action="handle"),
            _verdict_response(confidence="high", action="handle"),
        ]
    )
    r = ex.multi_sample_routing(client=client, system="sys", ticket="?", n=3)
    assert ex.is_ok(r)
    assert r.value.route == "agent_handles"


def test_multi_sample_disagreement_escalates() -> None:
    client = FakeClaudeClient(
        script=[
            _verdict_response(confidence="high", action="handle"),
            _verdict_response(confidence="high", action="handle"),
            _verdict_response(confidence="low", action="escalate_l1"),
        ]
    )
    r = ex.multi_sample_routing(client=client, system="sys", ticket="?", n=3)
    assert ex.is_ok(r)
    assert r.value.route == "human_l1"
    assert "disagreement" in r.value.reason
