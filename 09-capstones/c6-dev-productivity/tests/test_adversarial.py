"""Adversarial goldens for C6 — invariants that must hold no matter what the
host or model does at the boundary.

The router is the *reference monitor* for tool capability: it's the single
choke point that decides which subagent runs with which tools. These tests
assert that **no path through the router yields more than ``MAX_TOOLS_PER_AGENT``
tools**, and that bogus / hostile inputs are deterministically rejected.

> CS adjacency — **invariant testing** (a.k.a. property-based testing in
> spirit): rather than enumerate happy-path examples, assert a structural
> property holds across the entire enum domain. OWASP-LLM #06 (excessive
> agency) fix: bound the toolset programmatically, not by prompt rule.
"""

from __future__ import annotations

import pytest

from router import Assignment, assign_subagent
from schemas import Intent
from tools_catalog import MAX_TOOLS_PER_AGENT


# --------------------------------------------------------------------------- #
# Tool-budget invariant — every valid intent stays under the cap.              #
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("intent", list(Intent))
def test_tool_budget_invariant_holds_for_every_intent(intent: Intent) -> None:
    """For every Intent in the enum, the resolved assignment uses ≤ cap tools.

    Property: ``∀ i ∈ Intent. len(assign(i).tools) ≤ MAX_TOOLS_PER_AGENT``.
    """
    assignment, reason = assign_subagent(intent)
    assert assignment is not None, f"intent {intent!r} unexpectedly unrouteable: {reason}"
    assert len(assignment.tools) <= MAX_TOOLS_PER_AGENT, (
        f"{intent!r} → {len(assignment.tools)} tools (cap {MAX_TOOLS_PER_AGENT})"
    )


@pytest.mark.parametrize("intent", list(Intent))
def test_assignment_is_immutable_frozen_dataclass(intent: Intent) -> None:
    """Defence in depth: nobody downstream can mutate the tool tuple."""
    assignment, _ = assign_subagent(intent)
    assert isinstance(assignment, Assignment)
    with pytest.raises(Exception):
        assignment.tools = ()  # type: ignore[misc]


# --------------------------------------------------------------------------- #
# Hostile-input rejection — anything that isn't a real Intent must fail closed.#
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "hostile_value",
    [
        "exec; rm -rf /",     # command-injection-shaped string
        "search\x00edit",     # null-byte split
        "EXEC",               # case mutation
        "../exec",            # path-shaped
        "exec ",              # trailing whitespace
        42,                   # wrong type
        None,                 # wrong type
        ("exec",),            # wrong type (tuple)
    ],
)
def test_router_rejects_non_intent_values(hostile_value: object) -> None:
    """``assign_subagent`` accepts only ``Intent`` enum values.

    Passing anything else must yield a structured failure (or raise),
    never silently fall through to a real assignment.
    """
    try:
        assignment, reason = assign_subagent(hostile_value)  # type: ignore[arg-type]
    except (TypeError, ValueError, AttributeError):
        return  # raising is a valid fail-closed response
    # If it returned, the contract demands no assignment + a reason.
    assert assignment is None, f"hostile {hostile_value!r} unexpectedly assigned"
    assert reason, "expected structured failure reason"


# --------------------------------------------------------------------------- #
# No tool leakage across subagents.                                            #
# --------------------------------------------------------------------------- #


def test_exec_subagent_has_no_edit_tools() -> None:
    """Exec subagent must NOT carry edit/write capabilities — that's the
    whole point of routing-as-capability-isolation."""
    assignment, _ = assign_subagent(Intent.EXEC)
    assert assignment is not None
    tool_names = {t["name"] for t in assignment.tools}
    forbidden = {"edit", "write", "create"}
    assert tool_names.isdisjoint(forbidden), (
        f"exec subagent leaked edit-class tools: {tool_names & forbidden}"
    )


def test_search_subagent_has_no_exec_tool() -> None:
    assignment, _ = assign_subagent(Intent.SEARCH)
    assert assignment is not None
    tool_names = {t["name"] for t in assignment.tools}
    assert "bash" not in tool_names, "search subagent leaked bash"
