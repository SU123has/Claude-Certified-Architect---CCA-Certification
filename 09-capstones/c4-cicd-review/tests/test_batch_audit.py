"""Tests for the nightly batch-audit batcher and the FakeBatchClient."""

from __future__ import annotations

import json

import pytest

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, TextBlock

from batch_audit import (
    BatchAuditReport,
    BatchPRItem,
    FakeBatchClient,
    NightlyAuditBatcher,
)
from pipeline import ReviewPipeline
from schemas import FileDiff, PullRequest


# --------------------------------------------------------------------------- #
# Helpers (mirror tests/test_pipeline.py style)                                #
# --------------------------------------------------------------------------- #


def _resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


def _approve_script_for(path: str) -> list[ScriptedResponse]:
    return [
        _resp({"path": path, "language": "python", "risk": "low", "reasons": []}),
        _resp({"findings": []}),
        _resp({"verdict": "approve", "rationale": "ok", "blockers": []}),
    ]


def _pr(pr_id: str, path: str = "src/x.py") -> PullRequest:
    return PullRequest(
        pr_id=pr_id,
        title=f"Title {pr_id}",
        files=(FileDiff(path=path, kind="added", content="x = 1\n"),),
    )


def _batcher_for(prs: list[PullRequest]) -> tuple[NightlyAuditBatcher, FakeBatchClient, FakeClaudeClient]:
    script: list[ScriptedResponse] = []
    for pr in prs:
        script.extend(_approve_script_for(pr.files[0].path))
    claude = FakeClaudeClient(script=script)
    batch = FakeBatchClient()
    batcher = NightlyAuditBatcher(
        pipeline=ReviewPipeline(client=claude),
        batch_client=batch,
    )
    return batcher, batch, claude


# --------------------------------------------------------------------------- #
# Tests                                                                        #
# --------------------------------------------------------------------------- #


def test_batcher_applies_50_percent_discount() -> None:
    prs = [_pr("PR-1"), _pr("PR-2", path="src/y.py")]
    batcher, _batch, _claude = _batcher_for(prs)

    report = batcher.audit(prs)

    assert isinstance(report, BatchAuditReport)
    assert report.mode == "batch"
    assert report.synchronous_cost_usd > 0.0
    # 50% discount exactly.
    assert report.total_cost_usd == pytest.approx(
        report.synchronous_cost_usd * NightlyAuditBatcher.BATCH_DISCOUNT
    )
    assert NightlyAuditBatcher.BATCH_DISCOUNT == 0.5


def test_batcher_savings_vs_sync_is_positive_and_correct() -> None:
    prs = [_pr("PR-1"), _pr("PR-2", path="src/y.py"), _pr("PR-3", path="src/z.py")]
    batcher, _batch, _claude = _batcher_for(prs)

    report = batcher.audit(prs)

    assert report.savings_vs_sync > 0.0
    assert report.savings_vs_sync == pytest.approx(
        report.synchronous_cost_usd - report.total_cost_usd
    )
    # With a 50% discount, savings equal the discounted cost.
    assert report.savings_vs_sync == pytest.approx(report.total_cost_usd)


def test_batcher_emits_per_pr_items_with_batch_mode() -> None:
    prs = [_pr("PR-1"), _pr("PR-2", path="src/y.py")]
    batcher, _batch, _claude = _batcher_for(prs)

    report = batcher.audit(prs)

    assert len(report.pr_items) == 2
    pr_ids = [item.report.pr_id for item in report.pr_items]
    assert pr_ids == ["PR-1", "PR-2"]
    for item in report.pr_items:
        assert isinstance(item, BatchPRItem)
        assert item.mode == "batch"
        assert item.report.outcome == "completed"
        assert item.report.gate is not None
        assert item.report.gate.verdict == "approve"

    # pr_reports convenience accessor returns plain PullRequestReports.
    assert all(r.pr_id for r in report.pr_reports)


def test_batcher_invokes_batch_client_exactly_once() -> None:
    prs = [_pr("PR-1"), _pr("PR-2", path="src/y.py")]
    batcher, batch, _claude = _batcher_for(prs)

    report = batcher.audit(prs)

    assert batch.create_calls == 1
    assert batch.retrieve_calls == 1
    assert report.batch_id in batch.batches
    # One entry per PR, custom_id wired through.
    assert [r["custom_id"] for r in batch.batches[report.batch_id]] == ["PR-1", "PR-2"]


def test_batcher_does_not_modify_synchronous_pipeline_behaviour() -> None:
    # The same pipeline run synchronously must still produce identical
    # reports (sanity: batch path COMPOSES, does not replace).
    prs = [_pr("PR-1")]
    sync_script: list[ScriptedResponse] = _approve_script_for("src/x.py")
    sync_client = FakeClaudeClient(script=sync_script)
    sync_pipeline = ReviewPipeline(client=sync_client)
    sync_report, sync_audit = sync_pipeline.run(prs[0])

    batcher, _batch, _claude = _batcher_for(prs)
    batch_report = batcher.audit(prs)

    item = batch_report.pr_items[0]
    assert item.report.outcome == sync_report.outcome
    assert item.report.gate.verdict == sync_report.gate.verdict
    # Synchronous cost recorded by the batcher should equal what the sync
    # pipeline charged for the identical work.
    assert batch_report.synchronous_cost_usd == pytest.approx(sync_audit.total_cost_usd)
