"""Example 04 — Stratified review queue (Lesson 6.4).

Builds a field-level review queue from a population of extraction
results, given:

- Per-document stratum (novel_vendor / low_confidence / high_value /
  regulatory / routine).
- Per-field confidence (high / medium / low).
- A QA budget in minutes.

Returns a queue prioritized by (stratum_weight × field_risk) / cost,
greedily packed under the budget — i.e., a classic 0/1 knapsack
approximation.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from typing import Literal


Stratum = Literal[
    "novel_vendor", "low_confidence", "high_value", "regulatory", "routine"
]
FieldConfidence = Literal["high", "medium", "low"]


@dataclass
class ExtractedField:
    name: str
    value: str
    confidence: FieldConfidence


@dataclass
class Document:
    doc_id: str
    stratum: Stratum
    fields: list[ExtractedField]


@dataclass
class ReviewItem:
    doc_id: str
    field_name: str
    stratum: Stratum
    confidence: FieldConfidence
    priority: float
    estimated_minutes: float


# Stratum weight = how much we care about reviewing this stratum.
STRATUM_WEIGHT: dict[Stratum, float] = {
    "novel_vendor": 3.0,
    "low_confidence": 2.5,
    "high_value": 2.0,
    "regulatory": 4.0,    # compliance dominates
    "routine": 0.5,
}

# Fields that are inherently high-stakes (override their per-field confidence).
HIGH_STAKES_FIELDS: set[str] = {"vendor", "tax", "total", "due_date"}

# Per-field "risk" given the model's reported confidence.
CONFIDENCE_RISK: dict[FieldConfidence, float] = {
    "high": 0.1,
    "medium": 1.0,
    "low": 3.0,
}

MINUTES_PER_FIELD = 0.3  # 18 seconds


# --------------------------------------------------------------------------- #
# Field selection                                                              #
# --------------------------------------------------------------------------- #


def fields_to_review(doc: Document) -> list[ExtractedField]:
    """Pick fields per L6.4:

    - All `low`-confidence fields.
    - `medium`-confidence fields that are high-stakes.
    - `high`-confidence fields ONLY if the doc is in `regulatory`
      stratum (defense-in-depth on compliance).
    """
    out: list[ExtractedField] = []
    for f in doc.fields:
        if f.confidence == "low":
            out.append(f)
        elif f.confidence == "medium" and f.name in HIGH_STAKES_FIELDS:
            out.append(f)
        elif f.confidence == "high" and doc.stratum == "regulatory":
            out.append(f)
    return out


# --------------------------------------------------------------------------- #
# Queue builder                                                                #
# --------------------------------------------------------------------------- #


def _priority(stratum: Stratum, confidence: FieldConfidence, field_name: str) -> float:
    base = STRATUM_WEIGHT[stratum] * CONFIDENCE_RISK[confidence]
    if field_name in HIGH_STAKES_FIELDS:
        base *= 1.5
    return base


def build_review_queue(
    documents: list[Document],
    qa_capacity_minutes: float,
    *,
    control_fraction: float = 0.05,
) -> list[ReviewItem]:
    """Construct the prioritized review queue under a budget.

    A small `control_fraction` of the budget is reserved for a
    **random control stratum** (drift detection) — here we
    approximate by sampling deterministically from `routine` docs
    with `high` confidence that would otherwise never be reviewed.
    """
    # 1. Build candidate items.
    candidates: list[ReviewItem] = []
    for doc in documents:
        for f in fields_to_review(doc):
            candidates.append(
                ReviewItem(
                    doc_id=doc.doc_id,
                    field_name=f.name,
                    stratum=doc.stratum,
                    confidence=f.confidence,
                    priority=_priority(doc.stratum, f.confidence, f.name),
                    estimated_minutes=MINUTES_PER_FIELD,
                )
            )

    # 2. Reserve a control fraction of the budget for routine-high samples.
    main_budget = qa_capacity_minutes * (1.0 - control_fraction)
    ctrl_budget = qa_capacity_minutes - main_budget

    # 3. Greedy by priority/cost (knapsack approximation).
    candidates.sort(key=lambda c: c.priority / max(c.estimated_minutes, 0.001), reverse=True)
    queue: list[ReviewItem] = []
    used = 0.0
    for c in candidates:
        if used + c.estimated_minutes > main_budget:
            continue
        queue.append(c)
        used += c.estimated_minutes

    # 4. Control samples: from routine docs, sample high-confidence fields
    #    not already in the queue, deterministically.
    if ctrl_budget >= MINUTES_PER_FIELD:
        seen = {(q.doc_id, q.field_name) for q in queue}
        controls: list[ReviewItem] = []
        for doc in documents:
            if doc.stratum != "routine":
                continue
            for f in doc.fields:
                if f.confidence != "high":
                    continue
                if (doc.doc_id, f.name) in seen:
                    continue
                controls.append(
                    ReviewItem(
                        doc_id=doc.doc_id,
                        field_name=f.name,
                        stratum=doc.stratum,
                        confidence=f.confidence,
                        priority=0.0,
                        estimated_minutes=MINUTES_PER_FIELD,
                    )
                )
        # Deterministic ordering by (doc_id, field_name).
        controls.sort(key=lambda c: (c.doc_id, c.field_name))
        for c in controls:
            if ctrl_budget < c.estimated_minutes:
                break
            queue.append(c)
            ctrl_budget -= c.estimated_minutes

    return queue


@dataclass
class QueueStats:
    items: int
    minutes_used: float
    items_by_stratum: dict[str, int]
    items_by_confidence: dict[str, int]


def summarize_queue(queue: list[ReviewItem]) -> QueueStats:
    by_strat: dict[str, int] = {}
    by_conf: dict[str, int] = {}
    minutes = 0.0
    for q in queue:
        by_strat[q.stratum] = by_strat.get(q.stratum, 0) + 1
        by_conf[q.confidence] = by_conf.get(q.confidence, 0) + 1
        minutes += q.estimated_minutes
    return QueueStats(
        items=len(queue),
        minutes_used=minutes,
        items_by_stratum=by_strat,
        items_by_confidence=by_conf,
    )
