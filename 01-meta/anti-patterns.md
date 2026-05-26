# Anti-Patterns Cheatsheet (18)

> These are the most common _wrong_ answers on the exam. Learn to spot them instantly.
> Format: ❌ wrong → ✅ correct, with the _why_.

## Domain 1 — Agentic Architecture & Orchestration

1. **❌ Parsing natural-language output to decide when the loop ends.**
   ✅ Check `stop_reason`. Values: `tool_use` (continue), `end_turn` (stop).
   _Why:_ NL parsing is probabilistic; `stop_reason` is deterministic and contractual.

2. **❌ Arbitrary iteration caps as the primary stopping mechanism.**
   ✅ Let the loop terminate naturally via `stop_reason`. Use a cap only as a runaway safety net (e.g., 25).
   _Why:_ Caps cause premature termination on legitimate long tasks.

3. **❌ Prompt-based enforcement of critical business rules** ("never refund > $500").
   ✅ Use programmatic **hooks** (e.g., `PostToolUse`) to intercept tool calls deterministically.
   _Why:_ Prompts are probabilistic. Hooks cannot be bypassed by jailbreak phrasing.

4. **❌ Coordinator parses NL output from subagents.**
   ✅ Subagents return **structured results** with explicit error fields.

5. **❌ Flat multi-agent (peers calling peers).**
   ✅ **Hub-and-spoke**: one coordinator → isolated subagents. Better context isolation.

6. **❌ Monolithic prompt for a multi-step task.**
   ✅ Decompose: prompt chaining for known structure, adaptive decomposition for dynamic structure.

## Domain 2 — Tool Design & MCP

7. **❌ Generic error messages** (`"Operation failed"`).
   ✅ Include `isError`, `errorCategory`, `isRetryable`, and human-readable context.
   _Why:_ Claude needs structured signal to decide whether to retry, escalate, or give up.

8. **❌ Silently suppressing tool errors** (return `[]` as if success).
   ✅ Distinguish _access failure_ from _genuinely empty results_. Surface the failure.

9. **❌ 18+ tools attached to one agent.**
   ✅ 4–5 tools per agent; scope tool access per-subagent.
   _Why:_ Tool-selection accuracy degrades with tool count.

10. **❌ Vague tool descriptions** ("get data").
    ✅ Include input formats, examples, edge-case behavior, units, time zones.

## Domain 3 — Claude Code

11. **❌ Putting team rules only in user-scope `CLAUDE.md`.**
    ✅ Project-scope `CLAUDE.md` so all teammates inherit them; user scope for personal prefs.

12. **❌ Building a one-off slash command for something invoked from many contexts.**
    ✅ Use a **skill** (`SKILL.md` with `context: fork`, scoped `allowed-tools`).

## Domain 4 — Prompt Engineering & Structured Output

13. **❌ Vague instructions** ("write a good summary").
    ✅ Explicit criteria with measurable bars ("≤120 words, includes X/Y/Z, no opinions").

14. **❌ Self-reported confidence scores** as the sole escalation trigger.
    ✅ Structured criteria + programmatic checks (e.g., field validation, policy lookup).

15. **❌ Same-session self-review.**
    ✅ Separate sessions for generator vs reviewer to avoid reasoning-context bias.

16. **❌ Optional fields everywhere** — schema doesn't actually enforce structure.
    ✅ Mark genuinely required fields `required`. Use enums + `"other"` escape hatch.

## Domain 5 — Context Management & Reliability

17. **❌ Progressive summarization of critical facts** ("case facts").
    ✅ Keep critical blocks verbatim; summarize only periphery. Position-aware ordering (top/bottom for crucial data) to avoid "lost in the middle".

18. **❌ Sentiment-based escalation** ("angry customer → human").
    ✅ Escalate on **task complexity** and **policy gaps**, not sentiment.

---

## Quick-Drill Flashcards

> Cover the right column. Recall the correct fix. Flip & verify.

| Anti-pattern                    | Correct approach                        |
| ------------------------------- | --------------------------------------- |
| NL parsing for loop end         | `stop_reason`                           |
| Iteration cap = stop logic      | Natural termination                     |
| Prompt enforces refund rule     | Hook                                    |
| Generic error string            | `isError`/`errorCategory`/`isRetryable` |
| Empty list = silent success     | Distinguish access failure              |
| 18 tools per agent              | 4–5 tools                               |
| Same-session self-review        | Separate sessions                       |
| Aggregate accuracy only         | Per-doc-type metrics                    |
| Summarize case facts            | Keep verbatim                           |
| Crucial data mid-context        | Top/bottom positioning                  |
| Sentiment-driven escalation     | Complexity/policy gaps                  |
| Coordinator parses subagent NL  | Structured results                      |
| Flat multi-agent                | Hub-and-spoke                           |
| One mega-prompt                 | Decompose                               |
| `tool_choice: any` when 1 valid | Forced specific tool                    |
| All-optional schema             | Required + enum + `other`               |
| User-scope team rules           | Project-scope `CLAUDE.md`               |
| Slash command everywhere        | Skill                                   |
