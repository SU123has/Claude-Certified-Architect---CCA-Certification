# Module 05 — Copilot drills

Practice writing prompts that elicit architecture-level answers.

---

### D5-1 · `CLAUDE.md` audit

> _"Here is a 220-line `CLAUDE.md` from our repo (paste). Audit it
> against: (a) density — is every line carrying information? (b)
> scope — are personal preferences leaking in? (c) enforcement
> realism — which rules need hooks or CI gates, not just text? (d)
> import structure — should some sections move to
> `.claude/rules/_.md`? Output: a tightened ≤60-line version, a
`.claude/rules/` proposed split, and a list of rules requiring
> hook enforcement."\*

---

### D5-2 · Skill description rewriter

> _"Here is the `description` field from `SKILL.md` for our
> `migrate-tests` skill (paste). Rewrite it to: (a) state precisely
> what the skill does, (b) include explicit USE WHEN list, (c)
> include explicit DO NOT USE list, (d) avoid jargon a model
> wouldn't recognize. Then produce 5 user prompts that should
> trigger the skill, and 5 user prompts that should NOT trigger
> it — to use as offline evals."_

---

### D5-3 · Skill `allowed-tools` tightening

> _"Here is a `SKILL.md` with `allowed-tools: [Read, Edit, Bash(_)]`(paste). Narrow the tool scope to the minimum needed for the
skill's stated purpose. List each tool removed and what its
removal blocks. Suggest a`PreToolUse` hook that would catch any
> remaining policy violation within the narrowed scope."\*

---

### D5-4 · Plan-mode plan grader

> _"Here is a 14-step plan the agent produced (paste). Score it on:
> (a) file list with rationale, (b) order of operations, (c) risks
> identified, (d) acceptance criteria, (e) uncertainties surfaced.
> Identify the three weakest steps and rewrite. Identify the
> missing step (think deployment / migration / docs). Output a
> corrected plan."_

---

### D5-5 · CI review workflow design

> _"Design a `.github/workflows/claude-review.yml` for a TypeScript
> monorepo. Requirements: (a) runs on PR open / synchronize, (b)
> separate session from any 'generate' job, (c) read-only tools
> only, (d) JSON output validated against `schemas/review.schema.json`,
> (e) idempotent (no duplicate comments on re-runs), (f) cached by
> PR diff hash, (g) cost-tracked (emit usage metrics), (h) fails
> only on hard errors (refusals are warnings, not failures).
> Include the schema, the system prompt, and an Anthropic-key
> rotation strategy."_

---

### D5-6 · Batch pipeline design

> _"Design a nightly batch pipeline that tags ~50k new support
> tickets per day. Cover: (a) chunking strategy with rationale,
> (b) durable submit log for crash recovery, (c) polling with
> backoff (start, cap, total budget), (d) per-item retry policy
> (which error types are retryable; cap), (e) sink to Postgres with
> idempotent upsert on `custom_id`, (f) OpenTelemetry metrics, (g)
> daily cost alert. Output Python + a `pyproject.toml` dep list."_

---

### D5-7 · Failure-mode brainstorm

> _"For a Claude-powered CI review system, enumerate failure modes
> that could lead to: (a) merging bad code, (b) blocking good code,
> (c) leaking secrets, (d) cost runaway, (e) PII in review
> comments. For each, name the layer (prompt / hook / CI gate /
> human approval) that should catch it. Sort by severity ×
> likelihood."_

---

### D5-8 · `CLAUDE.md` linter

> _"Write a Python script that lints a `CLAUDE.md` cascade. Checks:
> (a) all `@imports` resolve, (b) no import cycles, (c) max depth
> 3, (d) no broken markdown headings, (e) detect rules that are
> 'enforce' language but lack a hook reference, (f) detect personal
> preferences in project-level files (heuristics: 'I prefer', 'my'),
> (g) length budget per layer (≤150 lines each). Output: pass/fail
> with line-numbered violations."_

Run these against Claude _and_ against Copilot. Compare. Where the
answers differ, that's where your knowledge is shaky.
