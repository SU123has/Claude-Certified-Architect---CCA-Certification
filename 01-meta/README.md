# 01-meta — Meta, references, and shared utilities

This folder holds non-module content used across the curriculum.

- `how-to-study.md` — the study loop (TDD-style learning).
- `setup.md` — environment & tooling (Copilot-only, no API key).
- `glossary.md` — terms you'll encounter, kept current.
- `anti-patterns.md` — the 18-anti-pattern master sheet (exam-critical).
- `error-log.md` — your personal wrong-answer journal.
- `lib/` — shared Python utilities. Most importantly:
  - `anthropic_client.py` — the **`FakeClaudeClient`** (port/adapter for the
    Messages API) that all examples and tests import. Built in Module 01.
  - `schemas.py` — reusable Pydantic models.
  - `eval_utils.py` — evaluation helpers (precision/recall, kappa).
  - `obs.py` — lightweight tracing / structured logging.
