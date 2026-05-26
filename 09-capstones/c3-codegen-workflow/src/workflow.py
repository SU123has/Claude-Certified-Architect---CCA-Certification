"""Deterministic codegen workflow orchestrator.

Two modes, picked by a deterministic complexity classifier (overridable):

    PLAN mode   (multi-file / "refactor|architecture|design|migrate"):
        planner -> tester (writes failing test from plan)
                -> implementer -> reviewer (loop, bounded)

    DIRECT mode (single, well-defined fix):
        implementer -> tester -> reviewer (loop, bounded)

Per role we make exactly one LLM call per pass. The reviewer is the
gate for the revision loop. The tester runs once per workflow.

TDD ordering (PLAN mode): the tester runs *before* the implementer so
the implementer has a concrete failing test to satisfy.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from lib.anthropic_client import estimate_cost_usd

from parsers import extract_text, parse_json_object
from roles import DEFAULT_ROLES, ROLE_PROMPTS, RoleSpec
from schemas import (
    Patch,
    Plan,
    PlanStep,
    ReviewVerdict,
    TestReport,
    validate_patch,
    validate_plan,
    validate_test_report,
    validate_verdict,
)
from telemetry import WorkflowAudit


Outcome = Literal[
    "completed",
    "revision_budget_exceeded",
    "parse_failed",
    "validation_failed",
    "budget_exceeded",
]

Mode = Literal["plan", "direct"]


# --------------------------------------------------------------------------- #
# Configuration                                                                #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class WorkflowBudgets:
    max_revision_rounds: int = 2
    max_input_tokens: int = 80_000
    max_cost_usd: float = 1.50


@dataclass(frozen=True)
class PatchLimits:
    max_files: int = 10
    max_bytes_per_file: int = 20_000


# --------------------------------------------------------------------------- #
# Complexity classifier                                                        #
# --------------------------------------------------------------------------- #


# Keywords that signal architectural / multi-file work — pick PLAN mode.
_PLAN_KEYWORDS: tuple[str, ...] = (
    "refactor",
    "architecture",
    "architectural",
    "design",
    "redesign",
    "migrate",
    "migration",
)

ComplexityClassifier = Callable[[str, "int | None"], Mode]


def default_complexity_classifier(feature: str, files_touched: int | None) -> Mode:
    """Heuristic: PLAN if >1 file touched OR description mentions an
    architectural keyword. DIRECT otherwise.

    Deterministic — no randomness, no time-of-day branching.
    """
    if files_touched is not None and files_touched > 1:
        return "plan"
    lowered = feature.lower()
    # Word-boundary match so "designed" doesn't trip "design" and vice versa
    # is fine, but we *do* want "designs" to count. Use a permissive check.
    for kw in _PLAN_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", lowered):
            return "plan"
    return "direct"


# --------------------------------------------------------------------------- #
# Result                                                                       #
# --------------------------------------------------------------------------- #


@dataclass
class WorkflowResult:
    outcome: Outcome
    plan: Plan | None
    patch: Patch | None
    verdict: ReviewVerdict | None
    test_report: TestReport | None
    revisions_used: int
    audit: WorkflowAudit
    mode: Mode = "plan"
    stage_order: tuple[str, ...] = ()
    failure_reason: str | None = None


# --------------------------------------------------------------------------- #
# Orchestrator                                                                 #
# --------------------------------------------------------------------------- #


class CodegenWorkflow:
    def __init__(
        self,
        *,
        client: Any,
        roles: dict[str, RoleSpec] | None = None,
        budgets: WorkflowBudgets | None = None,
        patch_limits: PatchLimits | None = None,
        classifier: ComplexityClassifier | None = None,
    ) -> None:
        self.client = client
        self.roles = dict(roles or DEFAULT_ROLES)
        self.budgets = budgets or WorkflowBudgets()
        self.patch_limits = patch_limits or PatchLimits()
        self.classifier: ComplexityClassifier = classifier or default_complexity_classifier

    # ----------------------------------------------------------------- public

    def run(
        self,
        feature_description: str,
        *,
        repo_context: str = "",
        workflow_id: str | None = None,
        files_touched: int | None = None,
        mode: Mode | None = None,
    ) -> WorkflowResult:
        audit = WorkflowAudit(workflow_id=workflow_id or f"wf-{uuid.uuid4().hex[:8]}")

        chosen: Mode = mode if mode is not None else self.classifier(feature_description, files_touched)
        audit.record("mode_selected", None, {
            "mode": chosen,
            "files_touched": files_touched,
            "explicit": mode is not None,
        })

        if chosen == "plan":
            return self._run_plan_mode(feature_description, repo_context, audit)
        return self._run_direct_mode(feature_description, repo_context, audit)

    # ------------------------------------------------------------ PLAN mode

    def _run_plan_mode(self, feature: str, repo_context: str, audit: WorkflowAudit) -> WorkflowResult:
        stage_order: tuple[str, ...] = ("planner", "tester", "implementer", "reviewer")

        # 1. PLAN
        plan, fail = self._call_role(
            role="planner",
            user_content=self._planner_user(feature, repo_context),
            validator=validate_plan,
            audit=audit,
        )
        if fail is not None:
            return self._stamp(fail, mode="plan", stage_order=stage_order, audit=audit)
        plan: Plan = plan

        # 2. TEST FIRST — failing test derived from the plan (TDD).
        tests, fail = self._call_role(
            role="tester",
            user_content=self._tester_user_plan(plan),
            validator=validate_test_report,
            audit=audit,
        )
        if fail is not None:
            return self._stamp(fail, mode="plan", stage_order=stage_order, audit=audit)
        test_report: TestReport = tests

        # 3. IMPLEMENT + REVIEW loop
        step = plan.steps[0]   # MVP: implement the first step in one shot
        patch: Patch | None = None
        verdict: ReviewVerdict | None = None
        feedback: tuple[str, ...] = ()
        revisions_used = 0

        while True:
            if self._budget_tripped(audit):
                audit.record("budget_trip", None, {"reason": "input_tokens or cost"})
                return self._stamp(
                    WorkflowResult(
                        outcome="budget_exceeded",
                        plan=plan, patch=patch, verdict=verdict, test_report=test_report,
                        revisions_used=revisions_used, audit=audit,
                        failure_reason="budget exceeded mid-loop",
                    ),
                    mode="plan", stage_order=stage_order, audit=audit,
                )

            patch_result, fail = self._call_role(
                role="implementer",
                user_content=self._implementer_user(step, feedback),
                validator=lambda raw: validate_patch(
                    raw,
                    max_files=self.patch_limits.max_files,
                    max_bytes_per_file=self.patch_limits.max_bytes_per_file,
                ),
                audit=audit,
            )
            if fail is not None:
                return self._stamp(fail, mode="plan", stage_order=stage_order, audit=audit)
            patch = patch_result

            verdict_result, fail = self._call_role(
                role="reviewer",
                user_content=self._reviewer_user(step, patch),
                validator=validate_verdict,
                audit=audit,
            )
            if fail is not None:
                return self._stamp(fail, mode="plan", stage_order=stage_order, audit=audit)
            verdict = verdict_result

            if verdict.verdict == "approved":
                break

            audit.record("revision_round", "reviewer",
                         {"round": revisions_used + 1, "feedback": list(verdict.feedback)})
            if revisions_used >= self.budgets.max_revision_rounds:
                return self._stamp(
                    WorkflowResult(
                        outcome="revision_budget_exceeded",
                        plan=plan, patch=patch, verdict=verdict, test_report=test_report,
                        revisions_used=revisions_used, audit=audit,
                        failure_reason=f"revisions used {revisions_used} >= cap {self.budgets.max_revision_rounds}",
                    ),
                    mode="plan", stage_order=stage_order, audit=audit,
                )
            revisions_used += 1
            feedback = verdict.feedback

        return self._stamp(
            WorkflowResult(
                outcome="completed",
                plan=plan, patch=patch, verdict=verdict, test_report=test_report,
                revisions_used=revisions_used, audit=audit,
            ),
            mode="plan", stage_order=stage_order, audit=audit,
        )

    # ---------------------------------------------------------- DIRECT mode

    def _run_direct_mode(self, feature: str, repo_context: str, audit: WorkflowAudit) -> WorkflowResult:
        stage_order: tuple[str, ...] = ("implementer", "tester", "reviewer")

        # Synthesize a single step from the feature — no planner call.
        step = PlanStep(
            step_id="D1",
            title=(feature.strip().splitlines()[0][:80] if feature.strip() else "direct change"),
            files=(),
            rationale=feature.strip(),
        )

        # 1. IMPLEMENT (first pass)
        patch_result, fail = self._call_role(
            role="implementer",
            user_content=self._implementer_user(step, ()),
            validator=lambda raw: validate_patch(
                raw,
                max_files=self.patch_limits.max_files,
                max_bytes_per_file=self.patch_limits.max_bytes_per_file,
            ),
            audit=audit,
        )
        if fail is not None:
            return self._stamp(fail, mode="direct", stage_order=stage_order, audit=audit)
        patch: Patch = patch_result

        # 2. TEST (verify-patch shape; one-shot)
        tests, fail = self._call_role(
            role="tester",
            user_content=self._tester_user_direct(patch),
            validator=validate_test_report,
            audit=audit,
        )
        if fail is not None:
            return self._stamp(fail, mode="direct", stage_order=stage_order, audit=audit)
        test_report: TestReport = tests

        # 3. REVIEW + (implementer<->reviewer) loop
        verdict: ReviewVerdict | None = None
        feedback: tuple[str, ...] = ()
        revisions_used = 0

        while True:
            if self._budget_tripped(audit):
                audit.record("budget_trip", None, {"reason": "input_tokens or cost"})
                return self._stamp(
                    WorkflowResult(
                        outcome="budget_exceeded",
                        plan=None, patch=patch, verdict=verdict, test_report=test_report,
                        revisions_used=revisions_used, audit=audit,
                        failure_reason="budget exceeded mid-loop",
                    ),
                    mode="direct", stage_order=stage_order, audit=audit,
                )

            verdict_result, fail = self._call_role(
                role="reviewer",
                user_content=self._reviewer_user(step, patch),
                validator=validate_verdict,
                audit=audit,
            )
            if fail is not None:
                return self._stamp(fail, mode="direct", stage_order=stage_order, audit=audit)
            verdict = verdict_result

            if verdict.verdict == "approved":
                break

            audit.record("revision_round", "reviewer",
                         {"round": revisions_used + 1, "feedback": list(verdict.feedback)})
            if revisions_used >= self.budgets.max_revision_rounds:
                return self._stamp(
                    WorkflowResult(
                        outcome="revision_budget_exceeded",
                        plan=None, patch=patch, verdict=verdict, test_report=test_report,
                        revisions_used=revisions_used, audit=audit,
                        failure_reason=f"revisions used {revisions_used} >= cap {self.budgets.max_revision_rounds}",
                    ),
                    mode="direct", stage_order=stage_order, audit=audit,
                )
            revisions_used += 1
            feedback = verdict.feedback

            # Re-implement against feedback; tests are NOT re-run (one-shot).
            patch_result, fail = self._call_role(
                role="implementer",
                user_content=self._implementer_user(step, feedback),
                validator=lambda raw: validate_patch(
                    raw,
                    max_files=self.patch_limits.max_files,
                    max_bytes_per_file=self.patch_limits.max_bytes_per_file,
                ),
                audit=audit,
            )
            if fail is not None:
                return self._stamp(fail, mode="direct", stage_order=stage_order, audit=audit)
            patch = patch_result

        return self._stamp(
            WorkflowResult(
                outcome="completed",
                plan=None, patch=patch, verdict=verdict, test_report=test_report,
                revisions_used=revisions_used, audit=audit,
            ),
            mode="direct", stage_order=stage_order, audit=audit,
        )

    # ---------------------------------------------------------------- helpers

    def _call_role(
        self,
        *,
        role: str,
        user_content: str,
        validator,
        audit: WorkflowAudit,
    ) -> tuple[Any, WorkflowResult | None]:
        spec = self.roles[role]
        response = self.client.messages.create(
            model=spec.model,
            max_tokens=spec.max_tokens,
            temperature=spec.temperature,
            system=ROLE_PROMPTS[role],
            messages=[{"role": "user", "content": user_content}],
        )
        in_tok = getattr(response.usage, "input_tokens", 0)
        out_tok = getattr(response.usage, "output_tokens", 0)
        cost = estimate_cost_usd(spec.model, in_tok, out_tok)
        audit.charge(role, in_tok, out_tok, cost)
        audit.record("role_call", role, {
            "model": spec.model,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cost_usd": cost,
            "stop_reason": getattr(response, "stop_reason", None),
        })

        text = extract_text(response)
        obj, parse_err = parse_json_object(text)
        if parse_err is not None:
            audit.record("role_parse_error", role, {"error": parse_err, "preview": text[:200]})
            return None, WorkflowResult(
                outcome="parse_failed",
                plan=None, patch=None, verdict=None, test_report=None,
                revisions_used=0, audit=audit,
                failure_reason=f"{role}: parse failed: {parse_err}",
            )

        parsed, val_err = validator(obj)
        if val_err is not None:
            audit.record("schema_validation_error", role, {"error": val_err})
            return None, WorkflowResult(
                outcome="validation_failed",
                plan=None, patch=None, verdict=None, test_report=None,
                revisions_used=0, audit=audit,
                failure_reason=f"{role}: validation failed: {val_err}",
            )
        return parsed, None

    def _budget_tripped(self, audit: WorkflowAudit) -> bool:
        if audit.total_input_tokens > self.budgets.max_input_tokens:
            return True
        if audit.total_cost_usd > self.budgets.max_cost_usd:
            return True
        return False

    def _stamp(
        self,
        result: WorkflowResult,
        *,
        mode: Mode,
        stage_order: tuple[str, ...],
        audit: WorkflowAudit,
    ) -> WorkflowResult:
        result.mode = mode
        result.stage_order = stage_order
        audit.record("final", None, {
            "outcome": result.outcome,
            "mode": mode,
            "stage_order": list(stage_order),
            "revisions_used": result.revisions_used,
            "total_cost_usd": audit.total_cost_usd,
        })
        return result

    # ------------------------------------------------------------ user prompts

    @staticmethod
    def _planner_user(feature: str, repo_context: str) -> str:
        return json.dumps({"feature": feature, "repo_context": repo_context}, sort_keys=True)

    @staticmethod
    def _implementer_user(step, feedback: tuple[str, ...]) -> str:
        return json.dumps({
            "step": {
                "step_id": step.step_id,
                "title": step.title,
                "files": list(step.files),
                "rationale": step.rationale,
            },
            "reviewer_feedback": list(feedback),
        }, sort_keys=True)

    @staticmethod
    def _reviewer_user(step, patch: Patch) -> str:
        return json.dumps({
            "step": {"step_id": step.step_id, "title": step.title},
            "patch": {
                "step_id": patch.step_id,
                "summary": patch.summary,
                "changes": [
                    {"path": c.path, "kind": c.kind, "content": c.content}
                    for c in patch.changes
                ],
            },
        }, sort_keys=True)

    @staticmethod
    def _tester_user_plan(plan: Plan) -> str:
        """PLAN-mode tester input: write a FAILING test from the plan,
        no patch yet."""
        first = plan.steps[0]
        return json.dumps({
            "phase": "failing_test_from_plan",
            "plan_summary": plan.summary,
            "first_step": {
                "step_id": first.step_id,
                "title": first.title,
                "files": list(first.files),
            },
        }, sort_keys=True)

    @staticmethod
    def _tester_user_direct(patch: Patch) -> str:
        """DIRECT-mode tester input: verify the just-written patch."""
        return json.dumps({
            "phase": "verify_patch",
            "patch_summary": patch.summary,
            "files": [c.path for c in patch.changes],
        }, sort_keys=True)

