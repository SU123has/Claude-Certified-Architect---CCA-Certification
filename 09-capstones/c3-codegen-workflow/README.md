# C3 — Code Generation Team Workflow (Claude Code)

**Exam scenarios covered:** 2 (multi-step coding workflow), 4 (code generation team).

A _deterministic orchestration_ over four role-specialised Claude calls:
**Planner → Implementer → Reviewer → Tester**, with a bounded
revision loop between Implementer and Reviewer. Cleanly contrasts with
[C2](../c2-support-agent/README.md), which is a non-deterministic
agentic loop.

## Why orchestration, not an agent loop

Tasks like "implement this feature" have a _predictable shape_: you
plan, you write, you review, you test. The model doesn't need to decide
"should I review now?" — the host decides that. This buys:

- **Predictable cost** — fixed call count per round.
- **Predictable latency** — no runaway loop.
- **Per-role tuning** — Opus for planning (deep), Haiku for tests
  (cheap, parallelisable), Sonnet for the bulk middle.
- **Independent prompts + evals** — each role has its own golden set.

Use an _agent_ only when control flow itself is uncertain. Coding tasks
have a known control flow.

## Roles & model routing

| Role        | Model               | Why                                                                    |
| ----------- | ------------------- | ---------------------------------------------------------------------- |
| Planner     | `claude-opus-4`     | Most expensive, smallest # of tokens; pays for itself in better plans. |
| Implementer | `claude-sonnet-4-5` | Bulk reasoning + code generation.                                      |
| Reviewer    | `claude-sonnet-4-5` | Needs to read code carefully; same tier as writer.                     |
| Tester      | `claude-haiku-4`    | Test scaffolding is mechanical; lean + fast.                           |

This **model-routing-by-role** pattern is exam-relevant: scenario 2
(workflow) and scenario 4 (code team) both reward this design.

## Architecture (state machine)

The orchestrator picks one of two modes per request via a deterministic
classifier (see `default_complexity_classifier` in
[`src/workflow.py`](src/workflow.py)). The classifier is **injectable**
via the `classifier=` constructor arg so tests can pin behaviour.

### PLAN mode — multi-file / architectural work

```
PLAN ─→ TEST (failing) ─→ IMPLEMENT ─→ REVIEW ─┬─ approved ─→ DONE
                              ^                │
                              └── revise ──────┘   (≤ MAX_REVISION_ROUNDS)
```

The tester writes a **failing test from the plan first** — classic
TDD. The implementer then has to make it pass. The reviewer is the
gate on the revision loop.

### DIRECT mode — simple, well-defined fix

```
IMPLEMENT ─→ TEST ─→ REVIEW ─┬─ approved ─→ DONE
                ^            │
                └── revise ──┘  (re-implement only; tests are one-shot)
```

Plan-mode is wasted Opus tokens on a one-line fix. The heuristic picks
DIRECT when the description has no architectural keywords (`refactor`,
`architecture`, `design`, `migrate`, …) and `files_touched ≤ 1`. The
exam-relevant **anti-pattern** is *"always use plan mode"* — it burns
budget and slows the loop for trivial changes.

Each transition is a _single_ LLM call with a versioned prompt.
Handoffs are structured JSON parsed by [`parsers.py`](src/parsers.py).
`WorkflowResult.stage_order` reports the linear ordering used, and
`WorkflowResult.mode` reports which branch was taken.

See [diagram.md](diagram.md) for the Mermaid.

## Layered safety

| Concern               | Where enforced                                  |
| --------------------- | ----------------------------------------------- |
| Schema drift          | `schemas.py` validates every role output.       |
| Runaway revision loop | `workflow.py` caps at `MAX_REVISION_ROUNDS`.    |
| Cost blow-up          | `workflow.py` pre-flights `MAX_TOTAL_COST_USD`. |
| Patch size            | `schemas.py::validate_patch` rejects bombs.     |
| Prompt drift          | Each role prompt is versioned in `prompts/`.    |

## Design decisions

1. **Reviewer cannot edit code, only verdict.** Forces the
   implementer to be authoritative — avoids two voices on the patch.
2. **Revisions are appended, not overwritten.** The audit log keeps
   every round so we can study why the reviewer kept rejecting.
