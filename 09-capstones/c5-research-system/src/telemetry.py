"""Append-only audit + telemetry."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Literal


EventKind = Literal[
    "lead_call",
    "subagent_start",
    "subagent_call",
    "tool_call",
    "tool_error",
    "subagent_end",
    "citation_violation",
    "budget_trip",
    "final",
    "conflict_resolved",
    "conflict_unresolved",
]


@dataclass(frozen=True)
class AuditEvent:
    kind: EventKind
    actor: str          # "lead" | "subagent:Q1" | ...
    payload: dict[str, Any]
    timestamp: float = field(default_factory=time.time)


@dataclass
class SystemAudit:
    research_id: str
    events: list[AuditEvent] = field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    cost_by_actor: dict[str, float] = field(default_factory=dict)

    def record(self, kind: EventKind, actor: str, payload: dict[str, Any] | None = None) -> None:
        self.events.append(AuditEvent(kind=kind, actor=actor, payload=dict(payload or {})))

    def charge(self, actor: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost_usd += cost_usd
        self.cost_by_actor[actor] = self.cost_by_actor.get(actor, 0.0) + cost_usd

    def filter(self, kind: EventKind) -> list[AuditEvent]:
        return [e for e in self.events if e.kind == kind]
