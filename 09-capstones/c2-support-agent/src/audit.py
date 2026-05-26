"""Per-session audit log + cost ledger.

Append-only. Each entry carries the event class, a redacted
payload (no PII), and accumulated cost so a partial dump after
a crash still tells you the bill.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal


EventKind = Literal[
    "llm_call",
    "tool_decision",
    "tool_result",
    "budget_trip",
    "final_response",
]


_PII_KEYS = {"email", "phone", "address", "name"}


def _redact(payload: Any) -> Any:
    if isinstance(payload, dict):
        return {
            k: ("[REDACTED]" if k in _PII_KEYS else _redact(v))
            for k, v in payload.items()
        }
    if isinstance(payload, list):
        return [_redact(v) for v in payload]
    return payload


@dataclass
class AuditEvent:
    kind: EventKind
    iteration: int
    payload: dict[str, Any]


@dataclass
class AuditLog:
    session_id: str
    customer_id: str
    events: list[AuditEvent] = field(default_factory=list)
    total_cost_usd: float = 0.0
    total_input_tokens: int = 0
    total_output_tokens: int = 0

    def record(self, kind: EventKind, iteration: int, payload: dict[str, Any]) -> None:
        self.events.append(AuditEvent(kind=kind, iteration=iteration, payload=_redact(payload)))

    def charge(self, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost_usd += cost_usd

    def filter(self, kind: EventKind) -> list[AuditEvent]:
        return [e for e in self.events if e.kind == kind]

    def as_json(self) -> str:
        return json.dumps(
            {
                "session_id": self.session_id,
                "customer_id": self.customer_id,
                "total_cost_usd": self.total_cost_usd,
                "total_input_tokens": self.total_input_tokens,
                "total_output_tokens": self.total_output_tokens,
                "events": [
                    {"kind": e.kind, "iteration": e.iteration, "payload": e.payload}
                    for e in self.events
                ],
            },
            indent=2,
        )
