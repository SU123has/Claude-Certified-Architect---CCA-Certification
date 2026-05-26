"""Research lead orchestrator.

Top-level pipeline:

    QUESTION -> plan (lead, opus)
             -> subagent loops (sonnet, in sequence here, parallel in prod)
             -> synthesize (lead, opus)
             -> citation gate (deterministic)
             -> ResearchReport
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from typing import Any, Callable

from lib.anthropic_client import estimate_cost_usd

from citations import verify
from conflicts import detect_conflicts, resolve_conflicts
from prompts import LEAD_PLAN_PROMPT, LEAD_SYNTH_PROMPT
from schemas import (
    Finding,
    ResearchPlan,
    ResearchReport,
    SubQuestion,
    SubagentReport,
    validate_plan,
    validate_report,
)
from subagent import ResearchSubagent
from telemetry import SystemAudit


_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


@dataclass(frozen=True)
class LeadBudgets:
    max_sub_questions: int = 5
    max_total_input_tokens: int = 120_000
    max_total_cost_usd: float = 2.00
    model: str = "claude-opus-4"
    temperature: float = 0.2
    max_tokens: int = 2048


class ResearchLead:
    def __init__(
        self,
        *,
        client: Any,
        subagent: ResearchSubagent,
        budgets: LeadBudgets | None = None,
    ) -> None:
        self.client = client
        self.subagent = subagent
        self.budgets = budgets or LeadBudgets()

    # ------------------------------------------------------------------ public

    def research(self, question: str, *, research_id: str | None = None) -> tuple[ResearchReport, SystemAudit]:
        audit = SystemAudit(research_id=research_id or f"r-{uuid.uuid4().hex[:8]}")

        # 1. Plan
        plan, fail = self._lead_call(
            stage="plan",
            user=question,
            system=LEAD_PLAN_PROMPT,
            validator=lambda raw: validate_plan(raw, max_sub_questions=self.budgets.max_sub_questions),
            audit=audit,
        )
        if fail is not None:
            return self._fail(question, audit, "plan_failed", fail, plan=None), audit

        if self._budget_tripped(audit):
            return self._fail(question, audit, "budget_exceeded", "tripped after plan", plan=plan), audit

        # 2. Dispatch subagents (sequential for test determinism)
        all_findings: list[Finding] = []
        subagent_reports: list[SubagentReport] = []
        for sq in plan.sub_questions:
            report = self.subagent.investigate(sq, audit=audit)
            subagent_reports.append(report)
            all_findings.extend(report.findings)
            if self._budget_tripped(audit):
                return self._fail(
                    question, audit, "budget_exceeded",
                    f"tripped after subagent {sq.id}", plan=plan, findings=all_findings,
                ), audit

        if not all_findings:
            return self._fail(question, audit, "no_findings", "no subagent recorded any finding",
                               plan=plan, findings=all_findings), audit

        # 2b. Deterministic conflict-resolution gate (host-side).
        # Runs BEFORE synthesis so the model only ever sees winning findings.
        raw_conflicts = detect_conflicts(all_findings)
        resolved_conflicts = resolve_conflicts(raw_conflicts)
        unresolved = tuple(c for c in resolved_conflicts if c.resolution == "unresolved_tie")
        if unresolved:
            for c in unresolved:
                audit.record("conflict_unresolved", "lead", {
                    "sub_question_id": c.sub_question_id,
                    "reason": c.reason,
                    "finding_count": len(c.findings),
                })
            audit.record("final", "lead", {"outcome": "conflict_unresolved"})
            return ResearchReport(
                question=question,
                outcome="conflict_unresolved",
                plan=plan,
                findings=tuple(all_findings),
                draft=None,
                failure_reason=f"{len(unresolved)} conflict(s) require human escalation",
                conflicts=resolved_conflicts,
            ), audit

        # Drop losing findings; pass only winners onward to synthesis & gate.
        loser_keys: set[int] = set()
        for c in resolved_conflicts:
            if c.winning_finding is None:
                continue
            for f in c.findings:
                if f is not c.winning_finding:
                    loser_keys.add(id(f))
            audit.record("conflict_resolved", "lead", {
                "sub_question_id": c.sub_question_id,
                "winner_url": c.winning_finding.citation_url,
                "winner_confidence": c.winning_finding.confidence,
                "loser_count": len(c.findings) - 1,
                "reason": c.reason,
            })
        winning_findings = [f for f in all_findings if id(f) not in loser_keys]

        # 3. Synthesize
        synth_user = json.dumps({
            "question": question,
            "findings": [self._finding_to_dict(f) for f in winning_findings],
        }, sort_keys=True)
        draft, fail = self._lead_call(
            stage="synthesize",
            user=synth_user,
            system=LEAD_SYNTH_PROMPT,
            validator=validate_report,
            audit=audit,
        )
        if fail is not None:
            return self._fail(question, audit, "synth_failed", fail, plan=plan, findings=winning_findings), audit

        # 4. Citation gate
        check = verify(draft, tuple(winning_findings))
        if not check.ok:
            audit.record("citation_violation", "gate", {
                "uncited_urls": list(check.uncited_urls),
                "missing_sections": list(check.missing_sections),
            })
            audit.record("final", "lead", {"outcome": "citation_violation"})
            return ResearchReport(
                question=question,
                outcome="citation_violation",
                plan=plan,
                findings=tuple(winning_findings),
                draft=draft,
                uncited_urls=check.uncited_urls,
                missing_sections=check.missing_sections,
                failure_reason="citation gate rejected the draft",
                conflicts=resolved_conflicts,
            ), audit

        audit.record("final", "lead", {"outcome": "completed", "sections": len(draft.sections)})
        return ResearchReport(
            question=question,
            outcome="completed",
            plan=plan,
            findings=tuple(winning_findings),
            draft=draft,
            conflicts=resolved_conflicts,
        ), audit

    # -------------------------------------------------------------- internals

    def _lead_call(self, *, stage, user, system, validator, audit) -> tuple[Any, str | None]:
        response = self.client.messages.create(
            model=self.budgets.model,
            max_tokens=self.budgets.max_tokens,
            temperature=self.budgets.temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        in_tok = getattr(response.usage, "input_tokens", 0)
        out_tok = getattr(response.usage, "output_tokens", 0)
        cost = estimate_cost_usd(self.budgets.model, in_tok, out_tok)
        audit.charge("lead", in_tok, out_tok, cost)
        audit.record("lead_call", "lead", {
            "stage": stage, "model": self.budgets.model,
            "input_tokens": in_tok, "output_tokens": out_tok, "cost_usd": cost,
        })

        text = self._extract_text(response)
        obj, perr = self._parse_json(text)
        if perr is not None:
            return None, f"{stage}: parse failed ({perr})"
        parsed, verr = validator(obj)
        if verr is not None:
            return None, f"{stage}: validation failed ({verr})"
        return parsed, None

    def _budget_tripped(self, audit: SystemAudit) -> bool:
        if audit.total_input_tokens > self.budgets.max_total_input_tokens:
            audit.record("budget_trip", "lead", {"budget": "tokens"})
            return True
        if audit.total_cost_usd > self.budgets.max_total_cost_usd:
            audit.record("budget_trip", "lead", {"budget": "cost"})
            return True
        return False

    def _fail(self, question, audit, outcome, reason, *, plan=None, findings=()):
        audit.record("final", "lead", {"outcome": outcome, "reason": reason})
        return ResearchReport(
            question=question, outcome=outcome, plan=plan,
            findings=tuple(findings), draft=None, failure_reason=reason,
        )

    @staticmethod
    def _extract_text(message) -> str:
        parts: list[str] = []
        for block in getattr(message, "content", []) or []:
            t = getattr(block, "text", None)
            if isinstance(t, str):
                parts.append(t)
        return "\n".join(parts).strip()

    @staticmethod
    def _parse_json(text: str) -> tuple[Any, str | None]:
        if not text:
            return None, "empty response"
        candidates = [text]
        m = _FENCE_RE.search(text)
        if m:
            candidates.insert(0, m.group(1))
        last_err = "no candidate"
        for cand in candidates:
            try:
                return json.loads(cand), None
            except json.JSONDecodeError as exc:
                last_err = f"json decode: {exc.msg} at {exc.pos}"
        return None, last_err

    @staticmethod
    def _finding_to_dict(f: Finding) -> dict[str, Any]:
        return {
            "sub_question_id": f.sub_question_id,
            "claim": f.claim,
            "citation_url": f.citation_url,
            "confidence": f.confidence,
            "source_title": f.source_title,
        }
