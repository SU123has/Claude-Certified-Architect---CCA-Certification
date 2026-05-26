"""Structured schemas for the research system."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TYPE_CHECKING

if TYPE_CHECKING:
    from conflicts import Conflict


Confidence = Literal["low", "medium", "high"]
Status = Literal["complete", "partial", "failed"]
Outcome = Literal[
    "completed",
    "plan_failed",
    "synth_failed",
    "citation_violation",
    "budget_exceeded",
    "no_findings",
    "conflict_unresolved",
]


# --------------------------------------------------------------------------- #
# Plan                                                                         #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class SubQuestion:
    id: str
    question: str
    rationale: str = ""


@dataclass(frozen=True)
class ResearchPlan:
    question: str
    sub_questions: tuple[SubQuestion, ...]


def validate_plan(raw: Any, *, max_sub_questions: int = 5) -> tuple[ResearchPlan | None, str | None]:
    if not isinstance(raw, dict):
        return None, "plan must be an object"
    question = raw.get("question")
    sqs_raw = raw.get("sub_questions")
    if not isinstance(question, str) or not question.strip():
        return None, "plan.question required"
    if not isinstance(sqs_raw, list) or not sqs_raw:
        return None, "plan.sub_questions must be a non-empty list"
    if len(sqs_raw) > max_sub_questions:
        return None, f"plan.sub_questions exceeds max={max_sub_questions}"
    seen: set[str] = set()
    sqs: list[SubQuestion] = []
    for i, s in enumerate(sqs_raw):
        if not isinstance(s, dict):
            return None, f"plan.sub_questions[{i}] must be an object"
        sid = s.get("id") or f"Q{i + 1}"
        text = s.get("question")
        if not isinstance(text, str) or not text.strip():
            return None, f"plan.sub_questions[{i}].question required"
        if sid in seen:
            return None, f"duplicate sub_question id {sid!r}"
        seen.add(sid)
        sqs.append(SubQuestion(id=str(sid), question=text.strip(), rationale=str(s.get("rationale", ""))))
    return ResearchPlan(question=question.strip(), sub_questions=tuple(sqs)), None


# --------------------------------------------------------------------------- #
# Findings (subagent output)                                                   #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Finding:
    sub_question_id: str
    claim: str
    citation_url: str
    confidence: Confidence
    source_title: str = ""


@dataclass(frozen=True)
class SubagentReport:
    sub_question_id: str
    findings: tuple[Finding, ...]
    status: Status
    note: str = ""


# --------------------------------------------------------------------------- #
# Final report (lead synthesis)                                                #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class ReportSection:
    heading: str
    body: str
    citations: tuple[str, ...]    # citation URLs


@dataclass(frozen=True)
class ReportDraft:
    question: str
    summary: str
    sections: tuple[ReportSection, ...]


def validate_report(raw: Any) -> tuple[ReportDraft | None, str | None]:
    if not isinstance(raw, dict):
        return None, "report must be an object"
    question = raw.get("question")
    summary = raw.get("summary")
    sections_raw = raw.get("sections")
    if not isinstance(question, str) or not question.strip():
        return None, "report.question required"
    if not isinstance(summary, str) or not summary.strip():
        return None, "report.summary required"
    if not isinstance(sections_raw, list) or not sections_raw:
        return None, "report.sections must be a non-empty list"
    sections: list[ReportSection] = []
    for i, s in enumerate(sections_raw):
        if not isinstance(s, dict):
            return None, f"report.sections[{i}] must be an object"
        heading = s.get("heading")
        body = s.get("body")
        citations_raw = s.get("citations", [])
        if not isinstance(heading, str) or not heading.strip():
            return None, f"report.sections[{i}].heading required"
        if not isinstance(body, str) or not body.strip():
            return None, f"report.sections[{i}].body required"
        if not isinstance(citations_raw, list):
            return None, f"report.sections[{i}].citations must be a list"
        citations = tuple(str(c) for c in citations_raw if isinstance(c, str) and c.strip())
        sections.append(ReportSection(heading=heading.strip(), body=body.strip(), citations=citations))
    return ReportDraft(question=question.strip(), summary=summary.strip(), sections=tuple(sections)), None


# --------------------------------------------------------------------------- #
# Final wrapper                                                                #
# --------------------------------------------------------------------------- #


@dataclass
class ResearchReport:
    question: str
    outcome: Outcome
    plan: ResearchPlan | None
    findings: tuple[Finding, ...]
    draft: ReportDraft | None
    uncited_urls: tuple[str, ...] = ()
    missing_sections: tuple[str, ...] = ()
    failure_reason: str | None = None
    conflicts: tuple["Conflict", ...] = ()
