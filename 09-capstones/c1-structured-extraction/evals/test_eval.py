"""Eval gate: run the extractor against the golden set.

This test is shipped with CI. A regression breaks the build.

Because we have no real Anthropic API, we simulate "the model"
with `FakeClaudeClient` that, for each golden invoice, emits the
expected tool payload. Realistically, this test asserts that the
**plumbing** (forced tool_use, validation, post-processing,
audit) lets a correct model output through cleanly.

When pointed at a real Anthropic key, the same harness measures
the model's accuracy on the golden set.
"""

from __future__ import annotations

import pytest

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock

from batch import BatchDriver
from evals.golden import GOLDEN, golden_payload
from extractor import Extractor
from schema import TOOL_NAME


def _scripted_for_golden() -> FakeClaudeClient:
    """Build a fake client that emits the right payload for each golden item."""
    script = [
        ScriptedResponse(content=[
            ToolUseBlock(id=f"tu_{g.id}", name=TOOL_NAME, input=golden_payload(g)),
        ])
        for g in GOLDEN
    ]
    return FakeClaudeClient(script=script)


def test_eval_gate_full_golden_set_passes() -> None:
    client = _scripted_for_golden()
    extractor = Extractor(client=client)

    results: dict[str, bool] = {}
    audits = []
    for g in GOLDEN:
        rec, audit = extractor.extract(g.raw_text, doc_id=g.id)
        # Compare each scalar field; tolerate floating-point dust.
        ok = (
            rec.vendor == g.expected["vendor"]
            and rec.invoice_number == g.expected["invoice_number"]
            and rec.invoice_date == g.expected["invoice_date"]
            and rec.due_date == g.expected["due_date"]
            and rec.currency == g.expected["currency"]
            and abs(rec.subtotal - g.expected["subtotal"]) < 0.01
            and abs(rec.tax - g.expected["tax"]) < 0.01
            and abs(rec.total - g.expected["total"]) < 0.01
            and len(rec.line_items) == len(g.expected["line_items"])
        )
        results[g.id] = ok
        audits.append(audit)

    # Strict pass-rate gate: 100% on the (small) golden set.
    failed = [k for k, v in results.items() if not v]
    assert not failed, f"golden regressions: {failed}"
    # Cost sanity: every extraction succeeded in one attempt.
    assert all(len(a.attempts) == 1 for a in audits)


def test_eval_per_slice_breakdown_is_complete() -> None:
    """Sanity: each slice should be represented (so the team can
    catch slice-shaped regressions early)."""
    slices = {g.slice for g in GOLDEN}
    assert "canonical" in slices
    assert "discount" in slices
    assert "foreign-currency" in slices


def test_eval_per_document_type_accuracy_via_batch_report() -> None:
    """Run the golden set through the batch driver and assert on the
    stratified ``accuracy_by_type`` report. Golden payloads omit
    ``document_type``, so each record back-fills to ``"invoice"`` —
    yielding one bucket with full accuracy. This guards the
    per-type plumbing the same way the slice presence check guards
    coverage shape: a regression that silently drops a type out of
    the report (or miscomputes its accuracy) will trip here."""
    client = _scripted_for_golden()
    driver = BatchDriver(extractor=Extractor(client=client))
    report = driver.run([(g.id, g.raw_text) for g in GOLDEN])

    by_type = report.accuracy_by_type
    # Every golden item lacks an explicit document_type, so they all
    # land in the "invoice" bucket.
    assert set(by_type.keys()) == {"invoice"}
    bucket = by_type["invoice"]
    assert bucket["attempts"] == len(GOLDEN)
    assert bucket["successes"] == len(GOLDEN)
    assert bucket["accuracy"] == 1.0
