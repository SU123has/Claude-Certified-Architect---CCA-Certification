"""Tests for the per-session capability registry."""

from __future__ import annotations

import pytest

from capabilities import CapabilityDecision, SessionCapabilities, default_session
from schemas import TOOL_NAMES


def test_default_session_includes_all_tools() -> None:
    s = default_session("C-100")
    for tool in TOOL_NAMES:
        d = s.authorize(tool, _benign_payload(tool, "C-100"))
        assert d.outcome != "denied" or "cross-tenant" not in d.reason


def test_unknown_tool_denied() -> None:
    s = default_session("C-100")
    d = s.authorize("delete_database", {})
    assert d.denied
    assert "allowlist" in d.reason


def test_cross_tenant_lookup_blocked() -> None:
    s = default_session("C-100")
    d = s.authorize("lookup_customer", {"customer_id": "C-OTHER"})
    assert d.denied
    assert "cross-tenant" in d.reason


def test_cross_tenant_orders_blocked() -> None:
    s = default_session("C-100")
    d = s.authorize("search_orders", {"customer_id": "C-OTHER"})
    assert d.denied


def test_refund_under_cap_allowed() -> None:
    s = default_session("C-100")
    d = s.authorize("issue_refund", {"order_id": "O-1", "amount": 50, "reason": "x"})
    assert d.allowed


def test_refund_over_auto_cap_needs_approval() -> None:
    s = default_session("C-100")
    d = s.authorize("issue_refund", {"order_id": "O-1", "amount": 500, "reason": "x"})
    assert d.needs_approval
    assert "auto-approve cap" in d.reason


def test_refund_over_hard_cap_denied() -> None:
    s = default_session("C-100")
    d = s.authorize("issue_refund", {"order_id": "O-1", "amount": 5000, "reason": "x"})
    assert d.denied
    assert "hard cap" in d.reason


def test_refund_non_positive_denied() -> None:
    s = default_session("C-100")
    d = s.authorize("issue_refund", {"order_id": "O-1", "amount": -10, "reason": "x"})
    assert d.denied


def test_escalate_always_allowed() -> None:
    s = default_session("C-100")
    d = s.authorize("escalate_to_human", {"reason": "user_requested"})
    assert d.allowed


def test_post_tool_use_hook_delegates_to_authorize() -> None:
    """The PostToolUse hook is the canonical entry point used by the
    agent loop; it must produce the same decision as ``authorize``."""
    s = default_session("C-100")
    payload = {"order_id": "O-1", "amount": 500, "reason": "x"}
    hook_decision = s.post_tool_use_hook("issue_refund", payload)
    direct_decision = s.authorize("issue_refund", payload)
    assert hook_decision.outcome == direct_decision.outcome
    assert hook_decision.reason == direct_decision.reason
    assert hook_decision.needs_approval


def test_post_tool_use_hook_denies_unknown_tool() -> None:
    s = default_session("C-100")
    d = s.post_tool_use_hook("delete_database", {})
    assert d.denied


def _benign_payload(tool: str, cid: str) -> dict:
    if tool in ("lookup_customer", "search_orders"):
        return {"customer_id": cid}
    if tool == "issue_refund":
        return {"order_id": "O-1", "amount": 10, "reason": "test"}
    if tool == "escalate_to_human":
        return {"reason": "user_requested"}
    return {}
