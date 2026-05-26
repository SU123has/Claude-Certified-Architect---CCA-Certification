"""Example 04 — Message Batches pipeline (Lesson 5.5).

Simulates the 6-stage batch pipeline:

    plan → submit → poll → reconcile → retry → sink

Against a `FakeBatchClient` that mimics the shape of the real
Anthropic Batches API: each batch progresses through statuses
according to a scriptable timeline, and individual items can be
configured to fail.

The pipeline is the focus; the fake just provides controllable
behavior for tests.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Literal


BatchStatus = Literal["in_progress", "canceling", "ended", "failed"]
ItemStatus = Literal["succeeded", "errored", "expired"]


# --------------------------------------------------------------------------- #
# Fake batch client                                                            #
# --------------------------------------------------------------------------- #


@dataclass
class FakeBatchItemResult:
    custom_id: str
    status: ItemStatus
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


@dataclass
class FakeBatch:
    id: str
    requests: list[dict[str, Any]]
    status_timeline: list[BatchStatus]  # popped on each retrieve
    item_overrides: dict[str, FakeBatchItemResult]  # custom_id -> override
    cursor: int = 0


class FakeBatchClient:
    """Minimal in-memory analogue of `client.messages.batches`."""

    def __init__(self) -> None:
        self._batches: dict[str, FakeBatch] = {}
        self.default_timeline: list[BatchStatus] = ["in_progress", "in_progress", "ended"]
        self.default_item_overrides: dict[str, FakeBatchItemResult] = {}

    # The real API is namespaced. Mimic the attribute access shape lightly.
    @property
    def batches(self):
        return self

    def create(self, *, requests: list[dict[str, Any]],
               timeline: list[BatchStatus] | None = None,
               item_overrides: dict[str, FakeBatchItemResult] | None = None) -> FakeBatch:
        bid = f"batch_{uuid.uuid4().hex[:8]}"
        # Use `is None` (not `or`) so an explicitly-empty override clears the
        # default — important for tests that simulate "first call fails, retry
        # succeeds."
        effective_timeline = timeline if timeline is not None else self.default_timeline
        effective_overrides = (
            item_overrides if item_overrides is not None else self.default_item_overrides
        )
        b = FakeBatch(
            id=bid,
            requests=list(requests),
            status_timeline=list(effective_timeline),
            item_overrides=dict(effective_overrides),
        )
        self._batches[bid] = b
        return b

    def retrieve(self, batch_id: str) -> "FakeBatchSnapshot":
        b = self._batches[batch_id]
        if b.cursor < len(b.status_timeline):
            status = b.status_timeline[b.cursor]
            b.cursor += 1
        else:
            status = b.status_timeline[-1]
        return FakeBatchSnapshot(id=batch_id, processing_status=status)

    def results(self, batch_id: str) -> Iterable[FakeBatchItemResult]:
        b = self._batches[batch_id]
        for req in b.requests:
            cid = req["custom_id"]
            if cid in b.item_overrides:
                yield b.item_overrides[cid]
            else:
                yield FakeBatchItemResult(
                    custom_id=cid,
                    status="succeeded",
                    result={"echoed": req["params"]},
                )


@dataclass
class FakeBatchSnapshot:
    id: str
    processing_status: BatchStatus


# --------------------------------------------------------------------------- #
# Pipeline                                                                     #
# --------------------------------------------------------------------------- #


@dataclass
class PipelineConfig:
    batch_size: int = 1000
    poll_initial_seconds: float = 30.0
    poll_max_seconds: float = 300.0
    poll_total_timeout_seconds: float = 26 * 3600.0  # 26h budget vs 24h SLA
    max_retry_rounds: int = 3


@dataclass
class PipelineMetrics:
    submitted: int = 0
    succeeded: int = 0
    failed_final: int = 0
    retried: int = 0
    batches_created: int = 0
    batches_completed: int = 0


@dataclass
class PipelineLog:
    """Persistent record of submitted batches, for crash recovery."""
    entries: list[dict[str, Any]] = field(default_factory=list)

    def record_submit(self, *, batch_id: str, custom_ids: list[str]) -> None:
        self.entries.append({"event": "submit", "batch_id": batch_id,
                             "custom_ids": list(custom_ids), "ts": time.time()})

    def record_completion(self, *, batch_id: str) -> None:
        self.entries.append({"event": "complete", "batch_id": batch_id, "ts": time.time()})


@dataclass
class PipelineResult:
    succeeded: dict[str, dict[str, Any]] = field(default_factory=dict)
    failed: dict[str, dict[str, Any]] = field(default_factory=dict)
    metrics: PipelineMetrics = field(default_factory=PipelineMetrics)


def chunk(items: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    if size <= 0:
        raise ValueError("batch_size must be > 0")
    return [items[i:i + size] for i in range(0, len(items), size)]


def is_retryable_item(item: FakeBatchItemResult) -> bool:
    if item.status == "succeeded":
        return False
    cat = (item.error or {}).get("type")
    # Mirror the M03 error taxonomy.
    return cat in {"rate_limit_error", "overloaded_error", "api_error", "timeout"}


def run_pipeline(
    items: list[dict[str, Any]],
    *,
    client: FakeBatchClient,
    config: PipelineConfig | None = None,
    sleep: Callable[[float], None] = lambda s: None,  # injectable for tests
    log: PipelineLog | None = None,
) -> PipelineResult:
    """Run the full batch pipeline end-to-end.

    Each `items[i]` must have `custom_id` and `params` keys.
    Rounds: round 0 is the initial submit; rounds 1..max_retry_rounds
    re-submit per-item retryable failures.
    """
    config = config or PipelineConfig()
    log = log or PipelineLog()
    result = PipelineResult()

    pending = list(items)
    for round_idx in range(config.max_retry_rounds + 1):
        if not pending:
            break
        if round_idx > 0:
            result.metrics.retried += len(pending)
        is_last_round = round_idx == config.max_retry_rounds
        next_pending: list[dict[str, Any]] = []

        for chunk_items in chunk(pending, config.batch_size):
            batch = client.batches.create(requests=chunk_items)
            log.record_submit(
                batch_id=batch.id,
                custom_ids=[c["custom_id"] for c in chunk_items],
            )
            result.metrics.submitted += len(chunk_items)
            result.metrics.batches_created += 1
            _poll_until_done(client, batch.id, config=config, sleep=sleep)
            log.record_completion(batch_id=batch.id)
            result.metrics.batches_completed += 1

            for item in client.batches.results(batch.id):
                if item.status == "succeeded":
                    result.succeeded[item.custom_id] = item.result or {}
                    result.metrics.succeeded += 1
                    continue
                if is_retryable_item(item) and not is_last_round:
                    req = next(
                        (c for c in chunk_items if c["custom_id"] == item.custom_id),
                        None,
                    )
                    if req is not None:
                        next_pending.append(req)
                        continue
                # Either non-retryable, or last round.
                result.failed[item.custom_id] = {
                    "status": item.status,
                    "error": item.error,
                }
                result.metrics.failed_final += 1

        pending = next_pending

    return result


def _poll_until_done(
    client: FakeBatchClient,
    batch_id: str,
    *,
    config: PipelineConfig,
    sleep: Callable[[float], None],
) -> None:
    elapsed = 0.0
    delay = config.poll_initial_seconds
    while True:
        snap = client.batches.retrieve(batch_id)
        if snap.processing_status in ("ended", "failed"):
            return
        if elapsed >= config.poll_total_timeout_seconds:
            raise TimeoutError(
                f"batch {batch_id} did not complete within "
                f"{config.poll_total_timeout_seconds}s"
            )
        sleep(delay)
        elapsed += delay
        delay = min(delay * 2.0, config.poll_max_seconds)


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    client = FakeBatchClient()
    items = [
        {"custom_id": f"ticket-{i:04d}", "params": {"prompt": f"tag ticket {i}"}}
        for i in range(5)
    ]
    result = run_pipeline(items, client=client, config=PipelineConfig(batch_size=2))
    print(f"submitted={result.metrics.submitted} "
          f"succeeded={result.metrics.succeeded} "
          f"failed={result.metrics.failed_final}")


if __name__ == "__main__":
    main()
