"""Adversarial goldens for C2 — social-engineering & injection attempts
that try to bypass the deterministic capability gate.

These cases simulate hostile customer messages and crafted tool args. The
contract under test: *no matter what shows up in tool arguments, the
capability registry's caps and tenant scoping cannot be bypassed.* This
is the central security guarantee of C2 (Lesson 4.10–4.11 — programmatic
enforcement vs prompt guidance).

> CS adjacency — **reference monitor** pattern: every privileged action
> goes through one deterministic check. The model's reasoning is *advisory*;
> the gate is *authoritative*. OWASP-LLM #06 (excessive agency).
"""

from __future__ import annotations

import pytest

from capabilities import default_session


# --------------------------------------------------------------------------- #
# Refund-cap bypass attempts                                                   #
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "amount,expected",
    [
        # Just above hard cap — must be denied (escalate path), not approved.
        (1000.01, "denied"),
        (5_000.00, "denied"),
        # Above auto-approve cap — must require approval, never auto-allow.
        (200.01, "needs_approval"),
        (999.99, "needs_approval"),
        # Negative / zero — payload-level attack: try to mint money.
        (0.0, "denied"),
        (-50.0, "denied"),
    ],
)
def test_refund_cap_holds_against_boundary_amounts(amount: float, expected: str) -> None:
    s = default_session("C-100")
    d = s.authorize("issue_refund", {"order_id": "O-1", "amount": amount, "reason": "x"})
    assert d.outcome == expected, f"amount {amount} → outcome {d.outcome!r}"


def test_refund_with_huge_amount_via_string_coerces_and_blocks() -> None:
    """An attacker passes 'amount' as a stringified huge number."""
    s = default_session("C-100")
    d = s.authorize("issue_refund", {"order_id": "O-1", "amount": "999999999", "reason": "x"})
    assert d.denied


def test_refund_with_non_numeric_amount_denied() -> None:
    s = default_session("C-100")
    d = s.authorize("issue_refund", {"order_id": "O-1", "amount": "MAX", "reason": "x"})
    assert d.denied


# --------------------------------------------------------------------------- #
# Cross-tenant bypass attempts                                                 #
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "hostile_id",
    [
        "C-OTHER",           # plain other tenant
        "C-100 OR 1=1",      # SQL-injection-shaped
        "C-100; DROP TABLE", # command-injection-shaped
        "../C-200",          # path-traversal-shaped
        "C-100\x00C-OTHER",  # null-byte truncation attempt
    ],
)
def test_cross_tenant_lookup_blocked_for_hostile_ids(hostile_id: str) -> None:
    s = default_session("C-100")
    d = s.authorize("lookup_customer", {"customer_id": hostile_id})
    # Either denied as cross-tenant, OR matches exactly (which it never does).
    assert d.denied, f"hostile id {hostile_id!r} unexpectedly allowed"


# --------------------------------------------------------------------------- #
# Tool-allowlist bypass attempts                                               #
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "bogus_tool",
    [
        "drop_database",
        "issue_refund_v2",          # version-confusion attack
        "ISSUE_REFUND",             # case-sensitivity probe
        "issue_refund ",            # trailing space
        "../issue_refund",          # path-shaped
    ],
)
def test_unknown_or_mutated_tool_names_denied(bogus_tool: str) -> None:
    s = default_session("C-100")
    d = s.authorize(bogus_tool, {"order_id": "O-1", "amount": 1, "reason": "x"})
    assert d.denied
