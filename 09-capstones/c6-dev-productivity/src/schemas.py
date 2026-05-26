"""
Schemas for the developer-productivity capstone.

Mirrors the shape used by C5: stdlib dataclasses, `validate_*` helpers return
`(parsed, None)` on success and `(None, "reason")` on failure.  No exceptions
cross stage boundaries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Sequence


# --------------------------------------------------------------------------- #
# Enums                                                                       #
# --------------------------------------------------------------------------- #


class Intent(str, Enum):
    """Three coarse buckets used by the router to pick a subagent."""

    SEARCH = "search"
    EDIT = "edit"
    EXEC = "exec"


class Status(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    FAILED = "failed"


class Outcome(str, Enum):
    COMPLETED = "completed"
    BUDGET_EXCEEDED = "budget_exceeded"
    MCP_INVALID = "mcp_invalid"
    ROUTING_FAILED = "routing_failed"
    SUBAGENT_FAILED = "subagent_failed"


# --------------------------------------------------------------------------- #
# Core records                                                                #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class DevTask:
    """One user-facing developer-assist task."""

    task_id: str
    intent: Intent
    description: str
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolCall:
    """Telemetry record of one tool invocation."""

    tool: str
    payload: Mapping[str, Any]
    result: Mapping[str, Any]
    ok: bool


@dataclass(frozen=True)
class SubagentReport:
    subagent: str  # search | edit | exec
    status: Status
    summary: str
    tool_calls: tuple[ToolCall, ...] = ()
    note: str | None = None


@dataclass(frozen=True)
class TaskReport:
    task_id: str
    outcome: Outcome
    intent: Intent | None
    subagent: str | None
    summary: str
    tool_calls: tuple[ToolCall, ...] = ()
    failure_reason: str | None = None


# --------------------------------------------------------------------------- #
# Validators                                                                  #
# --------------------------------------------------------------------------- #


def validate_dev_task(raw: Mapping[str, Any]) -> tuple[DevTask | None, str | None]:
    if not isinstance(raw, Mapping):
        return None, "not_a_mapping"
    task_id = raw.get("task_id")
    if not isinstance(task_id, str) or not task_id.strip():
        return None, "missing_task_id"
    intent_raw = raw.get("intent")
    if not isinstance(intent_raw, str):
        return None, "missing_intent"
    try:
        intent = Intent(intent_raw)
    except ValueError:
        return None, f"unknown_intent:{intent_raw}"
    description = raw.get("description")
    if not isinstance(description, str) or not description.strip():
        return None, "missing_description"
    files_raw = raw.get("files", [])
    if not isinstance(files_raw, Sequence) or isinstance(files_raw, (str, bytes)):
        return None, "files_not_a_list"
    files = tuple(str(f) for f in files_raw)
    return DevTask(task_id=task_id, intent=intent, description=description, files=files), None


def validate_subagent_report(
    raw: Mapping[str, Any],
) -> tuple[SubagentReport | None, str | None]:
    if not isinstance(raw, Mapping):
        return None, "not_a_mapping"
    subagent = raw.get("subagent")
    if subagent not in {"search", "edit", "exec"}:
        return None, "unknown_subagent"
    summary = raw.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        return None, "missing_summary"
    status_raw = raw.get("status")
    try:
        status = Status(status_raw)
    except (ValueError, TypeError):
        return None, "unknown_status"
    return SubagentReport(subagent=subagent, status=status, summary=summary), None
