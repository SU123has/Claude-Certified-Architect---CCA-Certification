"""Golden PR review trajectories for C4."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from lib.anthropic_client import ScriptedResponse, TextBlock

from schemas import FileDiff, PullRequest


def _resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


Verdict = Literal["approve", "request_changes", "block"]
Outcome = Literal["completed", "rejected_input"]


@dataclass(frozen=True)
class GoldenPR:
    id: str
    slice: str
    pr: PullRequest
    script: list[ScriptedResponse]
    expected_outcome: Outcome
    expected_verdict: Verdict | None
    expected_finding_count: int


# ---- Fixtures -----------------------------------------------------------

_CLEAN_PR = PullRequest("PR-clean", "Docs tweak", (
    FileDiff("README.md", "modified", "# updated\n"),
))

_STYLE_PR = PullRequest("PR-style", "Refactor", (
    FileDiff("src/x.py", "modified", "x=1\n"),
))

_SECURE_PR = PullRequest("PR-secret", "Wire auth", (
    FileDiff("src/auth.py", "added", "API_KEY = 'sk-secret'\n"),
))

_MIXED_PR = PullRequest("PR-mixed", "Several changes", (
    FileDiff("src/auth.py", "modified", "def login(): ...\n"),
    FileDiff("src/util.py", "modified", "def add(a,b):return a+b\n"),
    FileDiff("docs/x.md", "added", "hi\n"),
))


_STYLE_FINDING = {
    "line": 1, "severity": "warning", "category": "style", "message": "no spaces around '='",
}
_SECURITY_BLOCKER = {
    "line": 1, "severity": "blocker", "category": "security",
    "message": "hard-coded secret API_KEY",
}


GOLDEN: list[GoldenPR] = [
    GoldenPR(
        id="g01-clean-approve",
        slice="clean_approve",
        pr=_CLEAN_PR,
        script=[
            _resp({"path": "README.md", "language": "markdown", "risk": "low"}),
            _resp({"findings": []}),
            _resp({"verdict": "approve", "rationale": "docs only"}),
        ],
        expected_outcome="completed",
        expected_verdict="approve",
        expected_finding_count=0,
    ),
    GoldenPR(
        id="g02-style-request-changes",
        slice="style_request_changes",
        pr=_STYLE_PR,
        script=[
            _resp({"path": "src/x.py", "language": "python", "risk": "medium"}),
            _resp({"findings": [{**_STYLE_FINDING, "severity": "error"}]}),
            _resp({"verdict": "request_changes", "rationale": "fix style"}),
        ],
        expected_outcome="completed",
        expected_verdict="request_changes",
        expected_finding_count=1,
    ),
    GoldenPR(
        id="g03-security-block",
        slice="security_block",
        pr=_SECURE_PR,
        script=[
            _resp({"path": "src/auth.py", "language": "python", "risk": "critical"}),
            _resp({"findings": []}),
            _resp({"findings": [_SECURITY_BLOCKER]}),
            _resp({"verdict": "block", "rationale": "hard-coded secret",
                   "blockers": ["hard-coded secret API_KEY"]}),
        ],
        expected_outcome="completed",
        expected_verdict="block",
        expected_finding_count=1,
    ),
    GoldenPR(
        id="g04-mixed-routes-security-once",
        slice="mixed_routes",
        pr=_MIXED_PR,
        script=[
            _resp({"path": "src/auth.py", "language": "python", "risk": "critical"}),
            _resp({"path": "src/util.py", "language": "python", "risk": "medium"}),
            _resp({"path": "docs/x.md", "language": "markdown", "risk": "low"}),
            _resp({"findings": []}),
            _resp({"findings": [{**_STYLE_FINDING, "severity": "warning"}]}),
            _resp({"findings": []}),
            _resp({"findings": []}),    # security on auth.py only
            _resp({"verdict": "approve", "rationale": "only style warnings"}),
        ],
        expected_outcome="completed",
        expected_verdict="approve",
        expected_finding_count=1,
    ),
    GoldenPR(
        id="g05-oversize-rejected",
        slice="oversize_rejected",
        pr=PullRequest("PR-big", "huge", tuple(
            FileDiff(f"src/f{i}.py", "added", "x=1\n") for i in range(5)
        )),
        script=[],
        expected_outcome="rejected_input",
        expected_verdict=None,
        expected_finding_count=0,
    ),
]
