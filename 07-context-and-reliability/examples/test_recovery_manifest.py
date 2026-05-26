"""Tests for example 03 — recovery manifest."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("03_recovery_manifest")


@pytest.fixture
def store(tmp_path: Path) -> "ex.ManifestStore":
    return ex.ManifestStore(tmp_path / "manifest.json")


def _basic_steps_init(store):
    return ex.init_manifest(
        store=store,
        goal="refactor",
        step_names=["analyze", "rewrite", "verify"],
    )


def test_init_creates_manifest_with_pending_steps(store) -> None:
    m = _basic_steps_init(store)
    assert m.goal == "refactor"
    assert [s.status for s in m.steps] == ["pending", "pending", "pending"]
    reloaded = store.load()
    assert [s.name for s in reloaded.steps] == ["analyze", "rewrite", "verify"]


def test_run_executes_all_pending_steps(store) -> None:
    _basic_steps_init(store)
    calls = []

    def fn(name):
        def inner(_m, _s):
            calls.append(name)
            return ex.StepResult(output={"ran": name})
        return inner

    final = ex.run_workflow(
        store=store,
        steps={"analyze": fn("analyze"), "rewrite": fn("rewrite"), "verify": fn("verify")},
    )
    assert calls == ["analyze", "rewrite", "verify"]
    assert [s.status for s in final.steps] == ["completed"] * 3
    assert all(s.output_hash and s.output_hash.startswith("sha256:") for s in final.steps)


def test_completed_steps_are_skipped_on_rerun(store) -> None:
    """The hallmark of idempotency: re-running never repeats work."""
    _basic_steps_init(store)
    calls: list[str] = []

    def fn(name):
        def inner(_m, _s):
            calls.append(name)
            return ex.StepResult(output={"ran": name})
        return inner

    ex.run_workflow(store=store, steps={n: fn(n) for n in ["analyze", "rewrite", "verify"]})
    # Re-run: nothing should execute.
    ex.run_workflow(store=store, steps={n: fn(n) for n in ["analyze", "rewrite", "verify"]})
    assert calls == ["analyze", "rewrite", "verify"]


def test_failure_halts_and_marks_failed_step(store) -> None:
    _basic_steps_init(store)
    calls: list[str] = []

    def good(_m, _s):
        calls.append("ok")
        return ex.StepResult(output={"ok": True})

    def bad(_m, _s):
        calls.append("bad")
        raise RuntimeError("kaboom")

    ex.run_workflow(
        store=store,
        steps={"analyze": good, "rewrite": bad, "verify": good},
    )
    m = store.load()
    assert [s.status for s in m.steps] == ["completed", "failed", "pending"]
    assert calls == ["ok", "bad"]   # verify did not run
    assert "kaboom" in (m.steps[1].error or "")


def test_resume_reruns_failed_step_and_continues(store) -> None:
    _basic_steps_init(store)
    attempts: list[str] = []

    def good(_m, _s):
        attempts.append("good")
        return ex.StepResult(output={"v": 1})

    flaky_counter = {"n": 0}

    def flaky(_m, _s):
        attempts.append(f"flaky-{flaky_counter['n']}")
        flaky_counter["n"] += 1
        if flaky_counter["n"] == 1:
            raise RuntimeError("first attempt fails")
        return ex.StepResult(output={"v": 2})

    ex.run_workflow(store=store, steps={"analyze": good, "rewrite": flaky, "verify": good})
    m1 = store.load()
    assert m1.steps[1].status == "failed"

    # Resume: failed step is still "failed" not "in_progress". Reset & rerun.
    m1.steps[1].status = "pending"
    store.save(m1)
    ex.run_workflow(store=store, steps={"analyze": good, "rewrite": flaky, "verify": good})
    m2 = store.load()
    assert [s.status for s in m2.steps] == ["completed", "completed", "completed"]
    # 'good' ran once (analyze) + once (verify); flaky ran twice.
    assert attempts == ["good", "flaky-0", "flaky-1", "good"]


def test_resume_workflow_resets_in_progress(store) -> None:
    """Simulate a crash mid-step: a step marked in_progress should be
    re-run by resume_workflow."""
    _basic_steps_init(store)
    m = store.load()
    m.steps[0].status = "in_progress"
    m.steps[0].started = 1234.0
    store.save(m)

    calls: list[str] = []

    def make_fn(name):
        def fn(_m, _s):
            calls.append(name)
            return ex.StepResult(output={"ran": name})
        return fn

    ex.resume_workflow(
        store=store,
        steps={n: make_fn(n) for n in ("analyze", "rewrite", "verify")},
    )
    m2 = store.load()
    assert calls == ["analyze", "rewrite", "verify"]
    assert all(s.status == "completed" for s in m2.steps)


def test_load_raises_on_corrupt_manifest(store, tmp_path) -> None:
    (tmp_path / "manifest.json").write_text("{not json")
    with pytest.raises(ex.ManifestCorrupt):
        store.load()


def test_load_raises_on_missing_manifest(tmp_path) -> None:
    bad = ex.ManifestStore(tmp_path / "nope.json")
    with pytest.raises(ex.ManifestCorrupt):
        bad.load()


def test_atomic_write_no_partial_file(store, tmp_path, monkeypatch) -> None:
    """If the write is interrupted, the original file is intact."""
    _basic_steps_init(store)
    original = store.path.read_text(encoding="utf-8")

    # Make os.replace blow up to simulate crash between fsync and rename.
    import os as real_os

    def boom(*a, **kw):
        raise OSError("simulated crash")

    monkeypatch.setattr(real_os, "replace", boom)
    m = store.load()
    m.steps[0].status = "completed"
    with pytest.raises(OSError):
        store.save(m)
    # Original file still readable and intact.
    assert store.path.read_text(encoding="utf-8") == original


def test_next_step_returns_first_non_completed(store) -> None:
    m = _basic_steps_init(store)
    m.steps[0].status = "completed"
    assert ex.next_step(m).name == "rewrite"
    m.steps[1].status = "completed"
    m.steps[2].status = "completed"
    assert ex.next_step(m) is None
