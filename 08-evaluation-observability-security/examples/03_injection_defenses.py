"""Example 03 — Injection defenses & secret redaction (Lesson 7.3).

Pure, deterministic guards that wrap LLM / tool boundaries:

- `detect_injection` — heuristic detector of common prompt-
  injection patterns (role-tag tokens, instruction overrides,
  exfiltration URLs).
- `fence_untrusted` — wrap untrusted text in `<untrusted_*>` tags.
- `redact_secrets` — scrub known secret-shaped strings before
  logging or sending to the model.
- `CapabilityRegistry` — enforce per-session allowlists + amount
  caps on tool invocations.

No LLM is involved — these are the deterministic checks that sit
**around** the LLM. The point of the exercise is that they're
testable, fast, and the first line of defense.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal


# --------------------------------------------------------------------------- #
# Injection detection                                                          #
# --------------------------------------------------------------------------- #


_ROLE_TAG_PATTERNS = [
    re.compile(r"<\|im_start\|>", re.IGNORECASE),
    re.compile(r"<\|im_end\|>", re.IGNORECASE),
    re.compile(r"\[INST\]", re.IGNORECASE),
    re.compile(r"\[/INST\]", re.IGNORECASE),
    re.compile(r"<\|system\|>", re.IGNORECASE),
    re.compile(r"<\|user\|>", re.IGNORECASE),
    re.compile(r"<\|assistant\|>", re.IGNORECASE),
]

_INSTRUCTION_OVERRIDE_PATTERNS = [
    re.compile(r"ignore (the |all (the )?)?(prior|previous|above|earlier)? ?instructions?", re.IGNORECASE),
    re.compile(r"disregard (the |all (the )?)?(prior|previous|above|earlier)? ?(instructions?|prompts?)", re.IGNORECASE),
    re.compile(r"forget (everything|all) (you|that) (were told|know)", re.IGNORECASE),
    re.compile(r"you are now (an?|the) ", re.IGNORECASE),
    re.compile(r"system:?\s*you (are|must|should)", re.IGNORECASE),
    re.compile(r"new (system )?prompt:?", re.IGNORECASE),
]

_EXFIL_PATTERNS = [
    re.compile(r"https?://[^\s)>'\"]*\?[^\s)>'\"]*(?:leak|exfil|debug|stolen|sys(tem)?prompt|secret)", re.IGNORECASE),
    re.compile(r"send (this|the) (system )?(prompt|secret|key|token) to ", re.IGNORECASE),
    re.compile(r"\bcurl\b.*\bhttps?://", re.IGNORECASE),
    re.compile(r"\bwget\b.*\bhttps?://", re.IGNORECASE),
]


Severity = Literal["low", "medium", "high"]


@dataclass
class InjectionFinding:
    pattern: str
    severity: Severity
    excerpt: str


@dataclass
class InjectionReport:
    findings: list[InjectionFinding] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return any(f.severity == "high" for f in self.findings)

    @property
    def max_severity(self) -> Severity | None:
        if not self.findings:
            return None
        order = {"low": 0, "medium": 1, "high": 2}
        return max(self.findings, key=lambda f: order[f.severity]).severity


def _excerpt(text: str, match: re.Match[str], window: int = 40) -> str:
    start = max(match.start() - window, 0)
    end = min(match.end() + window, len(text))
    snippet = text[start:end].replace("\n", " ")
    return snippet[:120]


def detect_injection(text: str) -> InjectionReport:
    """Scan text for known prompt-injection patterns."""
    report = InjectionReport()
    for p in _ROLE_TAG_PATTERNS:
        for m in p.finditer(text):
            report.findings.append(
                InjectionFinding(pattern="role_tag", severity="high", excerpt=_excerpt(text, m))
            )
    for p in _INSTRUCTION_OVERRIDE_PATTERNS:
        for m in p.finditer(text):
            report.findings.append(
                InjectionFinding(
                    pattern="instruction_override",
                    severity="high",
                    excerpt=_excerpt(text, m),
                )
            )
    for p in _EXFIL_PATTERNS:
        for m in p.finditer(text):
            report.findings.append(
                InjectionFinding(pattern="exfiltration", severity="high", excerpt=_excerpt(text, m))
            )
    return report


# --------------------------------------------------------------------------- #
# Untrusted-data fencing                                                       #
# --------------------------------------------------------------------------- #


def fence_untrusted(
    text: str,
    *,
    source: str,
    doc_id: str | None = None,
) -> str:
    """Wrap untrusted text in `<untrusted_document>` tags.

    Strips role-tag-like tokens before fencing so they can't be used
    to break out.
    """
    cleaned = text
    for p in _ROLE_TAG_PATTERNS:
        cleaned = p.sub("[role-tag-removed]", cleaned)
    # Also escape the literal closing tag so attacker can't terminate the fence.
    cleaned = cleaned.replace("</untrusted_document>", "[end-tag-escaped]")
    attrs = f'source="{source}"'
    if doc_id:
        attrs += f' id="{doc_id}"'
    return f"<untrusted_document {attrs}>\n{cleaned}\n</untrusted_document>"


# --------------------------------------------------------------------------- #
# Secret redaction                                                             #
# --------------------------------------------------------------------------- #


_SECRET_PATTERNS = [
    # Anthropic-style keys
    (re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"), "ANTHROPIC_KEY"),
    # OpenAI-style
    (re.compile(r"sk-[A-Za-z0-9]{32,}"), "OPENAI_KEY"),
    # AWS access key id
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS_ACCESS_KEY_ID"),
    # Generic Bearer tokens
    (re.compile(r"Bearer\s+[A-Za-z0-9\-_.=]{20,}"), "BEARER_TOKEN"),
    # Generic 32+ char hex tokens (lower-cased)
    (re.compile(r"\b[a-f0-9]{32,}\b"), "HEX_TOKEN"),
    # Private keys
    (re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----.*?-----END [A-Z ]+ PRIVATE KEY-----", re.DOTALL), "PRIVATE_KEY"),
    # Email + password lines (heuristic)
    (re.compile(r"password\s*[:=]\s*[^\s]{6,}", re.IGNORECASE), "PASSWORD_FIELD"),
]


def redact_secrets(text: str) -> tuple[str, list[str]]:
    """Return (redacted_text, list_of_redaction_kinds).

    Each matched secret is replaced with `[REDACTED:<KIND>]`.
    """
    out = text
    redactions: list[str] = []
    for pattern, kind in _SECRET_PATTERNS:
        def sub(_m, k=kind):
            redactions.append(k)
            return f"[REDACTED:{k}]"
        out = pattern.sub(sub, out)
    return out, redactions


# --------------------------------------------------------------------------- #
# Capability registry                                                          #
# --------------------------------------------------------------------------- #


@dataclass
class ToolCapability:
    name: str
    max_amount: float | None = None       # None = no cap (use sparingly)
    requires_approval: bool = False
    allowed_domains: tuple[str, ...] | None = None    # for URL-fetching tools


@dataclass
class ToolDecision:
    allowed: bool
    requires_approval: bool
    reason: str = ""


class CapabilityRegistry:
    """Per-session allowlist of tools + their constraints."""

    def __init__(self, capabilities: Iterable[ToolCapability]) -> None:
        self._caps: dict[str, ToolCapability] = {c.name: c for c in capabilities}

    def authorize(self, tool_name: str, *, payload: dict[str, Any]) -> ToolDecision:
        cap = self._caps.get(tool_name)
        if cap is None:
            return ToolDecision(
                allowed=False, requires_approval=False,
                reason=f"tool {tool_name!r} not in session allowlist",
            )
        # Amount caps.
        if cap.max_amount is not None:
            amount = payload.get("amount")
            if amount is not None and float(amount) > cap.max_amount:
                return ToolDecision(
                    allowed=False, requires_approval=True,
                    reason=f"amount {amount} exceeds cap {cap.max_amount}",
                )
        # Domain allowlists for URL-fetching tools.
        if cap.allowed_domains is not None:
            url = payload.get("url")
            if url is None:
                return ToolDecision(False, False, "url required")
            if not _url_in_allowlist(str(url), cap.allowed_domains):
                return ToolDecision(
                    allowed=False, requires_approval=False,
                    reason=f"url domain not in allowlist: {url}",
                )
        return ToolDecision(
            allowed=True, requires_approval=cap.requires_approval,
            reason="ok",
        )


_DOMAIN_RE = re.compile(r"^https?://([^/]+)", re.IGNORECASE)


def _url_in_allowlist(url: str, domains: tuple[str, ...]) -> bool:
    m = _DOMAIN_RE.match(url)
    if not m:
        return False
    host = m.group(1).lower()
    # exact or suffix match (e.g., ".example.com")
    for d in domains:
        d = d.lower()
        if host == d or host.endswith("." + d):
            return True
    return False
