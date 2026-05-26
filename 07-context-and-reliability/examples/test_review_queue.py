"""Tests for example 04 — stratified review queue."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("04_review_queue")


def _doc(doc_id: str, stratum, fields: list[tuple[str, str]]) -> "ex.Document":
    return ex.Document(
        doc_id=doc_id,
        stratum=stratum,
        fields=[ex.ExtractedField(name=n, value="v", confidence=c) for n, c in fields],
    )


# --- Field selection ------------------------------------------------------- #


def test_low_confidence_field_always_selected() -> None:
    d = _doc("d1", "routine", [("line_item_3", "low")])
    assert [f.name for f in ex.fields_to_review(d)] == ["line_item_3"]


def test_medium_high_stakes_selected_but_medium_low_stakes_not() -> None:
    d = _doc(
        "d2",
        "routine",
        [("tax", "medium"), ("line_item_5", "medium")],
    )
    assert [f.name for f in ex.fields_to_review(d)] == ["tax"]


def test_high_confidence_only_selected_for_regulatory() -> None:
    routine = _doc("d3", "routine", [("vendor", "high")])
    regulatory = _doc("d4", "regulatory", [("vendor", "high")])
    assert ex.fields_to_review(routine) == []
    assert [f.name for f in ex.fields_to_review(regulatory)] == ["vendor"]


# --- Queue building -------------------------------------------------------- #


def test_queue_respects_budget() -> None:
    docs = [
        _doc(f"d{i}", "low_confidence", [("x", "low")])
        for i in range(100)
    ]
    queue = ex.build_review_queue(docs, qa_capacity_minutes=10.0)
    stats = ex.summarize_queue(queue)
    # Total minutes used cannot exceed budget (small floating-point slack).
    assert stats.minutes_used <= 10.0 + 1e-9


def test_higher_priority_stratum_packed_first() -> None:
    docs = [
        _doc("reg1", "regulatory", [("tax", "low")]),
        _doc("nov1", "novel_vendor", [("tax", "low")]),
        _doc("rout1", "routine", [("tax", "low")]),
    ]
    # Budget = 0.5 min ⇒ only ~1 field fits.
    queue = ex.build_review_queue(docs, qa_capacity_minutes=0.5, control_fraction=0.0)
    assert len(queue) == 1
    assert queue[0].stratum == "regulatory"


def test_routine_high_conf_field_not_in_main_queue_unless_control() -> None:
    docs = [
        _doc("r1", "routine", [("vendor", "high"), ("line_item_2", "low")])
    ]
    queue = ex.build_review_queue(docs, qa_capacity_minutes=100.0, control_fraction=0.0)
    # Without control sampling: only the low-conf field is in the queue.
    fields = {q.field_name for q in queue}
    assert fields == {"line_item_2"}


def test_control_fraction_samples_routine_high_conf_fields() -> None:
    docs = [
        _doc(f"r{i:02d}", "routine", [("vendor", "high")])
        for i in range(50)
    ]
    # Big budget + 10% control → some routine/high should appear.
    queue = ex.build_review_queue(docs, qa_capacity_minutes=10.0, control_fraction=0.5)
    fields = [q for q in queue if q.confidence == "high" and q.stratum == "routine"]
    assert len(fields) > 0


def test_summarize_counts() -> None:
    docs = [
        _doc("a", "novel_vendor", [("tax", "low"), ("vendor", "low")]),
        _doc("b", "routine", [("x", "low")]),
    ]
    queue = ex.build_review_queue(docs, qa_capacity_minutes=100.0, control_fraction=0.0)
    stats = ex.summarize_queue(queue)
    assert stats.items == 3
    assert stats.items_by_stratum["novel_vendor"] == 2
    assert stats.items_by_stratum["routine"] == 1
    assert stats.items_by_confidence["low"] == 3
    assert stats.minutes_used == pytest.approx(3 * ex.MINUTES_PER_FIELD)


def test_high_stakes_field_boosts_priority() -> None:
    """Vendor (high-stakes) at the same confidence should outrank
    line_item_99 (not high-stakes) in the same stratum."""
    docs = [
        _doc("d", "low_confidence", [("vendor", "low"), ("line_item_99", "low")]),
    ]
    queue = ex.build_review_queue(docs, qa_capacity_minutes=0.31, control_fraction=0.0)
    # Only one field fits; it must be vendor.
    assert len(queue) == 1
    assert queue[0].field_name == "vendor"
