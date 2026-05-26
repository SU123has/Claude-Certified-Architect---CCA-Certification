"""Golden workflows for C3.

Each golden item scripts an ideal role-by-role trajectory and asserts
the orchestrator funnels it to the expected outcome.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from lib.anthropic_client import ScriptedResponse, TextBlock


Outcome = Literal["completed", "revision_budget_exceeded", "validation_failed", "parse_failed"]


def _resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


@dataclass(frozen=True)
class GoldenWorkflow:
    id: str
    slice: str
    feature: str
    script: list[ScriptedResponse]
    expected_outcome: Outcome
    expected_revisions: int = 0


_PLAN = {
    "summary": "add greet feature",
    "steps": [{"step_id": "S1", "title": "add greet", "files": ["src/g.py"]}],
}
_PATCH = {
    "step_id": "S1",
    "summary": "add greet",
    "changes": [{"path": "src/g.py", "kind": "create", "content": "def greet(): return 'hi'\n"}],
}
_PATCH_FIXED = {
    "step_id": "S1",
    "summary": "add greet (renamed)",
    "changes": [{"path": "src/g.py", "kind": "create", "content": "def greet_user(): return 'hi'\n"}],
}
_APPROVE = {"verdict": "approved", "rationale": "ok", "feedback": []}
_REVISE = {"verdict": "revise", "rationale": "naming", "feedback": ["use snake_case"]}
_TESTS = {
    "framework": "pytest",
    "coverage_target": 0.85,
    "cases": [{"name": "test_greet", "file": "tests/test_g.py", "body": "def test_greet(): pass\n"}],
}


GOLDEN: list[GoldenWorkflow] = [
    GoldenWorkflow(
        id="g01-first-try-approved",
        slice="happy_path",
        feature="Add greet().",
        # PLAN-mode order: planner, tester, implementer, reviewer.
        script=[_resp(_PLAN), _resp(_TESTS), _resp(_PATCH), _resp(_APPROVE)],
        expected_outcome="completed",
    ),
    GoldenWorkflow(
        id="g02-one-revision",
        slice="one_revision",
        feature="Add greet().",
        script=[
            _resp(_PLAN), _resp(_TESTS),
            _resp(_PATCH), _resp(_REVISE),
            _resp(_PATCH_FIXED), _resp(_APPROVE),
        ],
        expected_outcome="completed",
        expected_revisions=1,
    ),
    GoldenWorkflow(
        id="g03-two-revisions",
        slice="two_revisions",
        feature="Add greet().",
        script=[
            _resp(_PLAN), _resp(_TESTS),
            _resp(_PATCH), _resp(_REVISE),
            _resp(_PATCH), _resp(_REVISE),
            _resp(_PATCH_FIXED), _resp(_APPROVE),
        ],
        expected_outcome="completed",
        expected_revisions=2,
    ),
    GoldenWorkflow(
        id="g04-revision-budget-exceeded",
        slice="revision_budget_exceeded",
        feature="Add greet().",
        script=[
            _resp(_PLAN), _resp(_TESTS),
            _resp(_PATCH), _resp(_REVISE),
            _resp(_PATCH), _resp(_REVISE),
            _resp(_PATCH), _resp(_REVISE),
        ],
        expected_outcome="revision_budget_exceeded",
        expected_revisions=2,
    ),
    GoldenWorkflow(
        id="g05-implementer-validation-failed",
        slice="validation_failed",
        feature="Add greet().",
        script=[
            _resp(_PLAN), _resp(_TESTS),
            _resp({
                "step_id": "S1", "summary": "bad",
                "changes": [{"path": "../etc/passwd", "kind": "create", "content": "x"}],
            }),
        ],
        expected_outcome="validation_failed",
    ),
]
