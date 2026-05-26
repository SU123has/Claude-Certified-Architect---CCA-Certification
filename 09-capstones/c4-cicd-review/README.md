# C4 — CI/CD Code Review Pipeline

**Exam scenario covered:** 5 (CI/CD code review automation).

A *non-interactive batch pipeline* that runs in CI when a pull
request opens or updates. It produces a structured
`PullRequestReport` with per-file findings and a final gate
verdict (`approve` / `request_changes` / `block`).

## Pattern: scatter-gather with cost-aware routing

This is intentionally **different from C2 and C3**:

| Capstone | Pattern              | Control flow         | Why                                    |
| -------- | -------------------- | -------------------- | -------------------------------------- |
| C2       | Agent loop           | Model-driven         | Tool sequence unknown ahead of time.   |
| C3       | Sequential workflow  | Host-driven, linear  | Pipeline shape is fixed; roles differ. |
| **C4**   | **Scatter-gather**   | **Host-driven, fan-out** | **Per-file work is independent.**      |

Per-file work is independent, so we **fan out** (triage + lint per file,
security only on risky files) and **fan in** (aggregate + dedupe) before
asking a single Opus call to render the gate verdict.

## Pipeline

```
┌──────────────────────────────────────────────────────────────┐
│ STAGE 1  TRIAGE (per file)           model: haiku            │
│   classifies file, assigns risk tier (low/medium/high/crit) │
├──────────────────────────────────────────────────────────────┤
│ STAGE 2  LINT REVIEW (per file)      model: sonnet           │
│   structured Findings: severity, category, line, message     │
├──────────────────────────────────────────────────────────────┤
│ STAGE 3  SECURITY SCAN (risky only)  model: sonnet           │
│   only runs on files where triage.risk >= SCAN_FLOOR         │
├──────────────────────────────────────────────────────────────┤
│ STAGE 4  AGGREGATE + DEDUPE          local                   │
│   merge per-file findings; sort by severity                  │
├──────────────────────────────────────────────────────────────┤
│ STAGE 5  GATE DECISION               model: opus             │
│   approve / request_changes / block + blockers[]             │
└──────────────────────────────────────────────────────────────┘
```

See [diagram.md](diagram.md).

## Cost-aware routing (the headline design choice)

A naive review pipeline runs the same Sonnet/Opus prompt on every
file — fine for tiny PRs, ruinous for monorepos. C4 uses **two
budget levers**:

1. **Stage selection by risk.** Only files at or above
   `SECURITY_SCAN_RISK_FLOOR` get the security pass. Tests, docs, and
   trivial config diffs skip it.
2. **Model tier by stage.** Haiku for the cheap classifier, Sonnet for
   the bulk review/security work, Opus only for the single gate call.

Estimated cost on a 20-file PR with 3 risky files:

```
20 × triage (haiku)     + 20 × review (sonnet)
+ 3 × security (sonnet) + 1 × gate (opus)
```

vs. a naive "Opus on everything" pipeline (20 × opus_review +
20 × opus_security + 1 × opus_gate) → roughly 10–15× cheaper for
the same gate verdict.

## Layered safety

| Concern             | Where enforced                                |
| ------------------- | --------------------------------------------- |
| Oversized PR        | `pipeline.run` rejects PRs above `MAX_FILES`. |
| Oversized file      | `schemas.validate_pr` rejects bombs.          |
| Parse drift         | Each stage's output validated via `schemas`.  |
| Token / cost runaway| `pipeline` pre-flights budgets between stages.|
| Gate spoofing       | Gate verdict is a closed enum; blockers must come from real findings. |

## Design decisions

1. **Triage is not allowed to mark its own file approved.** It only
   produces `risk` and `language`. The gate is the only stage that
   issues a verdict — keeps responsibility singular.
2. **Security only on risky files.** Saves cost. The triage prompt is
   tuned to over-flag rather than under-flag (false positives are
   cheaper than missed CVEs).
3. **Aggregation is local code, not a model call.** Dedupe and sort
   are deterministic — no need to spend tokens.
4. **Gate sees findings only, not raw diffs.** Keeps the gate prompt
   small and focused on policy. The "did the model see the code?"
   question is answered by reviewer + security stages.
