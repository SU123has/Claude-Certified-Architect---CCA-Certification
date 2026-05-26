"""Refund policy: tier rules outside the agent loop.

Keeping policy *outside* the LLM keeps the rules auditable,
unit-testable, and stable across prompt revisions. The agent
calls `issue_refund` and the *policy* decides immediate vs
queued vs denied — not the model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


RefundTier = Literal["immediate", "queued_for_approval", "denied"]


@dataclass(frozen=True)
class RefundDecision:
    tier: RefundTier
    rationale: str
    settled_amount: float = 0.0
    queue_reference: str | None = None


def decide_refund(
    *,
    amount: float,
    auto_approve_cap: float,
    hard_cap: float,
    order_age_days: int,
    order_value: float,
) -> RefundDecision:
    """Pure function: decide what tier this refund lands in."""
    if amount <= 0:
        return RefundDecision("denied", "amount must be positive")
    if amount > hard_cap:
        return RefundDecision("denied", f"amount ${amount:.2f} above hard cap ${hard_cap:.2f}")
    if amount > order_value:
        return RefundDecision(
            "denied",
            f"refund amount ${amount:.2f} exceeds order value ${order_value:.2f}",
        )
    if order_age_days > 90:
        return RefundDecision(
            "queued_for_approval",
            f"order is {order_age_days}d old; outside 90-day auto-policy",
            queue_reference=_queue_ref(),
        )
    if amount > auto_approve_cap:
        return RefundDecision(
            "queued_for_approval",
            f"amount ${amount:.2f} above auto-approve cap ${auto_approve_cap:.2f}",
            queue_reference=_queue_ref(),
        )
    return RefundDecision(
        "immediate",
        f"within policy: ${amount:.2f} ≤ ${auto_approve_cap:.2f}, age {order_age_days}d",
        settled_amount=amount,
    )


_COUNTER = {"n": 0}


def _queue_ref() -> str:
    _COUNTER["n"] += 1
    return f"APPROVAL-{_COUNTER['n']:06d}"
