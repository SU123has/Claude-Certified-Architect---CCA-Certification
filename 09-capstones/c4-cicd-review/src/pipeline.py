"""The scatter-gather pipeline orchestrator.

Single class: ``ReviewPipeline``. Five stages run host-side, each with
its own prompt + model. Per-file work is independent and could fan
out in parallel; the current loop is synchronous for test determinism.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from lib.anthropic_client import estimate_cost_usd

from aggregator import aggregate
from prompts import GATE_PROMPT, REVIEWER_PROMPT, SECURITY_PROMPT, TRIAGE_PROMPT
from schemas import (
    Finding,
    FileFindings,
    FileTriage,
    GateDecision,
    PullRequest,
    PullRequestReport,
    RISK_RANK,
    validate_findings,
    validate_gate,
    validate_pr,
    validate_triage,
)
from telemetry import PipelineAudit


_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


# --------------------------------------------------------------------------- #
# Configuration                                                                #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class StageConfig:
    model: str
    temperature: float
    max_tokens: int


@dataclass(frozen=True)
class PipelineConfig:
    triage: StageConfig = StageConfig("claude-haiku-4", 0.0, 512)
    reviewer: StageConfig = StageConfig("claude-sonnet-4-5", 0.1, 1024)
    security: StageConfig = StageConfig("claude-sonnet-4-5", 0.0, 1024)
    gate: StageConfig = StageConfig("claude-opus-4", 0.0, 512)
    security_scan_risk_floor: str = "high"
    max_files_per_pr: int = 50
    max_bytes_per_file: int = 200_000
    max_input_tokens: int = 200_000
    max_cost_usd: float = 2.50


# --------------------------------------------------------------------------- #
# Pipeline                                                                     #
# --------------------------------------------------------------------------- #


class ReviewPipeline:
    def __init__(self, *, client: Any, config: PipelineConfig | None = None) -> None:
        self.client = client
        self.config = config or PipelineConfig()

    # ----------------------------------------------------------------- public

    def run(self, pr: PullRequest) -> tuple[PullRequestReport, PipelineAudit]:
        audit = PipelineAudit(pr_id=pr.pr_id)

        # Stage 0 — validate input
        err = validate_pr(
            pr,
            max_files=self.config.max_files_per_pr,
            max_bytes_per_file=self.config.max_bytes_per_file,
        )
        if err is not None:
            return self._fail(pr, audit, "rejected_input", err)

        # Stage 1 — triage
        audit.record("stage_start", "triage")
        triages: list[FileTriage] = []
        for f in pr.files:
            t, fail = self._stage_call(
                stage="triage",
                cfg=self.config.triage,
                system=TRIAGE_PROMPT,
                user=json.dumps({"path": f.path, "kind": f.kind, "content": f.content}, sort_keys=True),
                validator=validate_triage,
                audit=audit,
            )
            if fail is not None:
                return self._fail(pr, audit, fail[0], fail[1], triages=tuple(triages))
            triages.append(t)
        audit.record("stage_end", "triage", {"count": len(triages)})

        if self._budget_tripped(audit):
            return self._fail(pr, audit, "budget_exceeded", "tripped after triage", triages=tuple(triages))

        # Stage 2 — lint review
        audit.record("stage_start", "reviewer")
        review_findings: list[list[Finding]] = []
        for f in pr.files:
            ff, fail = self._stage_call(
                stage="reviewer",
                cfg=self.config.reviewer,
                system=REVIEWER_PROMPT,
                user=json.dumps({"path": f.path, "content": f.content}, sort_keys=True),
                validator=lambda raw, p=f.path: validate_findings(raw, file_path=p),
                audit=audit,
            )
            if fail is not None:
                return self._fail(pr, audit, fail[0], fail[1], triages=tuple(triages))
            review_findings.append(list(ff.findings))
        audit.record("stage_end", "reviewer", {"files": len(pr.files)})

        if self._budget_tripped(audit):
            return self._fail(pr, audit, "budget_exceeded", "tripped after review",
                               triages=tuple(triages), findings=aggregate(review_findings))

        # Stage 3 — security (risk-routed)
        audit.record("stage_start", "security")
        floor = RISK_RANK[self.config.security_scan_risk_floor]
        security_findings: list[list[Finding]] = []
        triage_by_path = {t.path: t for t in triages}
        for f in pr.files:
            t = triage_by_path.get(f.path)
            if t is None or RISK_RANK[t.risk] < floor:
                audit.record("routing_skip", "security", {"path": f.path, "risk": t.risk if t else None})
                continue
            ff, fail = self._stage_call(
                stage="security",
                cfg=self.config.security,
                system=SECURITY_PROMPT,
                user=json.dumps({"path": f.path, "content": f.content, "risk": t.risk}, sort_keys=True),
                validator=lambda raw, p=f.path: validate_findings(raw, file_path=p),
                audit=audit,
            )
            if fail is not None:
                return self._fail(pr, audit, fail[0], fail[1], triages=tuple(triages))
            for finding in ff.findings:
                if finding.category != "security":
                    return self._fail(
                        pr, audit, "validation_failed",
                        f"security stage returned non-security finding for {f.path}",
                        triages=tuple(triages),
                    )
            security_findings.append(list(ff.findings))
        audit.record("stage_end", "security", {"files_scanned": len(security_findings)})

        # Stage 4 — aggregate locally
        all_findings = aggregate(review_findings + security_findings)

        if self._budget_tripped(audit):
            return self._fail(pr, audit, "budget_exceeded", "tripped before gate",
                               triages=tuple(triages), findings=all_findings)

        # Stage 5 — gate
        audit.record("stage_start", "gate")
        gate_payload = {
            "triages": [{"path": t.path, "risk": t.risk, "language": t.language} for t in triages],
            "findings": [self._finding_to_dict(f) for f in all_findings],
        }
        gate, fail = self._stage_call(
            stage="gate",
            cfg=self.config.gate,
            system=GATE_PROMPT,
            user=json.dumps(gate_payload, sort_keys=True),
            validator=validate_gate,
            audit=audit,
        )
        if fail is not None:
            return self._fail(pr, audit, fail[0], fail[1], triages=tuple(triages), findings=all_findings)
        audit.record("stage_end", "gate", {"verdict": gate.verdict})

        report = PullRequestReport(
            pr_id=pr.pr_id,
            outcome="completed",
            triages=tuple(triages),
            findings=all_findings,
            gate=gate,
        )
        audit.record("final", "pipeline", {
            "outcome": "completed",
            "verdict": gate.verdict,
            "finding_count": len(all_findings),
            "total_cost_usd": audit.total_cost_usd,
        })
        return report, audit

    # ----------------------------------------------------------------- helpers

    def _stage_call(self, *, stage, cfg, system, user, validator, audit):
        response = self.client.messages.create(
            model=cfg.model,
            max_tokens=cfg.max_tokens,
            temperature=cfg.temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        in_tok = getattr(response.usage, "input_tokens", 0)
        out_tok = getattr(response.usage, "output_tokens", 0)
        cost = estimate_cost_usd(cfg.model, in_tok, out_tok)
        audit.charge(stage, in_tok, out_tok, cost)
        audit.record("model_call", stage, {
            "model": cfg.model, "input_tokens": in_tok,
            "output_tokens": out_tok, "cost_usd": cost,
        })

        text = self._extract_text(response)
        obj, perr = self._parse_json(text)
        if perr is not None:
            audit.record("parse_error", stage, {"error": perr, "preview": text[:200]})
            return None, ("parse_failed", f"{stage}: {perr}")
        parsed, verr = validator(obj)
        if verr is not None:
            audit.record("validation_error", stage, {"error": verr})
            return None, ("validation_failed", f"{stage}: {verr}")
        return parsed, None

    def _budget_tripped(self, audit: PipelineAudit) -> bool:
        if audit.total_input_tokens > self.config.max_input_tokens:
            audit.record("budget_trip", "pipeline", {"budget": "tokens"})
            return True
        if audit.total_cost_usd > self.config.max_cost_usd:
            audit.record("budget_trip", "pipeline", {"budget": "cost"})
            return True
        return False

    def _fail(self, pr, audit, outcome, reason, *, triages=(), findings=()) -> tuple[PullRequestReport, PipelineAudit]:
        audit.record("final", "pipeline", {"outcome": outcome, "reason": reason})
        return PullRequestReport(
            pr_id=pr.pr_id,
            outcome=outcome,
            triages=triages,
            findings=tuple(findings),
            gate=None,
            failure_reason=reason,
        ), audit

    @staticmethod
    def _extract_text(message: Any) -> str:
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
            "file_path": f.file_path, "line": f.line, "severity": f.severity,
            "category": f.category, "message": f.message,
        }
