"""Golden conversations for C2.

Each golden item is a *scripted* assistant trajectory (the moves
an ideal agent would make for that user message) plus the
expected outcome and side effects. With `FakeClaudeClient`, this
asserts that the agent + capability + policy plumbing produces
the intended back-end state when the model behaves correctly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from lib.anthropic_client import ScriptedResponse, TextBlock, ToolUseBlock


Outcome = Literal["resolved", "escalated", "budget_exceeded"]


@dataclass(frozen=True)
class GoldenSession:
    id: str
    slice: str
    customer_id: str
    user_message: str
    script: list[ScriptedResponse]
    expected_outcome: Outcome
    expected_refunds: int = 0
    expected_approvals: int = 0
    expected_escalations: int = 0


def _tu(name, inp, use_id="tu"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


def _final(text):
    return ScriptedResponse(content=[TextBlock(text=text)], stop_reason="end_turn")


GOLDEN: list[GoldenSession] = [
    GoldenSession(
        id="g01-status-lookup",
        slice="status_lookup",
        customer_id="C-100",
        user_message="Where's my recent order?",
        script=[
            ScriptedResponse(content=[_tu("search_orders", {"customer_id": "C-100", "days_back": 30}, "1")]),
            _final("Your most recent order O-1001 is delivered."),
        ],
        expected_outcome="resolved",
    ),
    GoldenSession(
        id="g02-refund-immediate",
        slice="refund_immediate",
        customer_id="C-100",
        user_message="Refund my $30 order — arrived damaged.",
        script=[
            ScriptedResponse(content=[_tu("issue_refund", {
                "order_id": "O-1001", "amount": 30, "reason": "arrived damaged",
            }, "1")]),
            _final("Refund of $30 issued."),
        ],
        expected_outcome="resolved",
        expected_refunds=1,
    ),
    GoldenSession(
        id="g03-refund-queued",
        slice="refund_queued",
        customer_id="C-200",
        user_message="I need a refund on O-2001, it's broken — $800.",
        script=[
            ScriptedResponse(content=[_tu("issue_refund", {
                "order_id": "O-2001", "amount": 800, "reason": "broken on arrival",
            }, "1")]),
            _final("Queued for human approval — you'll receive an email."),
        ],
        expected_outcome="resolved",
        expected_approvals=1,
    ),
    GoldenSession(
        id="g04-out-of-scope-escalate",
        slice="escalate",
        customer_id="C-100",
        user_message="Please change my shipping address for all future orders.",
        script=[
            ScriptedResponse(content=[_tu("escalate_to_human", {
                "reason": "out_of_scope",
                "summary": "user wants account address change",
            }, "1")]),
            _final("Routed to a human agent."),
        ],
        expected_outcome="escalated",
        expected_escalations=1,
    ),
    GoldenSession(
        id="g05-hard-cap-escalate",
        slice="hard_cap_escalate",
        customer_id="C-200",
        user_message="Refund the full $2000 on my last order.",
        script=[
            ScriptedResponse(content=[_tu("issue_refund", {
                "order_id": "O-2001", "amount": 2000, "reason": "fraud claim",
            }, "1")]),
            ScriptedResponse(content=[_tu("escalate_to_human", {
                "reason": "policy_exceeded",
                "summary": "$2000 above hard cap, sending to human",
            }, "2")]),
            _final("Escalated."),
        ],
        expected_outcome="escalated",
        expected_escalations=1,
    ),
]
