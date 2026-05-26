"""
Pure-function router.  Maps `Intent` -> (subagent name, tool list).

The host calls this BEFORE any LLM call; the model never gets a chance to pick
its own tool set.  This is the deterministic enforcement of the "≤ 5 tools per
agent" rule from scenario 4.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from schemas import Intent
from tools_catalog import (
    EDIT_TOOLS,
    EXEC_TOOLS,
    MAX_TOOLS_PER_AGENT,
    SEARCH_TOOLS,
)


@dataclass(frozen=True)
class Assignment:
    subagent: str
    tools: tuple[dict[str, Any], ...]


_TABLE: dict[Intent, Assignment] = {
    Intent.SEARCH: Assignment(subagent="search", tools=SEARCH_TOOLS),
    Intent.EDIT: Assignment(subagent="edit", tools=EDIT_TOOLS),
    Intent.EXEC: Assignment(subagent="exec", tools=EXEC_TOOLS),
}


def assign_subagent(intent: Intent) -> tuple[Assignment | None, str | None]:
    """Return the assignment for `intent` or a structured failure reason."""

    assignment = _TABLE.get(intent)
    if assignment is None:
        return None, f"no_subagent_for_intent:{intent.value}"
    if len(assignment.tools) > MAX_TOOLS_PER_AGENT:
        return None, (
            f"tool_budget_exceeded:{assignment.subagent}:"
            f"{len(assignment.tools)}>{MAX_TOOLS_PER_AGENT}"
        )
    return assignment, None
