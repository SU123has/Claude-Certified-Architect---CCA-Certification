"""The bounded support-agent loop.

Loop:

1. Send messages → Claude with the four tools. The first user
   message MAY be prefixed with an immutable ``CaseFacts`` block
   (name, account_id, order_id, amounts). The block is rendered
   deterministically so identical inputs yield identical text;
   this prevents the case specifics from being lost to
   progressive summarization later in the loop.
2. If ``stop_reason == "end_turn"``: return final text.
3. If ``stop_reason == "tool_use"``: for each tool_use block,
   route through the **PostToolUse hook**
   (``capabilities.post_tool_use_hook``). The hook fires AFTER
   the tool_use block is observed and BEFORE the handler runs —
   it is the gate that decides whether to execute, queue, or deny
   the action. Then append ``tool_result`` content.
4. Recurse, bounded by iteration / token / cost / wall-clock
   budgets.

Stop conditions:

- ``end_turn`` → success, return final text.
- ``escalate_to_human`` was called → stop with escalation outcome.
- Any budget tripped → forced escalation.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Literal

from lib.anthropic_client import LLMPort, estimate_cost_usd

from audit import AuditLog
from capabilities import SessionCapabilities
from pii import mask_pii
from schemas import ALL_TOOLS
from tools import HANDLERS, ToolContext


SessionOutcome = Literal["resolved", "escalated", "budget_exceeded"]


@dataclass(frozen=True)
class CaseFacts:
    """Immutable case-facts block prepended to the first user message.

    Renders as a stable, sorted text block so the case specifics
    (name, account, order, amounts) cannot be silently lost to
    progressive summarization. The exam grades on **immutability**:
    rendering the same ``CaseFacts`` twice MUST produce byte-identical
    output.

    Fields:
        customer_name: Display name of the customer (required).
        account_id:    Stable account / customer id (required).
        order_id:      Optional order under discussion.
        amounts:       Optional labelled monetary values. Accepts a
                       ``dict[str, float|int|str]`` or an iterable of
                       ``(label, value)`` pairs.
        extra:         Free-form additional labelled facts.
    """

    customer_name: str
    account_id: str
    order_id: str | None = None
    amounts: Any = None
    extra: dict[str, Any] = field(default_factory=dict)

    def render(self) -> str:
        """Render a deterministic, sorted text block."""
        data: dict[str, Any] = {
            "account_id": self.account_id,
            "customer_name": self.customer_name,
        }
        if self.order_id is not None:
            data["order_id"] = self.order_id
        if self.amounts is not None:
            if isinstance(self.amounts, dict):
                items = sorted(self.amounts.items())
            else:
                items = sorted(tuple(self.amounts))
            data["amounts"] = dict(items)
        for k, v in self.extra.items():
            if k in data:
                continue  # core fields win; never overwrite
            data[k] = v

        lines = ["[CASE FACTS — IMMUTABLE]"]
        for key in sorted(data.keys()):
            val = data[key]
            if isinstance(val, dict):
                inner = ", ".join(f"{k}={val[k]}" for k in sorted(val.keys()))
                lines.append(f"- {key}: {{{inner}}}")
            else:
                lines.append(f"- {key}: {val}")
        lines.append("[END CASE FACTS]")
        return "\n".join(lines)


@dataclass
class SessionResult:
    outcome: SessionOutcome
    final_text: str
    iterations: int
    audit: AuditLog
    escalation_reason: str | None = None


@dataclass
class Budgets:
    max_iterations: int = 6
    max_input_tokens: int = 40_000
    max_cost_usd: float = 0.30
    max_wall_clock_seconds: float = 60.0


SYSTEM_PROMPT = """You are a tier-1 customer-support agent. You resolve
tickets by calling tools — never by free-text promises.

Available tools: lookup_customer, search_orders, issue_refund,
escalate_to_human.

Rules:
- ALWAYS resolve via tools. If you cannot resolve safely within policy,
  call escalate_to_human.
- Refunds at or under the auto-approve cap settle immediately; above the
  cap return as "queued_for_approval" (NOT an error). Continue the
  conversation accordingly.
- Refunds above the hard cap of $1000 must be escalated.
- Never invent customer IDs, order IDs, or amounts. Only act on data
  you've retrieved via tools.
- When the user requests something out of scope (account changes,
  technical support), call escalate_to_human with reason "out_of_scope".
