"""Tests for the batch driver and cost ledger."""

from __future__ import annotations

import pytest

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock

from batch import BatchDriver, BatchReport, CostLedger
from extractor import Extractor
from schema import TOOL_NAME


GOOD = {
    "vendor": "Acme", "invoice_number": "INV-001",
    "invoice_date": "2026-01-10", "due_date": "2026-02-09",
    "currency": "USD",
    "line_items": [
        {"description": "W", "quantity": 1, "unit_price": 10.0, "amount": 10.0},
    ],
    "subtotal": 10.0, "tax": 1.0, "total": 11.0,
}


def _tool(payload, use_id="tu"):
    return ScriptedResponse(content=[ToolUseBlock(id=use_id, name=TOOL_NAME, input=dict(payload))])


def test_batch_runs_all_items_and_aggregates_cost() -> None:
    client = FakeClaudeClient(script=[
        _tool(GOOD, "1"), _tool(GOOD, "2"), _tool(GOOD, "3"),
    ])
    drv = BatchDriver(extractor=Extractor(client=client))
    report = drv.run([
        ("a", "raw a"), ("b", "raw b"), ("c", "raw c"),
    ])
    assert report.success_count == 3
    assert report.failure_count == 0
    assert report.success_rate == 1.0
    assert report.ledger.extractions == 3
    assert report.ledger.total_cost_usd > 0


def test_batch_continues_after_individual_failures() -> None:
    bad = dict(GOOD); bad["currency"] = "ZZZ"
    # 3 attempts for bad doc, 1 for good
    client = FakeClaudeClient(script=[
        _tool(bad, "b1"), _tool(bad, "b2"), _tool(bad, "b3"),
        _tool(GOOD, "g1"),
    ])
    drv = BatchDriver(extractor=Extractor(client=client, max_attempts=3))
    report = drv.run([("bad", "x"), ("good", "y")])
    assert report.success_count == 1
    assert report.failure_count == 1
    assert report.items[0].ok is False
    assert report.items[0].error
    assert report.items[1].ok is True
    # Ledger should still include cost from the failed attempts.
    assert report.ledger.total_cost_usd > 0
    assert report.ledger.failures == 1


def test_batch_stops_at_cost_cap() -> None:
    client = FakeClaudeClient(script=[_tool(GOOD, "1"), _tool(GOOD, "2")])
    drv = BatchDriver(
        extractor=Extractor(client=client, model="claude-opus-4"),
        per_batch_cost_cap_usd=0.0001,   # one item costs more than this; trips after item 1
    )
    report = drv.run([("a", "x"), ("b", "x"), ("c", "x")])
    # First item processed; later items short-circuited.
    assert report.items[0].ok is True
    assert all(not it.ok for it in report.items[1:])
    assert all("cost cap" in (it.error or "") for it in report.items[1:])


def test_cost_ledger_directly() -> None:
    ledger = CostLedger()
    assert ledger.total_cost_usd == 0.0
    ledger.add(None)
    assert ledger.failures == 1


# --------------------------------------------------------------------------- #
# Per-document-type stratified accuracy                                        #
# --------------------------------------------------------------------------- #


def _typed(payload: dict, doc_type: str, *, detail: str | None = None, use_id: str = "tu") -> ScriptedResponse:
    p = dict(payload)
    p["document_type"] = doc_type
    if detail is not None:
        p["document_type_detail"] = detail
    return _tool(p, use_id)


def test_accuracy_by_type_buckets_successes_correctly() -> None:
    # Three invoices, one receipt, one purchase_order — all succeed.
    client = FakeClaudeClient(script=[
        _typed(GOOD, "invoice", use_id="1"),
        _typed(GOOD, "invoice", use_id="2"),
        _typed(GOOD, "invoice", use_id="3"),
        _typed(GOOD, "receipt", use_id="4"),
        _typed(GOOD, "purchase_order", use_id="5"),
    ])
    drv = BatchDriver(extractor=Extractor(client=client))
    report = drv.run([
        ("a", "x"), ("b", "x"), ("c", "x"), ("d", "x"), ("e", "x"),
    ])
    by_type = report.accuracy_by_type
    assert set(by_type.keys()) == {"invoice", "receipt", "purchase_order"}
    assert by_type["invoice"] == {"attempts": 3, "successes": 3, "accuracy": 1.0}
    assert by_type["receipt"] == {"attempts": 1, "successes": 1, "accuracy": 1.0}
    assert by_type["purchase_order"] == {
        "attempts": 1, "successes": 1, "accuracy": 1.0,
    }


def test_accuracy_by_type_reports_partial_accuracy_with_typed_failures() -> None:
    # Mix: 2 invoices succeed, 1 receipt fails (3 retry attempts on bad
    # currency), 1 receipt succeeds. Failure is bucketed via the hint.
    bad = dict(GOOD); bad["currency"] = "ZZZ"
    client = FakeClaudeClient(script=[
        _typed(GOOD, "invoice", use_id="i1"),
        _typed(GOOD, "invoice", use_id="i2"),
        _typed(bad, "receipt", use_id="r_bad_1"),
        _typed(bad, "receipt", use_id="r_bad_2"),
        _typed(bad, "receipt", use_id="r_bad_3"),
        _typed(GOOD, "receipt", use_id="r_ok"),
    ])
    drv = BatchDriver(extractor=Extractor(client=client, max_attempts=3))
    report = drv.run([
        ("i1", "x", "invoice"),
        ("i2", "x", "invoice"),
        ("r_bad", "x", "receipt"),   # hint preserves bucket on failure
        ("r_ok", "x", "receipt"),
    ])
    by_type = report.accuracy_by_type
    assert by_type["invoice"]["attempts"] == 2
    assert by_type["invoice"]["successes"] == 2
    assert by_type["invoice"]["accuracy"] == 1.0
    assert by_type["receipt"]["attempts"] == 2
    assert by_type["receipt"]["successes"] == 1
    assert by_type["receipt"]["accuracy"] == pytest.approx(0.5)
    # Overall success_rate stays sensible too.
    assert report.success_rate == pytest.approx(3 / 4)


def test_accuracy_by_type_uses_unknown_when_no_hint_on_failure() -> None:
    bad = dict(GOOD); bad["currency"] = "ZZZ"
    client = FakeClaudeClient(script=[
        _tool(bad, "b1"), _tool(bad, "b2"), _tool(bad, "b3"),
    ])
    drv = BatchDriver(extractor=Extractor(client=client, max_attempts=3))
    report = drv.run([("doc", "x")])   # 2-tuple, no hint
    by_type = report.accuracy_by_type
    assert by_type == {
        "unknown": {"attempts": 1, "successes": 0, "accuracy": 0.0}
    }


def test_accuracy_by_type_empty_batch_is_empty_dict() -> None:
    drv = BatchDriver(extractor=Extractor(client=FakeClaudeClient(script=[])))
    report = drv.run([])
    assert report.accuracy_by_type == {}
