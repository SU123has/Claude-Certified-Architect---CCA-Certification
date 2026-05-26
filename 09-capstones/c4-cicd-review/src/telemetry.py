"""Append-only audit + telemetry for the review pipeline."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Literal


EventKind = Literal[
    "stage_start",
    "stage_end",
    "model_call",
    "parse_error",
    "validation_error",
    "routing_skip",
    "budget_trip",
    "final",
]


@dataclass(frozen=True)
class AuditEvent:
    kind: EventKind
    stage: str
    payload: dict[str, Any]
    timestamp: float = field(default_factory=time.time)


@dataclass
class PipelineAudit:
    pr_id: str
    events: list[AuditEvent] = field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    cost_by_stage: dict[str, float] = field(default_factory=dict)

    def record(self, kind: EventKind, stage: str, payload: dict[str, Any] | None = None) -> None:
        self.events.append(AuditEvent(kind=kind, stage=stage, payload=dict(payload or {})))

    def charge(self, stage: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost_usd += cost_usd
        self.cost_by_stage[stage] = self.cost_by_stage.get(stage, 0.0) + cost_usd

    def filter(self, kind: EventKind) -> list[AuditEvent]:
        return [e for e in self.events if e.kind == kind]
