# Module 05 — Cheatsheet

One-page reference. Dense. Memorize the **bold** bits.

---

## `CLAUDE.md` cascade

**Order of application:** user → project → directory → enterprise.

| Layer      | Path                                    | Lifetime            |
| ---------- | --------------------------------------- | ------------------- |
| User       | `~/.claude/CLAUDE.md`                   | Personal            |
| Project    | `<repo>/CLAUDE.md`                      | Team-wide           |
| Directory  | `<repo>/<subdir>/CLAUDE.md`             | Per-area            |
| Enterprise | `/etc/claude-code/managed-settings/...` | Platform / security |

- Layers **append**; conflicts resolved by the model. **Design
  non-overlapping rules.**
- Each line of `CLAUDE.md` is paid for **every turn**. Bullet > paragraph.
  Link > inline. ≤150 lines per layer.
- `CLAUDE.md` is **prompt, not enforcement**. High-stakes rules → also hooks + CI.

## `@import`

- `@<relative-path>` from the importing file.
- Failure modes: cycle (error), missing (error), depth > 3 (error), duplicate (dedupe).
- Conventional location: `.claude/rules/<topic>.md`.

## Where rules live

| Kind                          | Layer             |
| ----------------------------- | ----------------- |
| Personal style                | User              |
| Team convention               | Project           |
| Per-area (e.g. backend vs fe) | Directory         |
| Security / compliance         | Enterprise + hook |

---

## Commands vs Skills

| Property     | Command                      | Skill                                   |
| ------------ | ---------------------------- | --------------------------------------- |
| Invoked by   | User: `/<name>`              | **Agent autonomously**                  |
| Location     | `.claude/commands/<name>.md` | `.claude/skills/<name>/SKILL.md`        |
| Shape        | Single .md, "imperative"     | Directory, "noun" (named capability)    |
| Tool scoping | Uses session tools           | **`allowed-tools` list**                |
| Context      | Inherits                     | **`context: fork`** (default) / inherit |
| Discovery    | `/help`                      | Via `description`                       |
| Best for     | Macros, one-shots            | Multi-step capabilities                 |

### `SKILL.md` frontmatter

```yaml
---
name: refactor-tests # [a-z][a-z0-9-]*
description: | # ≥80 chars, with USE WHEN & DO NOT USE
  …USE WHEN…  …DO NOT USE…
context: fork # default; use inherit only with reason
allowed-tools: [Read, Edit, Bash(pytest:*)] # NEVER Bash(*)
argument-hint: optional scope
---
```

**Description is the single highest-leverage line in any skill.**

---

## Plan mode

- **Two-phase commit.** Phase 1 = read-only proposal; phase 2 = approval + execute.
- Use it for: multi-file changes, hard-to-revert changes, wide blast radius.
- Skip it for: single-file mechanical changes, read-only investigation, tight TDD loops.

### Good plan ingredients

1. File list with rationale.
2. Order of operations.
3. Risks.
4. Acceptance criteria (often the failing tests).
5. Explicit uncertainties.

### TDD micro-loop

`RED (failing test)` → `GREEN (minimal code)` → `REFACTOR (cleanup)` → next slice.

Spec by example; bounded blast radius; detectable regressions.

---

## Headless / CI

| Concept                  | Flag (concept)                | Notes                           |
| ------------------------ | ----------------------------- | ------------------------------- |
| One-shot prompt          | `-p "…"`                      | Non-interactive                 |
| Machine-parseable output | `--output-format json`        | Add JSON Schema validation step |
| Streaming output         | `--output-format stream-json` | NDJSON; for live progress       |
| Step budget              | `--max-turns N`               | Liveness guard                  |
| Tool whitelist           | `--allowed-tools …`           | Capability scoping              |
| Session                  | `--session-id` / `--resume`   | Event sourcing (CS8)            |
| Model pin                | `--model`                     | Reproducibility                 |

### Session isolation (generator vs reviewer)

**Same agent writing AND reviewing → biased review.**

Fix: **separate session id + read-only tools + critique-oriented prompt** (+ optional different model).

### CI failure semantics

- `refusal` → warning, not failure.
- `max_tokens` → error, retry once with bigger budget.
- Schema validation failure → fail the job.
- Rate-limit → retry with backoff (M04 L4.2).
- `request_changes` verdict → don't fail the build; let GitHub PR reviews do their thing.

### Required CI hygiene

- **Idempotency** (no duplicate PR comments on re-runs).
- **Caching** (PR diff hash → cached review).
- **Cost telemetry** (token usage per workflow).
- **JSON Schema validation** of the model's structured output.

---

## Message Batches API

**Trade-off:** up to **24h latency** for **~50% cost savings**.

### Use when

- Embarrassingly parallel.
- Non-interactive (no user waiting).
- Large N (≥100; ideal at thousands).
- Independent items (no inter-dependency).
- Each item bounded (no tool-use loops).

### Don't use when

- Interactive / latency-sensitive.
- Items depend on each other (workflow, not batch).
- Tool-use loops required.

### 6-stage pipeline

**plan → submit → poll → reconcile → retry → sink**

| Stage     | Key concerns                                                     |
| --------- | ---------------------------------------------------------------- |
| plan      | Chunk size; tier limits; failure isolation                       |
| submit    | Persist `(batch_id, custom_ids)` **before** the API call         |
| poll      | Exponential backoff (start 30s, cap 5min); total ≤ 26h           |
| reconcile | Match results by `custom_id`; classify failures (M03 taxonomy)   |
| retry     | Retryable categories only; cap rounds (3); smaller retry batches |
| sink      | Durable storage with audit metadata; idempotent upsert           |

### Little's Law for batches

`items_in_flight ≤ λ × 24h`. Size storage & retries accordingly.

### Canonical use case

**Eval pipelines** (M07): N prompts × M variants, async, 50% off.

---

## Numbers worth memorizing

- 4 `CLAUDE.md` layers (user/project/directory/enterprise).
- Import depth ≤ 3.
- Description ≥ 80 chars with USE WHEN + DO NOT USE.
- Skills: ≤ 5 tools each (M03 invariant carried over).
- Plan mode: phase 1 read-only, phase 2 approved.
- CI step budget: `--max-turns` between 3 and 10 typically.
- Batches: ~50% off; 24h SLA; chunk in ~10k batches; cap retries at 3.

---

## CS adjacencies to recall on demand

Configuration cascades; conventions over configuration; linters as
policy enforcement; DX as a product; two-phase commit; dry runs;
TDD / spec-by-example; pipelines as DAGs with caching; GH Actions
internals; separation of duties; independence of samples; batch vs
stream; tail-latency engineering; queueing theory (Little's Law);
NDJSON / SSE; JSON Schema; idempotency keys.
