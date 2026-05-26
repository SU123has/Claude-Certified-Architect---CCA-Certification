"""Example 02 — Escalation router & Result-typed errors (Lesson 6.2).

Two things in one file:

1. A `Result = Ok | Err` discriminated union with explicit error
   categories. Coordinator code routes on category, not on
   exception strings.
2. An `EscalationRouter` that combines structured-confidence
   model output with deterministic policy. **Sentiment is not a
   signal.** Confidence, policy gaps, and high-stakes
   irreversibility are.

The model is represented by a tiny `LLMPort` that returns a
structured verdict; tests inject a `FakeClaudeClient` from
`lib.anthropic_client`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Generic, Literal, TypeVar

from lib.anthropic_client import LLMPort, Message


# --------------------------------------------------------------------------- #
# Result type                                                                  #
# --------------------------------------------------------------------------- #


T = TypeVar("T")

ErrorCategory = Literal[
    "not_found",
    "transient",
    "permission_denied",
    "timeout",
    "invalid_input",
    "policy_excluded",
    "rate_limited",
    "unknown",
]


@dataclass
class Ok(Generic[T]):
    value: T


@dataclass
class Err:
    category: ErrorCategory
    message: str
    retryable: bool = False
    cause: BaseException | None = None


Result = Ok[T] | Err  # type: ignore[valid-type]


def is_ok(r: object) -> bool:
    return isinstance(r, Ok)


def is_err(r: object) -> bool:
    return isinstance(r, Err)


def route_on_category(err: Err) -> str:
    """Map an Err.category to a routing decision."""
    if err.category in {"transient", "rate_limited", "timeout"} and err.retryable:
        return "retry_with_backoff"
    if err.category == "permission_denied":
        return "escalate_to_human"
    if err.category == "not_found":
        return "respond_not_found"
    if err.category == "policy_excluded":
        return "respond_policy_excluded"
    if err.category == "invalid_input":
        return "reject"
    return "escalate_to_human"  # unknown / safety default


# --------------------------------------------------------------------------- #
# Escalation router                                                            #
# --------------------------------------------------------------------------- #


TriageAction = Literal["handle", "escalate_l1", "escalate_l2"]
Confidence = Literal["high", "medium", "low"]


TRIAGE_SCHEMA: dict[str, Any] = {
    "name": "triage_ticket",
    "description": (
        "Classify a customer support ticket. Decide routing based on whether "
        "the agent can confidently resolve. Do NOT use sentiment as a signal."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["category", "confidence", "rationale", "action"],
        "properties": {
            "category": {"type": "string", "minLength": 1, "maxLength": 80},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
            "rationale": {"type": "string", "minLength": 1, "maxLength": 500},
            "action": {
                "type": "string",
                "enum": ["handle", "escalate_l1", "escalate_l2"],
            },
            "escalation_reason": {"type": "string", "maxLength": 300},
        },
    },
}


@dataclass
class TriageVerdict:
    category: str
    confidence: Confidence
    rationale: str
    action: TriageAction
    escalation_reason: str = ""


@dataclass
class RoutingDecision:
    route: Literal["agent_handles", "human_l1", "human_l2"]
    verdict: TriageVerdict
    reason: str


def triage_ticket(
    *,
    client: LLMPort,
    system: str,
    ticket: str,
    model: str = "claude-sonnet-4-5",
) -> Result[TriageVerdict]:
    """Ask the model for a structured verdict. Returns Result."""
    try:
        msg: Message = client.messages.create(
            model=model,
            max_tokens=1024,
            temperature=0.0,
            system=system,
            tools=[TRIAGE_SCHEMA],
            tool_choice={"type": "tool", "name": "triage_ticket"},
            messages=[{"role": "user", "content": ticket}],
        )
    except Exception as e:  # client-level transport error
        return Err("transient", str(e), retryable=True, cause=e)

    if msg.stop_reason != "tool_use":
        return Err(
            "invalid_input",
            f"expected tool_use, got {msg.stop_reason!r}",
            retryable=False,
        )
    tu = next((t for t in msg.tool_uses if t.name == "triage_ticket"), None)
    if tu is None:
        return Err("invalid_input", "triage_ticket tool not called", retryable=False)

    data = tu.input
    return Ok(
        TriageVerdict(
            category=data["category"],
            confidence=data["confidence"],
            rationale=data["rationale"],
            action=data["action"],
            escalation_reason=data.get("escalation_reason", ""),
        )
    )


def decide_routing(verdict: TriageVerdict) -> RoutingDecision:
    """Deterministic policy on top of the model's verdict."""
    # Hard rule: any action other than 'handle' goes to a human.
    if verdict.action == "escalate_l2":
        return RoutingDecision("human_l2", verdict, "model requested L2 escalation")
    if verdict.action == "escalate_l1":
        return RoutingDecision("human_l1", verdict, "model requested L1 escalation")

    # Even if action=handle, low or medium confidence escalates.
    if verdict.confidence == "low":
        return RoutingDecision("human_l1", verdict, "low confidence")
    if verdict.confidence == "medium":
        return RoutingDecision("human_l1", verdict, "medium confidence")

    return RoutingDecision("agent_handles", verdict, "high confidence + action=handle")


# --------------------------------------------------------------------------- #
# Multi-sample agreement                                                       #
# --------------------------------------------------------------------------- #


def multi_sample_routing(
    *,
    client: LLMPort,
    system: str,
    ticket: str,
    n: int = 3,
    model: str = "claude-sonnet-4-5",
) -> Result[RoutingDecision]:
    """Sample N verdicts; if any disagreement on action, escalate."""
    verdicts: list[TriageVerdict] = []
    for _ in range(n):
        r = triage_ticket(client=client, system=system, ticket=ticket, model=model)
        if is_err(r):
            return r
        verdicts.append(r.value)  # type: ignore[union-attr]

    actions = {v.action for v in verdicts}
    if len(actions) > 1:
        # Disagreement → conservative escalation.
        worst = verdicts[0]
        return Ok(
            RoutingDecision(
                "human_l1",
                worst,
                f"disagreement across {n} samples: {sorted(actions)}",
            )
        )
    # All agreed: apply normal routing on the first (they're equivalent).
    return Ok(decide_routing(verdicts[0]))
