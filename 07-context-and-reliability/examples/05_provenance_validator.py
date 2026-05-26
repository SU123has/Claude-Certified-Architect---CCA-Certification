"""Example 05 — Provenance validator (Lesson 6.5).

Validates a synthesis answer's citations and classifies each claim
as one of:

- `well_established` — supported by ≥2 sources with verbatim quotes.
- `contested` — supported sources disagree (numeric mismatch
  detected, or explicit contradiction marker).
- `model_inference` — claim has no supporting quote in any source.

Provides:

- `validate_supporting_quote` — fuzzy-match a quote against source
  text.
- `classify_claim` — apply the three-status rule.
- `validate_answer` — top-level pipeline returning a
  `ValidationReport`.

No LLM call is made; this is the deterministic post-processor that
comes *after* the model emits structured claims.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Literal


ClaimStatus = Literal["well_established", "contested", "model_inference"]


@dataclass
class Source:
    id: str
    title: str
    text: str


@dataclass
class ClaimInput:
    """A claim emitted by the model, with proposed sources & quotes."""
    text: str
    supports: list["SupportRef"] = field(default_factory=list)


@dataclass
class SupportRef:
    source_id: str
    quote: str


@dataclass
class ValidatedClaim:
    text: str
    status: ClaimStatus
    valid_sources: list[str] = field(default_factory=list)
    invalid_sources: list[str] = field(default_factory=list)  # rejected citations
    reason: str = ""


@dataclass
class ValidationReport:
    claims: list[ValidatedClaim]
    invalid_citation_count: int
    contested_claims: list[ValidatedClaim] = field(default_factory=list)
    unsupported_claims: list[ValidatedClaim] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Quote validation                                                             #
# --------------------------------------------------------------------------- #


def _normalize(s: str) -> str:
    """Collapse whitespace and lowercase for fuzzy matching."""
    return re.sub(r"\s+", " ", s).strip().lower()


def validate_supporting_quote(
    quote: str,
    source_text: str,
    *,
    min_similarity: float = 0.85,
) -> bool:
    """True if `quote` appears in `source_text` either literally or via
    a high-similarity fuzzy match.

    Pure (no LLM, no IO). Deterministic.
    """
    q = _normalize(quote)
    src = _normalize(source_text)
    if not q:
        return False
    if q in src:
        return True
    # Fuzzy fallback: scan windows of similar length.
    window = max(len(q), 1)
    best = 0.0
    step = max(window // 4, 1)
    for i in range(0, max(len(src) - window, 0) + 1, step):
        ratio = SequenceMatcher(None, q, src[i : i + window]).ratio()
        if ratio > best:
            best = ratio
            if best >= min_similarity:
                return True
    return best >= min_similarity


# --------------------------------------------------------------------------- #
# Numeric / contradiction detection                                            #
# --------------------------------------------------------------------------- #


# Match meaningful numeric values: requires at least 2 digits OR a decimal
# point. This avoids treating quarter indices like 'Q3' or list numbers as
# disagreement signals.
_NUMBER_RE = re.compile(r"-?(?:\d+\.\d+|\d{2,})")


def _numbers_in(text: str) -> list[str]:
    return _NUMBER_RE.findall(text)


def quotes_disagree(quotes: list[str]) -> bool:
    """Heuristic: if quotes contain different sets of numeric values,
    they likely disagree on a fact."""
    if len(quotes) < 2:
        return False
    sets = [tuple(sorted(_numbers_in(q))) for q in quotes]
    # All-same → no disagreement. Different → contested.
    return len(set(sets)) > 1 and any(s for s in sets)


# --------------------------------------------------------------------------- #
# Classification                                                               #
# --------------------------------------------------------------------------- #


def classify_claim(
    claim: ClaimInput,
    sources: dict[str, Source],
    *,
    min_similarity: float = 0.85,
) -> ValidatedClaim:
    valid: list[str] = []
    invalid: list[str] = []
    quotes_kept: list[str] = []

    for ref in claim.supports:
        src = sources.get(ref.source_id)
        if src is None:
            invalid.append(ref.source_id)
            continue
        if validate_supporting_quote(ref.quote, src.text, min_similarity=min_similarity):
            valid.append(ref.source_id)
            quotes_kept.append(ref.quote)
        else:
            invalid.append(ref.source_id)

    if not valid:
        return ValidatedClaim(
            text=claim.text,
            status="model_inference",
            valid_sources=[],
            invalid_sources=invalid,
            reason="no source produced a supporting quote",
        )

    if quotes_disagree(quotes_kept):
        return ValidatedClaim(
            text=claim.text,
            status="contested",
            valid_sources=valid,
            invalid_sources=invalid,
            reason=f"sources disagree on numeric content: {quotes_kept}",
        )

    if len(valid) >= 2:
        return ValidatedClaim(
            text=claim.text,
            status="well_established",
            valid_sources=valid,
            invalid_sources=invalid,
        )

    # Single-source support: treat as weak — escalate to model_inference
    # unless explicitly allowed by caller. Renderer can decide.
    return ValidatedClaim(
        text=claim.text,
        status="model_inference",
        valid_sources=valid,
        invalid_sources=invalid,
        reason="only one source supports this claim",
    )


# --------------------------------------------------------------------------- #
# Top-level pipeline                                                           #
# --------------------------------------------------------------------------- #


def validate_answer(
    claims: list[ClaimInput],
    sources: list[Source],
    *,
    min_similarity: float = 0.85,
) -> ValidationReport:
    src_map = {s.id: s for s in sources}
    validated = [classify_claim(c, src_map, min_similarity=min_similarity) for c in claims]
    invalid_count = sum(len(v.invalid_sources) for v in validated)
    return ValidationReport(
        claims=validated,
        invalid_citation_count=invalid_count,
        contested_claims=[v for v in validated if v.status == "contested"],
        unsupported_claims=[v for v in validated if v.status == "model_inference"],
    )
