"""Tests for example 04 — batch pipeline."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("04_batch_pipeline")


def _items(n: int) -> list[dict]:
    return [{"custom_id": f"i-{k:03d}", "params": {"q": str(k)}} for k in range(n)]


# --- chunking -------------------------------------------------------------- #


def test_chunk_splits_correctly() -> None:
    items = _items(10)
    chunks = ex.chunk(items, 3)
    assert [len(c) for c in chunks] == [3, 3, 3, 1]


def test_chunk_zero_raises() -> None:
    with pytest.raises(ValueError):
        ex.chunk([], 0)


# --- end-to-end happy path ------------------------------------------------- #


def test_pipeline_all_succeed() -> None:
    client = ex.FakeBatchClient()
    items = _items(5)
    result = ex.run_pipeline(items, client=client, config=ex.PipelineConfig(batch_size=2))
    assert result.metrics.submitted == 5
    assert result.metrics.succeeded == 5
    assert result.metrics.failed_final == 0
    assert result.metrics.batches_created == 3   # ceil(5/2)
    assert result.metrics.batches_completed == 3
    assert set(result.succeeded.keys()) == {f"i-{k:03d}" for k in range(5)}


def test_pipeline_persists_submit_log() -> None:
    client = ex.FakeBatchClient()
    log = ex.PipelineLog()
    items = _items(4)
    ex.run_pipeline(items, client=client, config=ex.PipelineConfig(batch_size=2), log=log)
    submit_events = [e for e in log.entries if e["event"] == "submit"]
    complete_events = [e for e in log.entries if e["event"] == "complete"]
    assert len(submit_events) == 2
    assert len(complete_events) == 2
    assert sum(len(e["custom_ids"]) for e in submit_events) == 4


# --- polling --------------------------------------------------------------- #


def test_pipeline_polls_until_ended() -> None:
    client = ex.FakeBatchClient()
    client.default_timeline = ["in_progress", "in_progress", "in_progress", "ended"]
    sleeps: list[float] = []
    items = _items(2)
    result = ex.run_pipeline(
        items, client=client,
        config=ex.PipelineConfig(batch_size=2, poll_initial_seconds=1.0, poll_max_seconds=4.0),
        sleep=lambda s: sleeps.append(s),
    )
    assert result.metrics.succeeded == 2
    # Polled 3 times before ending → 3 sleeps.
    assert len(sleeps) == 3
    # Backoff doubles up to cap.
    assert sleeps == [1.0, 2.0, 4.0]


def test_pipeline_polling_timeout() -> None:
    client = ex.FakeBatchClient()
    client.default_timeline = ["in_progress"] * 100  # never ends
    with pytest.raises(TimeoutError):
        ex.run_pipeline(
            _items(1),
            client=client,
            config=ex.PipelineConfig(
                batch_size=1,
                poll_initial_seconds=1.0,
                poll_max_seconds=2.0,
                poll_total_timeout_seconds=5.0,
            ),
            sleep=lambda s: None,
        )


# --- per-item failures & retry --------------------------------------------- #


def test_retryable_item_is_retried_and_eventually_succeeds() -> None:
    client = ex.FakeBatchClient()
    # First time the item appears, it fails with a retryable error.
    client.default_item_overrides = {
        "i-001": ex.FakeBatchItemResult(
            custom_id="i-001",
            status="errored",
            error={"type": "rate_limit_error"},
        )
    }
    items = _items(3)

    # After the first round, clear the override so the retry succeeds.
    # We hook into the client by wrapping `create`.
    original_create = client.create
    call_count = {"n": 0}

    def patched_create(**kwargs):
        call_count["n"] += 1
        if call_count["n"] > 1:
            kwargs.setdefault("item_overrides", {})  # default: all succeed
        else:
            kwargs.setdefault("item_overrides", client.default_item_overrides)
        return original_create(**kwargs)

    client.create = patched_create  # type: ignore[method-assign]

    result = ex.run_pipeline(
        items, client=client,
        config=ex.PipelineConfig(batch_size=10, max_retry_rounds=2),
    )
    assert result.metrics.retried == 1
    assert result.metrics.succeeded == 3
    assert result.metrics.failed_final == 0


def test_non_retryable_item_fails_permanently() -> None:
    client = ex.FakeBatchClient()
    client.default_item_overrides = {
        "i-002": ex.FakeBatchItemResult(
            custom_id="i-002",
            status="errored",
            error={"type": "invalid_request_error"},
        )
    }
    items = _items(3)
    result = ex.run_pipeline(items, client=client,
                             config=ex.PipelineConfig(batch_size=3, max_retry_rounds=3))
    assert result.metrics.succeeded == 2
    assert result.metrics.failed_final == 1
    assert "i-002" in result.failed
    assert result.failed["i-002"]["error"]["type"] == "invalid_request_error"


def test_retry_rounds_capped() -> None:
    # Permanently-flaky item: always returns rate_limit. Should be retried
    # `max_retry_rounds` times then permanently fail.
    client = ex.FakeBatchClient()
    client.default_item_overrides = {
        "i-000": ex.FakeBatchItemResult(
            custom_id="i-000", status="errored", error={"type": "rate_limit_error"},
        )
    }
    items = _items(1)
    result = ex.run_pipeline(
        items, client=client,
        config=ex.PipelineConfig(batch_size=1, max_retry_rounds=2),
    )
    assert result.metrics.succeeded == 0
    assert result.metrics.failed_final == 1
    # `retried` counts items that entered a retry round; with max_retry_rounds=2
    # the item is retried twice.
    assert result.metrics.retried == 2


def test_is_retryable_classifier() -> None:
    assert ex.is_retryable_item(
        ex.FakeBatchItemResult("x", "errored", error={"type": "rate_limit_error"})
    )
    assert ex.is_retryable_item(
        ex.FakeBatchItemResult("x", "errored", error={"type": "overloaded_error"})
    )
    assert not ex.is_retryable_item(
        ex.FakeBatchItemResult("x", "errored", error={"type": "invalid_request_error"})
    )
    assert not ex.is_retryable_item(
        ex.FakeBatchItemResult("x", "succeeded", result={"ok": True})
    )
