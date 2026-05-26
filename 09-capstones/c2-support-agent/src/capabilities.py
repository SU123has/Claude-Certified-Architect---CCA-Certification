"""Per-session capability registry.

A `CapabilityRegistry` is built per *session*, scoped to the
authenticated customer. It enforces:

- Allowlist: only certain tools are even available.
- Amount cap: `issue_refund` has a per-session auto-approve cap.
- Hard cap: a refund above the hard cap is denied outright (the
  agent must `escalate_to_human` instead).
- Customer scope: `lookup_customer` and `search_orders` arguments
  must match the session's customer_id (no cross-tenant lookup).

PostToolUse hook
----------------

`SessionCapabilities.post_tool_use_hook(tool_name, payload)` is the
**PostToolUse hook** invoked by the agent loop *after* a ``tool_use``
block is observed in the model response but *before* the corresponding
tool handler is executed. It is the gate that decides whether the
action runs immediately, gets queued for human approval, or is denied
outright. `authorize` is kept as a back-compat alias.
"""

from __future__ import annotations

from schemas import TOOL_NAMES

from dataclasses import dataclass, field
from typing import Any, Literal


Outcome = Literal["allowed", "needs_approval", "denied"]


@dataclass
class CapabilityDecision:
    outcome: Outcome
    reason: str = ""

    @property
    def allowed(self) -> bool:
        return self.outcome == "allowed"

    @property
    def needs_approval(self) -> bool:
        return self.outcome == "needs_approval"

    @property
    def denied(self) -> bool:
        return self.outcome == "denied"


@dataclass
class SessionCapabilities:
    customer_id: str
    allowed_tools: frozenset[str]
    auto_approve_refund_cap_usd: float = 200.0
    hard_refund_cap_usd: float = 1000.0

    def authorize(self, tool_name: str, payload: dict[str, Any]) -> CapabilityDecision:
        if tool_name not in self.allowed_tools:
            return CapabilityDecision("denied", f"tool {tool_name!r} not in session allowlist")

        if tool_name in ("lookup_customer", "search_orders"):
            cid = payload.get("customer_id")
            if cid != self.customer_id:
                return CapabilityDecision(
                    "denied",
                    f"cross-tenant lookup blocked: arg {cid!r} != session {self.customer_id!r}",
                )
            return CapabilityDecision("allowed")

        if tool_name == "issue_refund":
            try:
                amount = float(payload.get("amount", 0))
            except (TypeError, ValueError):
                return CapabilityDecision("denied", "amount missing or non-numeric")
            if amount <= 0:
                return CapabilityDecision("denied", f"non-positive refund amount {amount}")
            if amount > self.hard_refund_cap_usd:
                return CapabilityDecision(
                    "denied",
                    f"refund ${amount:.2f} exceeds hard cap ${self.hard_refund_cap_usd:.2f}; escalate instead",
                )
            if amount > self.auto_approve_refund_cap_usd:
                return CapabilityDecision(
                    "needs_approval",
                    f"refund ${amount:.2f} exceeds auto-approve cap ${self.auto_approve_refund_cap_usd:.2f}",
                )
            return CapabilityDecision("allowed")

        if tool_name == "escalate_to_human":
            return CapabilityDecision("allowed")

        return CapabilityDecision("denied", f"unhandled tool {tool_name!r}")

    def post_tool_use_hook(
        self, tool_name: str, payload: dict[str, Any]
    ) -> CapabilityDecision:
        """PostToolUse hook.

        Called by the agent loop AFTER the model emits a ``tool_use``
        block and BEFORE the corresponding handler executes. The
        returned :class:`CapabilityDecision` is what gates the actual
        execution: ``allowed`` runs the handler, ``needs_approval``
        routes to the approval queue, ``denied`` short-circuits with a
        ``tool_result`` error.

        This is a thin delegate over :meth:`authorize` so legacy call
        sites keep working.
        """
        return self.authorize(tool_name, payload)


def default_session(customer_id: str) -> SessionCapabilities:
    """Default per-session caps from the README defaults."""
    return SessionCapabilities(
        customer_id=customer_id,
        allowed_tools=TOOL_NAMES,
    )
