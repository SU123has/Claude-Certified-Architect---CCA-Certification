# Anti-Patterns Drill — Flashcard Set

> Cover the right column. Recall the fix and the *why*. Flip and verify.

Goal: instant pattern-recognition on each of the 18 canonical anti-patterns
([01-meta/anti-patterns.md](../01-meta/anti-patterns.md)). On the real exam
each scenario hides ≥3 of these as distractors — the time savings from
recognizing them on sight is the difference between finishing in 90 min vs running out.

## Domain 1 — Agentic Architecture & Orchestration

| # | ❌ Anti-Pattern | ✅ Correct | Why |
|---|---|---|---|
| 1 | Parsing NL output to decide when the loop ends | Check `stop_reason` (`tool_use` → continue, `end_turn` → stop) | NL parsing is probabilistic; `stop_reason` is contractual |
| 2 | Arbitrary iteration caps as the *primary* stopping mechanism | Let `stop_reason` end the loop naturally; cap is a runaway *safety net* (~25) | Caps prematurely kill legitimate long tasks |
| 3 | Putting a critical business rule in the system prompt ("never refund > $500") | `PostToolUse` hook intercepts tool calls deterministically | Prompts can be jailbroken; hooks cannot |
| 4 | Coordinator parses NL output from subagents | Subagents return **structured results** with explicit error fields | Same reason as #1 — parsing prose is fragile |
| 5 | Flat multi-agent (peers calling peers) | **Hub-and-spoke**: coordinator → isolated subagents | Context isolation; explicit reliability boundaries |
| 6 | Monolithic prompt for a multi-step task | Decompose: prompt chaining (known structure) or adaptive (dynamic) | Each sub-task gets a tight, testable prompt |

## Domain 2 — Tool Design & MCP

| # | ❌ Anti-Pattern | ✅ Correct | Why |
|---|---|---|---|
| 7 | Generic error string (`"Operation failed"`) | `isError` + `errorCategory` + `isRetryable` + human context | Claude needs signal to decide retry/escalate/give up |
| 8 | Silently returning `[]` on a failed lookup | Distinguish *access failure* (error) from *empty results* (success) | "No matches" ≠ "couldn't even ask" |
| 9 | 18+ tools on one agent | ≤ 4–5 tools per agent; distribute the rest across subagents | Tool-selection accuracy collapses past ~5 tools |
| 10 | Vague tool descriptions ("get data") | Concrete: input shapes, examples, units, time zones, edge cases | The model picks the wrong tool when descriptions are ambiguous |

## Domain 3 — Claude Code

| # | ❌ Anti-Pattern | ✅ Correct | Why |
|---|---|---|---|
| 11 | Team rules in user-scope `~/.claude/CLAUDE.md` | Project-scope `.claude/CLAUDE.md`, version-controlled | User-scope is personal preferences; teammates don't inherit |
| 12 | One-off slash command for something invoked from many contexts | Skill: `SKILL.md` with `context: fork` + scoped `allowed-tools` | Commands run in the main session and pollute context |

## Domain 4 — Prompt Engineering & Structured Output

| # | ❌ Anti-Pattern | ✅ Correct | Why |
|---|---|---|---|
| 13 | "Write a good summary" | Explicit measurable criteria (≤120 words, includes X/Y/Z, no opinions) | The model can't satisfy a goal it can't measure |
| 14 | Self-reported confidence score as the *sole* escalation trigger | Structured criteria + programmatic policy/field checks | Confidence is poorly calibrated; rules are deterministic |
| 15 | Same-session self-review (generator reviews own work) | Separate sessions: fresh context, no confirmation bias | Same context retains the generator's reasoning |
| 16 | All-optional schema — structure isn't really enforced | Mark required fields `required`; enums + `"other"` escape hatch | An all-optional JSON schema enforces nothing |

## Domain 5 — Context Management & Reliability

| # | ❌ Anti-Pattern | ✅ Correct | Why |
|---|---|---|---|
| 17 | Progressive summarization of critical facts (case facts, customer details) | Keep critical blocks **verbatim**; summarize periphery only. Position critical data top/bottom (lost-in-the-middle) | Summarization silently drops the specifics you'll later need |
| 18 | Sentiment-based escalation ("angry customer → human") | Escalate on **task complexity** and **policy gaps**, never sentiment | Sentiment is noise; complexity/policy gaps are signal |

