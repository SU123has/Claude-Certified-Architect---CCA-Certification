"""PII masker for the support agent.

Deterministic regex-based redaction. Runs BEFORE any text crosses
the LLM boundary so the model never observes raw PII. This is a
defence-in-depth control — it pairs with (not replaces) tenant
isolation in :mod:`policy` and capability gating in :mod:`capabilities`.

CS adjacency
------------
- **Regex security / ReDoS.** All patterns here are linear-time: no
  nested quantifiers, no overlapping alternations, no catastrophic
  backtracking. We compile once at import time so we never pay the
  compile cost on the hot path. For very large match sets in a real
  system, an Aho–Corasick automaton or a Hyperscan binding would
  outperform Python ``re``; for our message-sized inputs, ``re`` is
  fine and is *auditable*.
- **Determinism.** Same input → same output, same placeholder for
  the same value within a run. The masker maintains a per-call
  forward map (original → placeholder) so the audit log can show
  the operator what was redacted without leaking it to the LLM.
- **Defence in depth.** Detection without enforcement is theatre.
  ``mask_pii`` always returns redacted text; callers must not opt
  out. The agent's ``run()`` is the choke point.

Out of scope
------------
- Names, addresses, free-form medical/financial details. Those need
  an NER model. We mask the structured leaks that account for the
  overwhelming majority of accidental disclosures: emails, phone
  numbers, credit-card-shaped digit runs (Luhn-validated), US SSNs,
  IPv4 addresses, and obvious API-key shapes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# --------------------------------------------------------------------------- #
# Patterns — all linear-time, all anchored with explicit boundaries.          #
# --------------------------------------------------------------------------- #


_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}\b"
)

# E.164-ish or US-formatted phone. Requires 10–15 digits in total with
# optional separators. We deliberately avoid matching short numbers.
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)"
)

# US SSN — NNN-NN-NNNN. Reject 000-, 666-, and 9NN- per SSA rules.
_SSN_RE = re.compile(
    r"\b(?!000|666|9\d{2})\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b"
)

# Candidate credit-card digit runs: 13–19 digits with optional spaces/dashes.
_CC_RE = re.compile(
    r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)"
)

# IPv4 — each octet 0–255.
_IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1\d{2}|[1-9]?\d)\.){3}"
    r"(?:25[0-5]|2[0-4]\d|1\d{2}|[1-9]?\d)\b"
)

# Common API-key prefixes. Conservative: only flag obvious shapes.
_API_KEY_RE = re.compile(
    r"\b(?:sk-(?:ant-|live-|test-)?[A-Za-z0-9_-]{16,}|"
    r"AKIA[0-9A-Z]{16}|"            # AWS access key id
    r"ghp_[A-Za-z0-9]{20,}|"        # GitHub personal access token
    r"xox[abprs]-[A-Za-z0-9-]{10,})\b"  # Slack tokens
)


def _luhn_valid(digits: str) -> bool:
    """Return True iff ``digits`` (after stripping separators) satisfies Luhn."""

    s = re.sub(r"[ -]", "", digits)
    if not s.isdigit() or not (13 <= len(s) <= 19):
        return False
    total = 0
    parity = len(s) % 2
    for i, ch in enumerate(s):
        d = ord(ch) - 48
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


# --------------------------------------------------------------------------- #
# Public API                                                                  #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PIIFinding:
    kind: str          # 'email' | 'phone' | 'ssn' | 'credit_card' | 'ipv4' | 'api_key'
    placeholder: str   # e.g. '[EMAIL_1]'
    original: str      # raw matched text (kept in audit log, never sent to LLM)


@dataclass
class MaskResult:
    text: str
    findings: list[PIIFinding] = field(default_factory=list)

    @property
    def had_pii(self) -> bool:
        return bool(self.findings)


def mask_pii(text: str) -> MaskResult:
    """Return ``text`` with PII replaced by stable placeholders.

    The same ``(kind, original)`` pair within a single call always
    produces the same placeholder (e.g. two occurrences of the same
    email get ``[EMAIL_1]`` both times). This preserves correlation
    inside the prompt while removing the raw value.
    """

    if not isinstance(text, str):
        raise TypeError("mask_pii expects str")

    findings: list[PIIFinding] = []
    counters: dict[str, int] = {}
    # original → placeholder, scoped per kind, so identical values collapse.
    seen: dict[tuple[str, str], str] = {}

    def _replace(kind: str, match_text: str) -> str:
        key = (kind, match_text)
        if key in seen:
            return seen[key]
        counters[kind] = counters.get(kind, 0) + 1
        placeholder = f"[{kind.upper()}_{counters[kind]}]"
        seen[key] = placeholder
        findings.append(PIIFinding(kind=kind, placeholder=placeholder, original=match_text))
        return placeholder

    # Order matters: mask the most-specific patterns first so a credit
    # card isn't partially eaten by the phone regex.
    out = text

    def _sub(regex: re.Pattern[str], kind: str, *, validator=None) -> None:
        nonlocal out

        def _on_match(m: re.Match[str]) -> str:
            raw = m.group(0)
            if validator is not None and not validator(raw):
                return raw
            return _replace(kind, raw)

        out = regex.sub(_on_match, out)

    _sub(_API_KEY_RE, "api_key")
    _sub(_SSN_RE, "ssn")
    _sub(_CC_RE, "credit_card", validator=_luhn_valid)
    _sub(_EMAIL_RE, "email")
    _sub(_PHONE_RE, "phone")
    _sub(_IPV4_RE, "ipv4")

    return MaskResult(text=out, findings=findings)
