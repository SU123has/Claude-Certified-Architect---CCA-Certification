"""Structured I/O schemas for the CI/CD review pipeline.

Every stage's output is validated *here* before the pipeline advances.
Each validator returns ``(parsed, None)`` on success or
``(None, "reason")`` on failure — keeping control flow explicit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# --------------------------------------------------------------------------- #
# Common enums                                                                 #
# --------------------------------------------------------------------------- #


Risk = Literal["low", "medium", "high", "critical"]
RISK_RANK: dict[str, int] = {"low": 0, "medium": 1, "high": 2, "critical": 3}

Severity = Literal["info", "warning", "error", "blocker"]
SEVERITY_RANK: dict[str, int] = {"info": 0, "warning": 1, "error": 2, "blocker": 3}

Verdict = Literal["approve", "request_changes", "block"]
ChangeKind = Literal["added", "modified", "deleted"]


# --------------------------------------------------------------------------- #
# Pull request input                                                           #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class FileDiff:
    path: str
    kind: ChangeKind
    content: str          # full new file content; "" for deleted
    additions: int = 0
    deletions: int = 0


@dataclass(frozen=True)
class PullRequest:
    pr_id: str
    title: str
    files: tuple[FileDiff, ...]


def validate_pr(
    pr: PullRequest,
    *,
    max_files: int = 50,
    max_bytes_per_file: int = 200_000,
) -> str | None:
    if not pr.pr_id.strip():
        return "pr.pr_id required"
    if not pr.title.strip():
        return "pr.title required"
    if not pr.files:
        return "pr.files must be non-empty"
    if len(pr.files) > max_files:
        return f"pr has {len(pr.files)} files, exceeds {max_files}"
    seen: set[str] = set()
    for f in pr.files:
        if not f.path.strip():
            return "file.path required"
        if ".." in f.path or f.path.startswith("/"):
            return f"file.path {f.path!r} must be repo-relative"
        if f.path in seen:
            return f"duplicate file.path {f.path!r}"
        seen.add(f.path)
        if f.kind not in ("added", "modified", "deleted"):
            return f"file.kind invalid for {f.path}"
        if f.kind == "deleted" and f.content:
            return f"deleted file {f.path} must have empty content"
        if len(f.content.encode("utf-8")) > max_bytes_per_file:
            return f"file {f.path} exceeds max_bytes_per_file"
    return None


# --------------------------------------------------------------------------- #
# Stage 1 — Triage                                                             #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class FileTriage:
    path: str
    language: str
    risk: Risk
    reasons: tuple[str, ...] = ()


def validate_triage(raw: Any) -> tuple[FileTriage | None, str | None]:
    if not isinstance(raw, dict):
        return None, "triage must be an object"
    path = raw.get("path")
    language = raw.get("language")
    risk = raw.get("risk")
    if not isinstance(path, str) or not path.strip():
        return None, "triage.path required"
    if not isinstance(language, str) or not language.strip():
        return None, "triage.language required"
    if risk not in RISK_RANK:
        return None, f"triage.risk must be one of {sorted(RISK_RANK)}"
    reasons_raw = raw.get("reasons", [])
    if not isinstance(reasons_raw, list):
        return None, "triage.reasons must be a list"
    reasons = tuple(str(r) for r in reasons_raw if isinstance(r, str) and r.strip())
    return FileTriage(path=path.strip(), language=language.strip(), risk=risk, reasons=reasons), None


# --------------------------------------------------------------------------- #
# Stage 2 / 3 — Findings                                                       #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Finding:
    file_path: str
    line: int             # 1-based; 0 means file-level
    severity: Severity
    category: str         # "style" | "bug" | "security" | "performance" | ...
    message: str
    suggestion: str = ""

    def dedupe_key(self) -> tuple[str, int, str, str]:
        return (self.file_path, self.line, self.category, self.message.strip().lower())


@dataclass(frozen=True)
class FileFindings:
    file_path: str
    findings: tuple[Finding, ...]


def validate_findings(raw: Any, *, file_path: str) -> tuple[FileFindings | None, str | None]:
    if not isinstance(raw, dict):
        return None, "findings must be an object"
    findings_raw = raw.get("findings")
    if not isinstance(findings_raw, list):
        return None, "findings.findings must be a list"
    out: list[Finding] = []
    for i, item in enumerate(findings_raw):
        if not isinstance(item, dict):
            return None, f"findings[{i}] must be an object"
        line = item.get("line", 0)
        severity = item.get("severity")
        category = item.get("category", "")
        message = item.get("message", "")
        suggestion = item.get("suggestion", "")
        if severity not in SEVERITY_RANK:
            return None, f"findings[{i}].severity invalid"
        if not isinstance(category, str) or not category.strip():
            return None, f"findings[{i}].category required"
        if not isinstance(message, str) or not message.strip():
            return None, f"findings[{i}].message required"
        if not isinstance(line, int) or line < 0:
            return None, f"findings[{i}].line must be non-negative int"
        if not isinstance(suggestion, str):
            return None, f"findings[{i}].suggestion must be string"
        out.append(Finding(
            file_path=file_path,
            line=line,
            severity=severity,
            category=category.strip(),
            message=message.strip(),
            suggestion=suggestion.strip(),
        ))
    return FileFindings(file_path=file_path, findings=tuple(out)), None


# --------------------------------------------------------------------------- #
# Stage 5 — Gate                                                               #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class GateDecision:
    verdict: Verdict
    rationale: str
    blockers: tuple[str, ...] = ()


def validate_gate(raw: Any) -> tuple[GateDecision | None, str | None]:
    if not isinstance(raw, dict):
        return None, "gate must be an object"
    verdict = raw.get("verdict")
    rationale = raw.get("rationale", "")
    blockers_raw = raw.get("blockers", [])
    if verdict not in ("approve", "request_changes", "block"):
        return None, "gate.verdict invalid"
    if not isinstance(rationale, str) or not rationale.strip():
        return None, "gate.rationale required"
    if not isinstance(blockers_raw, list):
        return None, "gate.blockers must be a list"
    blockers = tuple(str(b) for b in blockers_raw if isinstance(b, str) and b.strip())
    if verdict == "block" and not blockers:
        return None, "gate.blockers required when verdict='block'"
    return GateDecision(verdict=verdict, rationale=rationale.strip(), blockers=blockers), None


# --------------------------------------------------------------------------- #
# Final report                                                                 #
# --------------------------------------------------------------------------- #


Outcome = Literal["completed", "rejected_input", "parse_failed", "validation_failed", "budget_exceeded"]


@dataclass
class PullRequestReport:
    pr_id: str
    outcome: Outcome
    triages: tuple[FileTriage, ...]
    findings: tuple[Finding, ...]
    gate: GateDecision | None
    failure_reason: str | None = None
