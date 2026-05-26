"""Nightly batch-audit pipeline using the Message Batches API contract.

WHY THIS EXISTS
---------------
Exam scenario 5 distinguishes:

    correct      : Message Batches API for non-urgent tasks
                   (50% cost savings, processes within 24h).
    anti-pattern : synchronous requests for non-urgent tasks
                   (same latency budget, ~2x the cost, no benefit).

``ReviewPipeline`` (in ``pipeline.py``) is the **synchronous** path —
correct for PR-time review where a human is waiting. This module
provides the **batched** path for nightly audits over a backlog of
PRs, where 24h latency is acceptable.

DESIGN
------
* ``BatchClient`` is the port; ``FakeBatchClient`` is the hermetic adapter.
* ``NightlyAuditBatcher`` *composes* ``ReviewPipeline`` — it does not
  replace it. Each PR is reviewed via the existing pipeline so the
  scatter-gather logic, validation, and audit trail stay identical.
* The batcher applies ``BATCH_DISCOUNT = 0.5`` to the summed cost
  to mirror Anthropic's real Batches API pricing.
* The output ``BatchAuditReport`` is tagged ``mode="batch"`` so
  telemetry dashboards can tell sync and batch traffic apart.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Iterable, Protocol

from pipeline import ReviewPipeline
from schemas import PullRequest, PullRequestReport
from telemetry import PipelineAudit


# --------------------------------------------------------------------------- #
# Batch-client port + fake adapter                                             #
# --------------------------------------------------------------------------- #


class BatchClient(Protocol):
    """Minimal port mirroring Anthropic's Message Batches API."""

    def create_batch(self, requests: list[dict[str, Any]]) -> str: ...
    def retrieve(self, batch_id: str) -> list[dict[str, Any]]: ...


@dataclass
class FakeBatchClient:
    """Hermetic stand-in for the Batches API.

    Records submitted requests and returns a synthetic ``completed``
    status per item on ``retrieve``. The actual model work is done by
    the embedded ``ReviewPipeline`` inside ``NightlyAuditBatcher``;
    this client exists so production code can later swap in a real
    Batches adapter without touching the batcher.
    """

    batches: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    create_calls: int = 0
    retrieve_calls: int = 0

    def create_batch(self, requests: list[dict[str, Any]]) -> str:
        batch_id = f"batch_{uuid.uuid4().hex[:12]}"
        self.batches[batch_id] = list(requests)
        self.create_calls += 1
        return batch_id

    def retrieve(self, batch_id: str) -> list[dict[str, Any]]:
        self.retrieve_calls += 1
        return [
            {"custom_id": req.get("custom_id", ""), "status": "completed"}
            for req in self.batches.get(batch_id, [])
        ]


# --------------------------------------------------------------------------- #
# Reports                                                                      #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BatchPRItem:
    """A per-PR review wrapped with the batch-mode marker."""

    report: PullRequestReport
    audit: PipelineAudit
    mode: str = "batch"


@dataclass(frozen=True)
class BatchAuditReport:
    batch_id: str
    pr_items: tuple[BatchPRItem, ...]
    total_cost_usd: float          # cost AFTER batch discount
    synchronous_cost_usd: float    # cost the same work would have been synchronously
    savings_vs_sync: float         # synchronous_cost_usd - total_cost_usd
    mode: str = "batch"

    @property
    def pr_reports(self) -> tuple[PullRequestReport, ...]:
        return tuple(item.report for item in self.pr_items)


# --------------------------------------------------------------------------- #
# Batcher                                                                      #
# --------------------------------------------------------------------------- #


@dataclass
class NightlyAuditBatcher:
    """Composes ``ReviewPipeline`` and a ``BatchClient`` for nightly runs."""

    pipeline: ReviewPipeline
    batch_client: BatchClient

    #: Real Anthropic Batches API gives 50% off all charged tokens. Mirror
    #: that here so cost reports under batch mode match reality.
    BATCH_DISCOUNT: float = 0.5

    def audit(self, prs: Iterable[PullRequest]) -> BatchAuditReport:
        pr_list = list(prs)

        # 1. Submit a single batch to the (fake or real) Batches API. The
        #    return values aren't used to drive the pipeline in this
        #    hermetic setup — they exist so the port's contract is exercised
        #    and so swapping in a real adapter later is a one-line change.
        requests = [{"custom_id": pr.pr_id} for pr in pr_list]
        batch_id = self.batch_client.create_batch(requests)
        self.batch_client.retrieve(batch_id)

        # 2. Run each PR through the existing synchronous pipeline.
        items: list[BatchPRItem] = []
        sync_cost = 0.0
        for pr in pr_list:
            report, audit = self.pipeline.run(pr)
            sync_cost += audit.total_cost_usd
            items.append(BatchPRItem(report=report, audit=audit))

        # 3. Apply the batch discount. Real Anthropic Batches API charges
        #    50% of the synchronous price for the same token volume.
        batch_cost = sync_cost * self.BATCH_DISCOUNT
        savings = sync_cost - batch_cost

        return BatchAuditReport(
            batch_id=batch_id,
            pr_items=tuple(items),
            total_cost_usd=batch_cost,
            synchronous_cost_usd=sync_cost,
            savings_vs_sync=savings,
        )
