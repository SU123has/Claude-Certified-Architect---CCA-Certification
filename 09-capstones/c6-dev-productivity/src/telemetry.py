"""
Audit + cost telemetry, parallel in shape to C5's `SystemAudit`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Mapping


EventKind = Literal[
    "lead_call",
    "route_decided",
    "subagent_start",
    "subagent_call",
    "tool_call",
    "tool_error",
    "subagent_end",
    "budget_trip",
    "mcp_rejected",
    "final",
]


@dataclass
class Event:
    kind: EventKind
    actor: str
    payload: Mapping[str, Any]


@dataclass
class DevAudit:
    task_id: str
    events: list[Event] = field(default_factory=list)
    totals: dict[str, float] = field(default_factory=lambda: {"input_tokens": 0.0, "output_tokens": 0.0, "cost_usd": 0.0})
    cost_by_actor: dict[str, float] = field(default_factory=dict)

    def record(self, kind: EventKind, actor: str, payload: Mapping[str, Any]) -> None:
        self.events.append(Event(kind=kind, actor=actor, payload=dict(payload)))

    def charge(self, actor: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        self.totals["input_tokens"] += input_tokens
        self.totals["output_tokens"] += output_tokens
        self.totals["cost_usd"] += cost_usd
        self.cost_by_actor[actor] = self.cost_by_actor.get(actor, 0.0) + cost_usd

    def filter(self, kind: EventKind) -> list[Event]:
        return [e for e in self.events if e.kind == kind]