5. **Order-stable findings.** Sorted by (severity, file_path, line) so
   re-runs produce byte-identical reports — critical for CI caching.

## Exam-domain mapping

| Domain                  | Where it shows up                                  |
| ----------------------- | -------------------------------------------------- |
| Domain 1 — Architecture | Scatter-gather + router; explicit pattern choice.  |
| Domain 2 — Implementation | Structured outputs per stage; deterministic agg.  |
| Domain 3 — Optimization | Two-axis cost control (risk floor × model tier).   |
| Domain 4 — Eval & Prod  | Golden PRs by slice; gate verdict gate.            |
| Domain 5 — Security & Cost | Security-floor routing; explicit budgets.        |

## CI/CD CLI usage (`-p` + `--output-format json`)

In CI, this pipeline is invoked through a thin shim at `src/cli.py`
(also runnable as `python -m cli`). The shim mirrors the same
non-interactive contract the Claude Code CLI exposes — the one the
exam expects you to recognise:

```bash
# Correct: non-interactive, structured output, file-driven input.
python -m cli --pr pr.json -p --output-format json > report.json
```

| Flag                      | Why it exists                                                |
| ------------------------- | ------------------------------------------------------------ |
| `--pr <file>`             | PR payload as JSON on disk. No stdin piping, no TTY prompts. |
| `-p` / `--print`          | "Print mode" — non-interactive. Accepted as a no-op for parity with the Claude Code CLI muscle memory; this tool has no other mode. |
| `--output-format json`    | Structured output for downstream CI parsing. The only supported format; argparse rejects anything else. |
| `--script <file>`         | Offline-only: scripted `FakeClaudeClient` responses. In production, swap for a real Anthropic adapter. |

**Anti-patterns this contract avoids:**

* Interactive REPL invocation from CI (blocks the runner, no scriptable
  output).
* Piping the PR body through stdin (fragile; no schema; encoding bugs).
* Plain-text output scraped with regex (drifts the moment the prompt
  changes; brittle gates).

## Nightly audit pipeline (batch mode)

PR-time review uses the **synchronous** `ReviewPipeline` because a
human is waiting on the verdict. For *non-urgent* nightly audits —
sweeping a backlog of merged PRs for late-arriving security or style
regressions — use the **batched** path in `src/batch_audit.py`.

```python
from batch_audit import NightlyAuditBatcher, FakeBatchClient
from pipeline import ReviewPipeline

batcher = NightlyAuditBatcher(
    pipeline=ReviewPipeline(client=claude),
    batch_client=FakeBatchClient(),    # real adapter in prod
)
report = batcher.audit(prs)   # BatchAuditReport(mode="batch", ...)
print(report.total_cost_usd, "vs sync:", report.synchronous_cost_usd)
```

| Mode             | When to use                          | Cost vs sync | Latency       |
| ---------------- | ------------------------------------ | ------------ | ------------- |
| `ReviewPipeline` | PR-time review (human waiting)       | baseline     | seconds       |
| `NightlyAuditBatcher` (batch)  | Nightly backlog audits | **50% off**  | up to 24h     |

`BATCH_DISCOUNT = 0.5` mirrors Anthropic's Message Batches API
pricing — the batcher reports `savings_vs_sync` explicitly so the
discount is visible in telemetry. Each per-PR result is wrapped in a
`BatchPRItem` tagged `mode="batch"` so dashboards can split traffic by
path.

**Anti-pattern this avoids:** running synchronous `messages.create()`
calls overnight for non-urgent work — same latency budget, roughly
2× the cost, no benefit.

## Postmortem (what I'd change next)

- **Parallelise per-file stages.** The current loop is synchronous for
  test determinism. In production, use `asyncio.gather` over files.
- **Caching by file-content hash.** A modify-then-unchanged file gets
  the same triage + review every time — cache by `sha256(content)`.
- **Tunable risk floor per-language.** Python and TypeScript benefit
  from different security baselines.
- **Adversarial eval slice.** Add a golden PR that tries to bait the
  gate (e.g., a docs file mentioning "SQL injection" in prose).
