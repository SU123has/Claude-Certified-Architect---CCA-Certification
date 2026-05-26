"""Append-only audit + telemetry for the codegen workflow."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Literal


EventKind = Literal[
    "role_call",
    "role_parse_error",
    "schema_validation_error",
    "revision_round",
    "budget_trip",
    "final",
    "mode_selected",
]


@dataclass(frozen=True)
class AuditEvent:
    kind: EventKind
    role: str | None
    payload: dict[str, Any]
    timestamp: float = field(default_factory=time.time)


@dataclass
class WorkflowAudit:
    workflow_id: str
    events: list[AuditEvent] = field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    cost_by_role: dict[str, float] = field(default_factory=dict)

    def record(self, kind: EventKind, role: str | None, payload: dict[str, Any]) -> None:
        self.events.append(AuditEvent(kind=kind, role=role, payload=dict(payload)))

    def charge(self, role: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost_usd += cost_usd
        self.cost_by_role[role] = self.cost_by_role.get(role, 0.0) + cost_usd

    def filter(self, kind: EventKind) -> list[AuditEvent]:
        return [e for e in self.events if e.kind == kind]