- After escalate_to_human, STOP.
""".strip()


@dataclass
class SupportAgent:
    client: LLMPort
    capabilities: SessionCapabilities
    tool_context: ToolContext
    model: str = "claude-sonnet-4-5"
    budgets: Budgets = field(default_factory=Budgets)
    _now: Any = field(default=time.monotonic)

    def run(
        self,
        user_message: str,
        *,
        session_id: str | None = None,
        case_facts: CaseFacts | None = None,
    ) -> SessionResult:
        session_id = session_id or f"sess_{uuid.uuid4().hex[:8]}"
        audit = AuditLog(session_id=session_id, customer_id=self.capabilities.customer_id)

        if case_facts is not None:
            first_user_content = f"{case_facts.render()}\n\n{user_message}"
        else:
            first_user_content = user_message

        # --- PII masker (defence in depth) -------------------------------- #
        # Mask BEFORE the prompt crosses the LLM boundary. The audit log
        # gets the redaction summary (counts + placeholders) so operators
        # can see what was stripped without the raw values leaking into
        # request/response payloads, traces, or downstream logs.
        masked = mask_pii(first_user_content)
        if masked.had_pii:
            audit.record(
                "pii_masked",
                0,
                {
                    "count": len(masked.findings),
                    "kinds": sorted({f.kind for f in masked.findings}),
                    "placeholders": [f.placeholder for f in masked.findings],
                },
            )
        first_user_content = masked.text

        messages: list[dict[str, Any]] = [
            {"role": "user", "content": first_user_content},
        ]
        started = self._now()
        escalated_reason: str | None = None

        for iteration in range(1, self.budgets.max_iterations + 1):
            # ---- budgets (pre-flight) ----
            wall = self._now() - started
            if wall > self.budgets.max_wall_clock_seconds:
                audit.record("budget_trip", iteration, {"budget": "wall_clock", "elapsed": wall})
                return self._budget_trip(audit, iteration, "wall_clock budget exceeded")
            if audit.total_input_tokens > self.budgets.max_input_tokens:
                audit.record("budget_trip", iteration, {"budget": "tokens", "tokens": audit.total_input_tokens})
                return self._budget_trip(audit, iteration, "token budget exceeded")
            if audit.total_cost_usd > self.budgets.max_cost_usd:
                audit.record("budget_trip", iteration, {"budget": "cost", "cost": audit.total_cost_usd})
                return self._budget_trip(audit, iteration, "cost budget exceeded")

            # ---- LLM call ----
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2048,
                temperature=0.0,
                system=SYSTEM_PROMPT,
                tools=ALL_TOOLS,
                messages=messages,
            )
            in_tok = response.usage.input_tokens
            out_tok = response.usage.output_tokens
            cost = estimate_cost_usd(self.model, in_tok, out_tok)
            audit.charge(in_tok, out_tok, cost)
            audit.record("llm_call", iteration, {
                "stop_reason": response.stop_reason,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cost_usd": cost,
            })

            # ---- terminal: end_turn ----
            if response.stop_reason == "end_turn":
                final = _extract_text(response.content)
                audit.record("final_response", iteration, {"text": final})
                return SessionResult(
                    outcome="resolved",
                    final_text=final,
                    iterations=iteration,
                    audit=audit,
                )

            # ---- tool_use ----
            if response.stop_reason != "tool_use":
                # Unexpected; force-escalate.
                escalated_reason = f"unexpected stop_reason {response.stop_reason!r}"
                break

            # Append the assistant's tool_use turn so the next call has it.
            assistant_blocks: list[dict[str, Any]] = []
            tool_result_blocks: list[dict[str, Any]] = []

            for block in response.tool_uses:
                assistant_blocks.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })
                decision = self.capabilities.post_tool_use_hook(block.name, block.input)
                audit.record("tool_decision", iteration, {
                    "tool": block.name,
                    "outcome": decision.outcome,
                    "reason": decision.reason,
                })

                if decision.denied:
                    tool_result_blocks.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "is_error": True,
                        "content": f"Action denied: {decision.reason}",
                    })
                    continue

                handler = HANDLERS.get(block.name)
                if handler is None:
                    tool_result_blocks.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "is_error": True,
                        "content": f"No handler for tool {block.name!r}",
                    })
                    continue

                result = handler(self.tool_context, block.input)
                audit.record("tool_result", iteration, {"tool": block.name, "result": result})
                tool_result_blocks.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": _stringify_result(result),
                })

                if block.name == "escalate_to_human":
                    escalated_reason = block.input.get("reason", "uncertain")

            messages.append({"role": "assistant", "content": assistant_blocks})
            messages.append({"role": "user", "content": tool_result_blocks})

            if escalated_reason is not None:
                final = "Your request has been escalated to a human agent."
                audit.record("final_response", iteration, {"text": final, "escalated": True})
                return SessionResult(
                    outcome="escalated",
                    final_text=final,
                    iterations=iteration,
                    audit=audit,
                    escalation_reason=escalated_reason,
                )

        # Loop exhausted.
        audit.record("budget_trip", self.budgets.max_iterations, {"budget": "iterations"})
        return self._budget_trip(audit, self.budgets.max_iterations,
                                  escalated_reason or "iterations budget exceeded")

    def _budget_trip(self, audit: AuditLog, iteration: int, reason: str) -> SessionResult:
        return SessionResult(
            outcome="budget_exceeded" if "budget" in reason else "escalated",
            final_text="This conversation has been escalated to a human agent.",
            iterations=iteration,
            audit=audit,
            escalation_reason=reason,
        )


def _extract_text(content: list[Any]) -> str:
    parts = []
    for b in content:
        text = getattr(b, "text", None)
        if text:
            parts.append(text)
    return "".join(parts).strip()


def _stringify_result(result: dict[str, Any]) -> str:
    import json
    return json.dumps(result, sort_keys=True)
