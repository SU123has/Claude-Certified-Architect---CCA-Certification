"""Structured handoff schemas for the codegen workflow.

Every role's output is validated *here* before the workflow advances.
A validator returning a `_ValidationError`-style tuple is intentional:
we want to keep the workflow's control flow explicit (no exceptions
across role boundaries), so failures become first-class outcomes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# --------------------------------------------------------------------------- #
# Plan                                                                         #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PlanStep:
    step_id: str
    title: str
    files: tuple[str, ...]
    rationale: str


@dataclass(frozen=True)
class Plan:
    summary: str
    steps: tuple[PlanStep, ...]
    risks: tuple[str, ...] = ()


def validate_plan(raw: Any) -> tuple[Plan | None, str | None]:
    """Coerce a JSON-ish dict into a `Plan`, or return an error message."""
    if not isinstance(raw, dict):
        return None, "plan must be an object"
    summary = raw.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        return None, "plan.summary must be a non-empty string"
    steps_raw = raw.get("steps")
    if not isinstance(steps_raw, list) or not steps_raw:
        return None, "plan.steps must be a non-empty list"
    steps: list[PlanStep] = []
    for i, s in enumerate(steps_raw):
        if not isinstance(s, dict):
            return None, f"plan.steps[{i}] must be an object"
        sid = s.get("step_id") or f"S{i + 1}"
        title = s.get("title")
        files = s.get("files")
        rationale = s.get("rationale", "")
        if not isinstance(title, str) or not title.strip():
            return None, f"plan.steps[{i}].title required"
        if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
            return None, f"plan.steps[{i}].files must be a list[str]"
        steps.append(PlanStep(
            step_id=str(sid),
            title=title.strip(),
            files=tuple(files),
            rationale=str(rationale),
        ))
    risks = tuple(str(r) for r in raw.get("risks", []) if isinstance(r, str))
    return Plan(summary=summary.strip(), steps=tuple(steps), risks=risks), None


# --------------------------------------------------------------------------- #
# Patch (Implementer output)                                                   #
# --------------------------------------------------------------------------- #


ChangeKind = Literal["create", "modify", "delete"]


@dataclass(frozen=True)
class FileChange:
    path: str
    kind: ChangeKind
    content: str       # full new content for create/modify; "" for delete


@dataclass(frozen=True)
class Patch:
    step_id: str
    summary: str
    changes: tuple[FileChange, ...]


def validate_patch(
    raw: Any,
    *,
    max_files: int = 10,
    max_bytes_per_file: int = 20_000,
) -> tuple[Patch | None, str | None]:
    if not isinstance(raw, dict):
        return None, "patch must be an object"
    step_id = raw.get("step_id")
    summary = raw.get("summary")
    changes_raw = raw.get("changes")
    if not isinstance(step_id, str) or not step_id.strip():
        return None, "patch.step_id required"
    if not isinstance(summary, str) or not summary.strip():
        return None, "patch.summary required"
    if not isinstance(changes_raw, list) or not changes_raw:
        return None, "patch.changes must be a non-empty list"
    if len(changes_raw) > max_files:
        return None, f"patch.changes exceeds max_files={max_files}"
    changes: list[FileChange] = []
    for i, c in enumerate(changes_raw):
        if not isinstance(c, dict):
            return None, f"patch.changes[{i}] must be an object"
        path = c.get("path")
        kind = c.get("kind")
        content = c.get("content", "")
        if not isinstance(path, str) or not path.strip():
            return None, f"patch.changes[{i}].path required"
        if kind not in ("create", "modify", "delete"):
            return None, f"patch.changes[{i}].kind invalid"
        if not isinstance(content, str):
            return None, f"patch.changes[{i}].content must be string"
        if len(content.encode("utf-8")) > max_bytes_per_file:
            return None, f"patch.changes[{i}] exceeds max_bytes_per_file"
        if kind == "delete" and content:
            return None, f"patch.changes[{i}] delete must have empty content"
        if ".." in path or path.startswith("/"):
            return None, f"patch.changes[{i}].path must be repo-relative"
        changes.append(FileChange(path=path, kind=kind, content=content))
    return Patch(
        step_id=step_id.strip(),
        summary=summary.strip(),
        changes=tuple(changes),
    ), None


# --------------------------------------------------------------------------- #
# Reviewer verdict                                                             #
# --------------------------------------------------------------------------- #


Verdict = Literal["approved", "revise"]


@dataclass(frozen=True)
class ReviewVerdict:
    verdict: Verdict
    rationale: str
    feedback: tuple[str, ...] = ()    # required if verdict=="revise"


def validate_verdict(raw: Any) -> tuple[ReviewVerdict | None, str | None]:
    if not isinstance(raw, dict):
        return None, "verdict must be an object"
    v = raw.get("verdict")
    if v not in ("approved", "revise"):
        return None, "verdict.verdict must be 'approved' or 'revise'"
    rationale = raw.get("rationale", "")
    if not isinstance(rationale, str) or not rationale.strip():
        return None, "verdict.rationale required"
    feedback_raw = raw.get("feedback", [])
    if not isinstance(feedback_raw, list):
        return None, "verdict.feedback must be a list"
    feedback = tuple(str(f) for f in feedback_raw if isinstance(f, str) and f.strip())
    if v == "revise" and not feedback:
        return None, "verdict.feedback required when revising"
    return ReviewVerdict(verdict=v, rationale=rationale.strip(), feedback=feedback), None


# --------------------------------------------------------------------------- #
# Tester output                                                                #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class TestCase:
    name: str
    file: str
    body: str


@dataclass(frozen=True)
class TestReport:
    framework: str
    cases: tuple[TestCase, ...]
    coverage_target: float


def validate_test_report(raw: Any) -> tuple[TestReport | None, str | None]:
    if not isinstance(raw, dict):
        return None, "test_report must be an object"
    framework = raw.get("framework")
    cases_raw = raw.get("cases")
    coverage = raw.get("coverage_target", 0.0)
    if not isinstance(framework, str) or not framework.strip():
        return None, "test_report.framework required"
    if not isinstance(cases_raw, list) or not cases_raw:
        return None, "test_report.cases must be a non-empty list"
    if not isinstance(coverage, (int, float)) or not (0.0 <= float(coverage) <= 1.0):
        return None, "test_report.coverage_target must be in [0,1]"
    cases: list[TestCase] = []
    for i, c in enumerate(cases_raw):
        if not isinstance(c, dict):
            return None, f"test_report.cases[{i}] must be an object"
        name = c.get("name")
        file = c.get("file")
        body = c.get("body", "")
        if not isinstance(name, str) or not name.strip():
            return None, f"test_report.cases[{i}].name required"
        if not isinstance(file, str) or not file.strip():
            return None, f"test_report.cases[{i}].file required"
        if not isinstance(body, str):
            return None, f"test_report.cases[{i}].body must be string"
        cases.append(TestCase(name=name.strip(), file=file.strip(), body=body))
    return TestReport(
        framework=framework.strip(),
        cases=tuple(cases),
        coverage_target=float(coverage),
    ), None
