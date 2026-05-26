# Exam-Day Gotchas

Last-minute reminders. Read once the morning of the exam, then close.

## Reading questions

1. **Read the stem TWICE.** Most wrong answers come from misreading a single word ("never" vs "always", "user-scope" vs "project-scope", "PostToolUse" vs "PreToolUse").
2. **Identify the anti-pattern first, then pick the fix.** Every distractor maps to one of the 18 anti-patterns. Recognize the pattern → eliminate the distractors → the correct answer is whatever's left.
3. **"Always" and "never" in options are usually wrong** unless the topic is `stop_reason`, hooks, or schema enforcement (where deterministic absolutes are correct).
4. **The longest option is not always the right one.** Pick the shortest _complete_ answer that matches the architectural principle.

## Domain 1 — Agentic Architecture (25%)

- **`stop_reason` checks**: `tool_use` → keep looping; `end_turn` → stop. NEVER parse text for "done" / "complete" / "finished".
- **Iteration cap (~25)** is a _safety net_, not the _primary_ termination signal.
- **PostToolUse hook** runs _after_ a tool_use block is observed and _before_ the handler executes. It's the place to enforce business rules deterministically (refund caps, blast radius, idempotency).
- **Hub-and-spoke** = coordinator + isolated subagents with **scoped** context. Never share full coordinator history with subagents.
- **Decomposition**: prompt chaining when the structure is known statically; adaptive when it's discovered at runtime (e.g. research planning).

## Domain 2 — Tool Design & MCP (20%)

- **4–5 tools per agent is the budget.** If a question shows 18 tools → distribute across subagents (anti-pattern #9).
- **Tool errors are structured**: `{ "isError": true, "errorCategory": "...", "isRetryable": false, ... }`. Never `"Operation failed"`.
- **Empty results ≠ access failure.** `lookup_customer(unknown_id)` → `{"error": "customer_not_found"}`. `search_orders(valid_customer, no_match)` → `{"orders": [], "count": 0, "status": "no_matches"}`.
- **Built-in tools beat Bash for file ops.** `Bash("cat foo")` is always wrong → use `Read`. `Bash("grep …")` → use `Grep`. `Bash("find …")` / `Bash("ls …")` → use `Glob`.
- **Edit vs Write**: `Edit` for targeted in-file changes; `Write` replaces the ENTIRE file (use with `acknowledge_replace=True` on an existing file).
- **`.mcp.json`**: project-level, version-controlled, secrets via `${ENV_VAR}` — never hardcoded.

## Domain 3 — Claude Code (20%)

- **CLAUDE.md hierarchy**: project `.claude/CLAUDE.md` (team) > user `~/.claude/CLAUDE.md` (personal). Team standards always go in project scope.
- **Skills > one-off slash commands** when the operation runs from many contexts. Skills use `context: fork` to isolate exploration and `allowed-tools:` to restrict reach.
- **Plan mode** for multi-file architectural changes. **Direct execution** for simple, well-defined fixes. NEVER "always use plan mode".
- **CI/CD**: `-p` flag for non-interactive + `--output-format json` for structured results.
- **Nightly audits**: Message Batches API — 50% cost savings, 24h SLA, for non-urgent work. Synchronous for PR-time review.
- **Generator vs reviewer in SEPARATE sessions** to avoid confirmation bias.
- **TDD ordering**: failing test → implement → verify (tests stay green) → refine. Not "implement, then add tests later."

## Domain 4 — Prompt Engineering & Structured Output (20%)

- **`tool_use` guarantees STRUCTURE, not SEMANTICS.** Always validate business rules separately.
- **Validation-retry loops** must include **specific** error details (which field, what's wrong). Never "there were errors, try again."
- **Few-shot examples**: 2–4, covering edge cases. More than 4 wastes tokens; fewer than 2 leaves coverage gaps.
- **JSON schema**: required fields are `required`; ambiguous categories get an `other` enum + `*_detail` free-text field.
- **`tool_choice`**: force a specific tool when only one is valid; `"any"` only when the model legitimately chooses among many.
- **Multi-pass review**: generator → reviewer in separate sessions, each enforcing a schema.

## Domain 5 — Context Management & Reliability (15%)

- **Case facts go in an immutable block at the start of context.** Customer name, account ID, order ID, amounts. Never summarize these.
- **Position-aware ordering**: critical info at the top OR bottom (lost-in-the-middle).
- **Escalation triggers**: explicit customer request | policy gap | capability limit | business threshold. NOT sentiment. NOT self-reported low confidence.
- **Provenance on every finding**: source URL + confidence + (timestamp where available). Conflict resolution by **confidence**, tiebreak by **URL**, escalate when truly tied.
- **Structured error propagation**: report what was attempted + error type + distinguish access failure from empty result.

## Question-type playbook

| Stem pattern                                    | Reflex                                      |
| ----------------------------------------------- | ------------------------------------------- |
| "How should the loop terminate?"                | `stop_reason`                               |
| "How to enforce a business rule?"               | PostToolUse hook                            |
| "How should subagents return data?"             | Structured fields, not prose                |
| "How to share context with subagents?"          | Pass ONLY task-relevant context             |
| "How to handle subagent failure?"               | Structured error w/ attempted-action + type |
| "Where should team standards live?"             | Project-scope `.claude/CLAUDE.md`           |
| "When to use plan mode?"                        | Multi-file architectural changes            |
| "How to run Claude in CI?"                      | `-p` + `--output-format json`               |
| "Nightly code audit — sync or batch?"           | Batch (50% cheaper, 24h fine)               |
| "How to guarantee JSON output?"                 | `tool_use` + schema + `tool_choice`         |
| "What about correctness?"                       | Validate semantics separately               |
| "How to retry on validation failure?"           | Include specific field errors               |
| "How to handle ambiguous document type?"        | `other` enum + detail field                 |
| "How to preserve customer details?"             | Immutable case-facts block                  |
| "When to escalate?"                             | Complexity / policy gap (NOT sentiment)     |
| "How to resolve conflicting subagent findings?" | Provenance → confidence → URL tiebreak      |
| "18 tools available — which to use?"            | Distribute across subagents (4–5 each)      |
| "Read a config file?"                           | `Read` tool (never `Bash("cat …")`)         |
| "Modify one line in a file?"                    | `Edit` (not `Write`)                        |
| "Secrets in `.mcp.json`?"                       | `${ENV_VAR}` substitution                   |

## Time management (timed mocks + real exam)

- **Budget: 90 sec/question average** over 50 questions → never spend > 2 min on a single question first pass.
- **Flag and skip** anything ≥ 2 min in. Return at the end with whatever time is left.
- **Final 10 minutes**: never leave anything blank. Make an educated guess based on the anti-pattern framework.

## Mental setup

- Eat, hydrate, bathroom break. Banal but real.
- If you see a scenario you didn't drill (rare — you covered all 6 in capstones), default to: hub-and-spoke + `stop_reason` + structured tool errors + project-scope config + immutable facts + escalate on policy gap. That hits 80%+ of any scenario.
- ≥80% to pass. **You only need 40/50.** You can miss 10 questions.