---

## Speed Drill

> 30 seconds per row. Read the left column, say the right column out loud, flip.

| Trigger phrase in a question | Reflex answer |
|---|---|
| "...keep looping until output says 'done'…" | `stop_reason` (#1) |
| "...cap iterations at 5 to stop the loop…" | Natural termination, cap is safety net (#2) |
| "...add 'never approve > $X' to the system prompt…" | PostToolUse hook (#3) |
| "...subagents return narrative summaries…" | Structured results (#4) |
| "...each agent calls any other agent…" | Hub-and-spoke (#5) |
| "...one prompt does plan + implement + review…" | Decompose into stages (#6) |
| "...return 'Operation failed'…" | Structured error fields (#7) |
| "...lookup miss returns empty array…" | Distinguish access failure (#8) |
| "...one agent owns 18 tools…" | ≤ 4-5 tools / distribute (#9) |
| "...tool description 'gets some data'…" | Concrete description (#10) |
| "...put team rules in `~/.claude/CLAUDE.md`…" | Project scope `.claude/CLAUDE.md` (#11) |
| "...slash command runs in main session…" | Skill with `context: fork` (#12) |
| "...prompt says 'write a good summary'…" | Explicit criteria (#13) |
| "...escalate if model's self-confidence < X…" | Structured rule check (#14) |
| "...generator reviews its own output…" | Separate sessions (#15) |
| "...all fields optional in schema…" | Required + enum + `other` (#16) |
| "...summarize case facts after 10 turns…" | Verbatim block (#17) |
| "...escalate when customer sounds angry…" | Complexity/policy gaps (#18) |

## Capstone cross-reference

| Anti-pattern | Where you implemented the fix |
|---|---|
| 1, 2 | C2 [`agent.py`](../09-capstones/c2-support-agent/src/agent.py) (`stop_reason` loop) |
| 3 | C2 [`capabilities.py`](../09-capstones/c2-support-agent/src/capabilities.py) (`post_tool_use_hook`) |
| 4 | C5 [`subagent.py`](../09-capstones/c5-research-system/src/subagent.py) (structured `SubagentReport`) |
| 5 | C5 [`lead.py`](../09-capstones/c5-research-system/src/lead.py) (hub-and-spoke) |
| 6 | C3 [`workflow.py`](../09-capstones/c3-codegen-workflow/src/workflow.py) (planner/implementer/reviewer/tester) |
| 7, 8 | C5 [`tools.py`](../09-capstones/c5-research-system/src/tools.py); C2 [`tools.py`](../09-capstones/c2-support-agent/src/tools.py) |
| 9 | C6 [`router.py`](../09-capstones/c6-dev-productivity/src/router.py) (≤5 tools per subagent) |
| 10 | C6 [`tools_catalog.py`](../09-capstones/c6-dev-productivity/src/tools_catalog.py) (≥80-char descriptions) |
| 11 | C3 [`.claude/CLAUDE.md`](../09-capstones/c3-codegen-workflow/.claude/CLAUDE.md) |
| 12 | C3 [`prompts/skill_pattern_v1.md`](../09-capstones/c3-codegen-workflow/prompts/skill_pattern_v1.md) |
| 13 | C3 [`prompts/reviewer_v1.md`](../09-capstones/c3-codegen-workflow/prompts/reviewer_v1.md) |
| 14 | C5 [`conflicts.py`](../09-capstones/c5-research-system/src/conflicts.py) (deterministic resolution) |
| 15 | C4 [`pipeline.py`](../09-capstones/c4-cicd-review/src/pipeline.py) (separate review session) |
| 16 | C1 [`schema.py`](../09-capstones/c1-structured-extraction/src/schema.py) (required + `other` enum) |
| 17 | C2 [`agent.py`](../09-capstones/c2-support-agent/src/agent.py) (`CaseFacts` block) |
| 18 | C2 [`capabilities.py`](../09-capstones/c2-support-agent/src/capabilities.py) (rule-based escalation) |
