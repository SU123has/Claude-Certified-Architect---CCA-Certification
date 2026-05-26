# Project-level Claude config — C3 Codegen Workflow

This file is **project-level** (`./.claude/CLAUDE.md`). It is checked
into the repo and shared with the whole team. It is **not** the place
for personal preferences — those belong in `~/.claude/CLAUDE.md`.

## Team coding standards (apply to ALL contributions in this capstone)

- **Language**: Python 3.11+. Use `from __future__ import annotations`.
- **Determinism**: workflow code must be deterministic given a fixed
  input + scripted client. No wall-clock branching, no randomness in
  control flow. Time goes through `telemetry.WorkflowAudit` only.
- **Schemas first**: every role output is parsed + validated via
  `src/schemas.py`. Never trust a raw model dict downstream.
- **No real I/O in the workflow**: patches are produced as data;
  filesystem writes are the host's job. Tests use `FakeClaudeClient`.
- **TDD**: write the failing test before the implementation. In PLAN
  mode the workflow itself enforces this — the tester runs before the
  implementer.

## Workflow ordering (canonical)

- **PLAN mode** (multi-file / architectural):
  `planner → tester (failing) → implementer → reviewer (loop)`
- **DIRECT mode** (single, well-defined fix):
  `implementer → tester → reviewer (loop)`

Picking the mode is the classifier's job. The default heuristic lives
in `src/workflow.py::default_complexity_classifier`. Override it via
the `classifier=` constructor arg for tests.

## Anti-patterns we explicitly reject

- Encoding team standards as inline comments scattered across files.
- Putting team standards in `~/.claude/CLAUDE.md` (user-level) where
  only one engineer will see them.
- Always running PLAN mode for trivial one-line fixes (wasted Opus
  tokens + latency).
- Running tests _after_ the reviewer in PLAN mode (skips TDD).
