# Module 05 — Exercises

Six exercises, one per lesson plus a synthesis. Reference answers
included; close them and try first.

---

## E5.1 — Place the rule {#e51}

For each, identify the right location (user / project / directory /
enterprise) **and** whether it needs more than `CLAUDE.md` (hook? CI?).

1. "Always use `pnpm`, not `npm` or `yarn`."
2. "Never write files in `infra/prod/`."
3. "All commits must include the JIRA ticket reference."
4. "I prefer two-space indents."
5. "Tests for `backend/` use pytest; tests for `frontend/` use vitest."
6. "Never call the OpenAI API directly; use the `app/clients/llm.py` wrapper."
7. "All PRs must pass `make ci` (lint + typecheck + test)."
8. "Don't include emojis in PR descriptions."

### Reference

1. **Project.** Repo convention; everyone benefits.
2. **Enterprise + PreToolUse hook + filesystem ACL.** Policy that
   must not be bypassed. CLAUDE.md alone is advisory.
3. **Project.** Convention; pair with a CI lint to enforce.
4. **User.** Personal preference; should not be in the team repo.
5. **Directory.** `backend/CLAUDE.md` and `frontend/CLAUDE.md` —
   each scope describes its own conventions.
6. **Project + PreToolUse hook.** Conventional rule plus a hook
   that blocks `requests`/`openai` calls outside the wrapper.
7. **Project + CI gate.** CLAUDE.md tells the agent; CI enforces
   on every PR regardless of who pushed.
8. **User.** Personal style. If team-wide → project; otherwise
   keep it personal.

---

## E5.2 — Command-or-skill triage {#e52}

Decide: command, skill, or both? Justify.

1. "Generate a conventional-commit message from the staged diff."
2. "Find and fix the flaky test in this test suite."
3. "Open a PR using our template."
4. "Migrate this Django app from class-based views to function-based."
5. "Run the smoke tests against staging."
6. "Audit dependencies for known CVEs and propose upgrades."
7. "Rename a symbol across the entire codebase, including comments."
8. "Bump the package version and tag a release."

### Reference

1. **Command** (`/commit-msg`). User-driven, fast, one-shot.
2. **Skill.** Multi-step investigation; agent should know it has
   this capability and reach for it when symptoms match.
3. **Command** (`/open-pr`). Parametric, user-driven.
4. **Skill.** Long-running, context-heavy; needs restricted tools
   (Read, Edit, no Bash arbitrary); fork context.
5. **Command** (`/smoke staging`). Explicit, parametric.
6. **Skill.** Long investigation; needs read-only deps tools
   (`Bash(npm audit:*)`, `Bash(pnpm audit:*)`), then proposes
   upgrades via Edit; fork context for safety.
7. **Skill.** Refactor is non-trivial; needs Read/Edit/Grep; should
   be invoked autonomously when user asks "rename X to Y."
8. **Command** (`/release minor`). Parametric, user-driven, often
   gated by CI / approval workflow.

---

## E5.3 — Plan or no plan? {#e53}

For each, decide plan mode vs direct execution. Justify in one
sentence.

1. "Rename `oldFn` to `new_fn` in `utils.py`."
2. "Refactor our authentication to use the new SSO provider."
3. "Add a unit test for `parse_date`."
4. "Migrate the database schema to add a `status` column."
5. "Fix the typo in `README.md`."
6. "Switch from REST to GraphQL in `app/api/`."
7. "Run `pytest -q` and report failures."
8. "Remove the `legacy/` directory."

### Reference

1. **Direct.** Single file, mechanical, trivially revertible.
2. **Plan.** Cross-cutting auth change; many files; high blast radius.
3. **Direct.** Single file or two; TDD micro-loop is enough.
4. **Plan.** Schema migration; needs careful ordering; possibly
   un-revertible once deployed.
5. **Direct.** One line; immediate.
6. **Plan.** Architectural change; many files; breaks API contracts.
7. **Direct.** Read-only; agent reports findings.
8. **Plan.** Delete-cost is high if anything still imports from
   `legacy/`. Want to see the dependency analysis before deleting.

---

## E5.4 — Review pipeline design {#e54}

A team wants Claude to review every PR. Audit this proposal and
list at least 5 issues.

```yaml
name: PR Review
on: pull_request
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: claude -p "Review this PR. Approve if good." > review.txt
      - run: gh pr comment $PR --body-file review.txt
```

### Reference issues

1. **No structured output.** Plain text; can't gate on a verdict
   field. Use `--output-format json` + a JSON Schema.
2. **No session isolation.** If a generator job exists, same agent
   may have written the PR — biased review. Use `--session-id`
   and a clean session.
3. **No tool scoping.** Reviewer should be **read-only**
   (`--allowed-tools Read,Grep,Glob,Bash(git diff:*)`).
4. **No step budget.** `--max-turns N` to prevent runaway loops.
5. **No idempotency.** Re-runs of the workflow post duplicate
   comments. Use a comment idempotency key.
6. **No caching.** Re-running on the same diff re-pays the API
   cost. Hash the diff; cache by hash.
7. **Failure semantics confused.** Should "request_changes" fail
   the build? Refusals? Define each.
8. **No cost telemetry.** Token usage unrecorded → cost
   runaways undetected.
9. **No JSON Schema validation step.** Even with `--output-format
json`, the `result` content needs schema validation before
   posting.

---

## E5.5 — Batch or sync? {#e55}

For each, choose Batches API or sync. Justify.

1. Tag 100,000 historical tickets with intent categories.
2. Real-time chat assistant for customer support.
3. Nightly: extract metrics from yesterday's 50k log files.
4. Eval run: 1,000 prompts × 5 model variants.
5. Interactive code completion in an IDE.
6. Generate translations for 20,000 product descriptions.
7. On-PR review (this lesson).
8. Generate daily summaries from yesterday's chat sessions
   (per-user, 50k users).

### Reference

1. **Batches.** Embarrassingly parallel, non-interactive, large N,
   24h fits. 50% savings.
2. **Sync.** Interactive; user waiting. Always sync.
3. **Batches.** Bulk extraction, nightly cadence.
4. **Batches.** Classic eval use case. 5 batches of 1k each.
5. **Sync.** Sub-second latency; sync (and consider Haiku-tier
   model + prompt caching).
6. **Batches.** Bulk translation; independent items; large N.
7. **Sync.** Per-PR latency matters (developers waiting); use
   `claude -p` real-time. (For very large nightly review backlogs
   you might switch some to batches.)
8. **Batches.** Per-user, independent, non-interactive, large N.

---

## E5.6 — Synthesis: design a CI review system {#e56}

Design (no code; just architecture):

1. Workflow file shape (jobs, dependencies, triggers).
2. Generator + reviewer session isolation strategy.
3. Tool scoping per job.
4. Schema for the review JSON output (verdict, findings, severity).
5. Caching key strategy.
6. Idempotency for posted comments.
7. Cost & latency budget per PR.
8. Failure modes & how each is handled.

Score your design against the M04 hook-table mindset: every
high-stakes step should have at least two layers of enforcement.

→ This is Capstone-4 territory. Bring the design when you build it.
