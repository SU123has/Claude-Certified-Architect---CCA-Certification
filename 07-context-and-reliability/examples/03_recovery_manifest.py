"""Example 03 — Recovery manifest (Lesson 6.3).

A write-ahead-log style manifest for long-running agent workflows.
Each step is recorded with:

- An atomic, append-then-rename write to disk.
- A content hash of its output for idempotent skip-on-resume.
- A `started`/`completed` timestamp.
- Optional `checkpoint` (free-text) for mid-step pause.

The pattern enforces that **each step is either idempotent or
compensable**. Resuming a workflow walks the manifest and skips
already-`completed` steps; for `in_progress` steps it consults the
checkpoint.

This is the LLM-workflow application of write-ahead logging
(CS12.2).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal


StepStatus = Literal["pending", "in_progress", "completed", "failed"]


@dataclass
class Step:
    id: int
    name: str
    status: StepStatus = "pending"
    started: float | None = None
    completed: float | None = None
    output_hash: str | None = None
    artifacts: list[str] = field(default_factory=list)
    checkpoint: str | None = None
    error: str | None = None


@dataclass
class Manifest:
    session_id: str
    goal: str
    created: float
    steps: list[Step] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "goal": self.goal,
            "created": self.created,
            "steps": [asdict(s) for s in self.steps],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Manifest":
        return cls(
            session_id=d["session_id"],
            goal=d["goal"],
            created=d["created"],
            steps=[Step(**s) for s in d["steps"]],
        )


class ManifestCorrupt(RuntimeError):
    pass


class ManifestStore:
    """Persists a Manifest to a single JSON file with atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    # --- IO --- #

    def save(self, manifest: Manifest) -> None:
        """Atomic write: write to tmp, fsync, rename. Crash-safe."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        data = json.dumps(manifest.to_dict(), indent=2, sort_keys=True)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass  # best-effort on platforms without fsync semantics
        os.replace(tmp, self.path)

    def load(self) -> Manifest:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError as e:
            raise ManifestCorrupt(f"no manifest at {self.path}") from e
        except json.JSONDecodeError as e:
            raise ManifestCorrupt(f"manifest is not valid JSON: {e}") from e
        try:
            return Manifest.from_dict(data)
        except (KeyError, TypeError) as e:
            raise ManifestCorrupt(f"manifest schema mismatch: {e}") from e


# --------------------------------------------------------------------------- #
# Runner                                                                       #
# --------------------------------------------------------------------------- #


@dataclass
class StepResult:
    output: Any
    artifacts: list[str] = field(default_factory=list)


# Type alias for a step function.
StepFn = Callable[[Manifest, Step], StepResult]


class RunnerError(RuntimeError):
    pass


def _hash_output(output: Any) -> str:
    text = json.dumps(output, sort_keys=True, default=str)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def init_manifest(
    *,
    store: ManifestStore,
    goal: str,
    step_names: list[str],
    session_id: str | None = None,
    now: Callable[[], float] = time.time,
) -> Manifest:
    m = Manifest(
        session_id=session_id or uuid.uuid4().hex[:8],
        goal=goal,
        created=now(),
        steps=[Step(id=i + 1, name=n) for i, n in enumerate(step_names)],
    )
    store.save(m)
    return m


def run_workflow(
    *,
    store: ManifestStore,
    steps: dict[str, StepFn],
    now: Callable[[], float] = time.time,
    stop_on_failure: bool = True,
) -> Manifest:
    """Walk the manifest, executing pending/in_progress steps.

    Already-`completed` steps are SKIPPED (idempotency). After each
    step, the manifest is re-saved atomically.
    """
    manifest = store.load()
    for step in manifest.steps:
        if step.status == "completed":
            continue
        if step.name not in steps:
            raise RunnerError(f"no step function registered for {step.name!r}")
        step.status = "in_progress"
        step.started = now()
        store.save(manifest)
        try:
            result = steps[step.name](manifest, step)
        except Exception as e:
            step.status = "failed"
            step.error = f"{type(e).__name__}: {e}"
            store.save(manifest)
            if stop_on_failure:
                return manifest
            continue
        step.completed = now()
        step.output_hash = _hash_output(result.output)
        step.artifacts = list(result.artifacts)
        step.status = "completed"
        step.error = None
        store.save(manifest)
    return manifest


# --------------------------------------------------------------------------- #
# Resume contract                                                              #
# --------------------------------------------------------------------------- #


def next_step(manifest: Manifest) -> Step | None:
    """Return the first non-completed step (the resume target)."""
    for s in manifest.steps:
        if s.status != "completed":
            return s
    return None


def resume_workflow(
    *,
    store: ManifestStore,
    steps: dict[str, StepFn],
    now: Callable[[], float] = time.time,
) -> Manifest:
    """Resume: reset any `in_progress` step back to `pending` (so it
    re-runs from the checkpoint) and continue."""
    manifest = store.load()
    for s in manifest.steps:
        if s.status == "in_progress":
            s.status = "pending"
            s.started = None
    store.save(manifest)
    return run_workflow(store=store, steps=steps, now=now)