3. **TDD ordering in PLAN mode: tester runs FIRST.** The plan defines
   the contract; the tester writes a failing test from that contract;
   the implementer makes it pass; the reviewer verifies. This is
   classic red-green-refactor. The earlier version of this workflow
   ran tests after reviewer approval — that's an anti-pattern (no
   failing-test pressure on the implementer). DIRECT mode keeps the
   simpler `implement → test → review` shape because there is no plan
   to test against.
4. **All role outputs validated structurally.** If a parse fails, the
   workflow returns `outcome=failed_parse` rather than continuing on a
   half-shaped object.
5. **No real filesystem writes.** Patches are produced as data; an
   external host applies them. Keeps the workflow trivially testable
   and safe to rerun.

## Exam-domain mapping

| Domain                       | Where it shows up                                      |
| ---------------------------- | ------------------------------------------------------ |
| Domain 1 — Architecture      | Workflow vs. agent trade-off; role-based routing.      |
| Domain 2 — Implementation    | Per-role structured outputs; deterministic state mach. |
| Domain 3 — Optimization      | Haiku for tester, Opus for planner; revision cap.      |
| Domain 4 — Eval & Production | Per-role golden sets; workflow-level outcome gate.     |
| Domain 5 — Security & Cost   | Token / cost pre-flight; patch-size cap.               |

## Postmortem (what I'd change next)

- **Add an optional "Critic" pre-PLAN** if scope creep is common — a
  cheap Haiku pass that asks "is this request actually one feature?"
- **Cache the plan** keyed by feature description hash for retried
  workflows; replanning is the biggest single cost.
- **Push the tester into parallel** once we have multiple test
  files — independent Haiku calls per file.

## CLAUDE.md hierarchy

Claude Code reads three layers of `CLAUDE.md` config. Picking the
right layer for each rule is exam-relevant:

| Layer | Path | Scope | Versioned? | When to use |
| ----- | ---- | ----- | ---------- | ----------- |
| **Project** | `<repo>/.claude/CLAUDE.md` | The whole repo | ✅ yes (committed) | Team coding standards, schemas, workflow ordering — anything every contributor must follow. |
| **Directory** | `<subdir>/CLAUDE.md` (or `<subdir>/.claude/CLAUDE.md`) | One subtree | ✅ yes | Subtree-specific idioms (e.g. `src/server/` uses FastAPI). Lets you encode local rules without polluting the root. |
| **User** | `~/.claude/CLAUDE.md` | Every session for that OS user | ❌ no (local only) | _Personal_ preferences — editor tics, commit-message style. Things no teammate needs to know. |

This capstone ships a sample project-level config at
[`.claude/CLAUDE.md`](.claude/CLAUDE.md). The full rules-of-engagement
write-up lives in [`prompts/claude_md_hierarchy_v1.md`](prompts/claude_md_hierarchy_v1.md).

**Anti-patterns** (exam-style traps):

1. **Team standards in `~/.claude/CLAUDE.md`** — invisible to the rest
   of the team. PRs from other engineers will silently violate "your"
   rules.
2. **Standards as inline code comments** instead of `CLAUDE.md` —
   Claude won't generalise from scattered comments. Codify them once.
3. **One mega-file at the repo root** for a polyglot repo — directory
   scoping keeps FE rules out of BE prompts.

## Skills vs Commands

A **skill** is a reusable capability invoked in a **forked sub-context**
with an **explicit `allowed-tools` allowlist**. A **command** is a macro
that runs in the main session.

Canonical skill frontmatter:

```markdown
---
name: refactor-module
context: fork                       # isolates exploration
allowed-tools:                      # least-privilege
  - read_file
  - grep_search
  - run_in_terminal:pytest
---
```

- `context: fork` — the skill runs in a child session. Exploration noise
  (file dumps, grep hits) stays in the fork; only the structured result
  bubbles back to the parent. Without this, every file the skill reads
  inflates the parent's context window for the rest of the session.
- `allowed-tools:` — explicit tool allowlist. Without it the skill
  inherits **every** parent tool, including risky ones.

Full pattern + anti-patterns: [`prompts/skill_pattern_v1.md`](prompts/skill_pattern_v1.md).

**Anti-pattern** (exam-style trap): *Using a simple command that runs
in the main session context, polluting it with exploration noise* —
later turns degrade as the parent context fills with grep output the
user never asked to see. Pick a skill (forked context) for anything
exploratory or tool-heavy.
