"""Mock Exam 2 — the Anti-Pattern-Emphasis mock.

Every question pivots on one of the 18 canonical anti-patterns documented in
``01-meta/anti-patterns.md``.  Distractors are designed to look defensible to
a candidate who skimmed the docs; the explanation names the anti-pattern each
wrong option maps to.
"""

from __future__ import annotations

from schema import Domain, Question


MOCK: list[Question] = [
    # ====================================================================== #
    # Domain 1 — Agentic Architecture & Orchestration (13 questions)
    # APs: 1×3, 2×2, 3×3, 4×2, 5×2, 6×1
    # ====================================================================== #

    Question(
        id="m2-d1-q01",
        domain=Domain.AGENTIC,
        stem=(
            "You are building the agent loop for a customer-support bot. The loop "
            "alternates between calling Claude and executing the tools Claude requested. "
            "You need a deterministic way to decide when to break out of the loop and "
            "return the final answer to the user. Which signal should the orchestrator "
            "branch on?"
        ),
        options={
            "A": "Scan the assistant text for phrases like 'I'm done' or 'final answer'.",
            "B": "Ask Claude in the system prompt to set a `final: true` JSON field when finished.",
            "C": "Run the loop for a fixed 10 iterations and return whatever Claude produced last.",
            "D": "Check `response.stop_reason`: keep looping while it is `tool_use`, exit on `end_turn`.",
        },
        correct="D",
        explanation=(
            "`stop_reason` is the contractual signal from the API. A=AP1 (NL parsing of stop). "
            "B=AP3 (prompt-based rule for a control-flow decision that must be deterministic). "
            "C=AP2 (iteration cap as primary stop)."
        ),
        scenario=1,
        anti_pattern_ref=1,
    ),

    Question(
        id="m2-d1-q02",
        domain=Domain.AGENTIC,
        stem=(
            "Your colleague's agent occasionally exits early on long tasks. Reviewing the "
            "code, you find the loop terminates when the assistant text contains the word "
            "'complete'. What is the canonical fix?"
        ),
        options={
            "A": "Add more synonyms ('done', 'finished', 'ready') to the keyword check.",
            "B": "Force Claude with `tool_choice: any` so it always calls a tool.",
            "C": "Replace the keyword check with a branch on `stop_reason == 'end_turn'`.",
            "D": "Increase the iteration cap so the loop has more chances to converge.",
        },
        correct="C",
        explanation=(
            "Only `stop_reason` is deterministic. A and B are AP1 variants (still parsing NL or "
            "papering over it). D=AP2 — caps mask the bug instead of fixing it."
        ),
        anti_pattern_ref=1,
    ),

    Question(
        id="m2-d1-q03",
        domain=Domain.AGENTIC,
        stem=(
            "A multi-step research agent sometimes stops mid-investigation. Logs show the "
            "coordinator decided 'Claude said it was done' based on the assistant message. "
            "Which design change addresses the root cause?"
        ),
        options={
            "A": "Add a regex that requires both 'done' and a citation list to be present.",
            "B": "Wrap the coordinator in a retry that re-asks 'are you really done?'.",
            "C": "Replace the coordinator with a single mega-prompt to avoid the loop entirely.",
            "D": "Drive the loop off `stop_reason`; only exit on `end_turn`, continue on `tool_use`.",
        },
        correct="D",
        explanation=(
            "AP1 fix is to read `stop_reason`. A is AP1 (still NL parsing). B is AP3 (prompt-based "
            "control flow). C is AP6 (monolithic prompt for a multi-step task)."
        ),
        scenario=3,
        anti_pattern_ref=1,
    ),

    Question(
        id="m2-d1-q04",
        domain=Domain.AGENTIC,
        stem=(
            "How should an iteration cap be used in a production agent loop?"
        ),
        options={
            "A": "As the primary stopping mechanism — typically 8–10 iterations.",
            "B": "As a runaway safety net (e.g., 25) on top of `stop_reason`-driven termination.",
            "C": "Set it equal to the number of tools so each tool gets exactly one chance.",
            "D": "Skip it; if the loop runs forever, the API timeout will catch it.",
        },
        correct="B",
        explanation=(
            "Caps are a safety net, not the design. A=AP2 (caps as primary stop, causes premature "
            "termination). C is arbitrary and unrelated to convergence. D is unsafe — runaway loops "
            "burn tokens before any timeout fires."
        ),
        anti_pattern_ref=2,
    ),

    Question(
        id="m2-d1-q05",
        domain=Domain.AGENTIC,
        stem=(
            "A code-generation agent is failing on tasks that legitimately need 12+ tool "
            "calls, while shorter tasks succeed. The loop is capped at 8 iterations. What "
            "is the most likely diagnosis?"
        ),
        options={
            "A": "Claude is hallucinating tool calls — tighten the system prompt.",
            "B": "The tool schemas are too permissive — narrow the parameter types.",
            "C": "AP2: the iteration cap is acting as the stopping mechanism and truncating long tasks.",
            "D": "Context-window exhaustion — switch to a model with a smaller window.",
        },
        correct="C",
        explanation=(
            "Classic AP2. A blames the model without evidence. B may help latency but doesn't "
            "explain length-correlated failures. D is backwards — smaller windows make this worse."
        ),
        scenario=2,
        anti_pattern_ref=2,
    ),

    Question(
        id="m2-d1-q06",
        domain=Domain.AGENTIC,
        stem=(
            "A refunds agent must never issue a refund greater than $500 without manager "
            "approval. Which enforcement mechanism is correct?"
        ),
        options={
            "A": "Add 'never refund more than $500' three times in bold in the system prompt.",
            "B": "Few-shot the agent with examples of denied $501 refunds.",
            "C": "Add a `PostToolUse` hook that intercepts `issue_refund` calls and blocks amount > 500.",
            "D": "Ask Claude to self-check by emitting `confidence_high: true` before refunding.",
        },
        correct="C",
        explanation=(
            "AP3 fix: programmatic hooks for critical business rules. A and B are AP3 (prompt-based "
            "enforcement is probabilistic and jailbreak-bypassable). D=AP14 (self-confidence as "
            "trigger)."
        ),
        scenario=1,
        anti_pattern_ref=3,
    ),

    Question(
        id="m2-d1-q07",
        domain=Domain.AGENTIC,
        stem=(
            "An agent handles PHI and must redact SSNs before any external tool call. The "
            "lead engineer wants to 'just put it in the prompt'. What's the best response?"
        ),
        options={
            "A": "Agree — prompts are easier to update than code, so iterate on wording.",
            "B": "Raise the temperature so the model is more cautious about sensitive data.",
            "C": "Add a self-review step where Claude re-reads its own output for SSNs.",
            "D": "Use a `PreToolUse` hook that scans tool-call arguments for SSN patterns and blocks them.",
        },
        correct="D",
        explanation=(
            "AP3: critical rules belong in hooks, not prompts. A is the anti-pattern itself. "
            "B misunderstands temperature — higher temp is less deterministic, not more cautious. "
            "C=AP15 (same-session self-review)."
        ),
        anti_pattern_ref=3,
    ),

    Question(
        id="m2-d1-q08",
        domain=Domain.AGENTIC,
        stem=(
            "Your security review flags that 'never delete production tables' is enforced "
            "only via the system prompt. Which mitigation is canonical?"
        ),
        options={
            "A": "Append the rule to every user turn so the model can't forget it.",
            "B": "Lower temperature to 0 so the model is deterministic about the rule.",
            "C": "Add three more emphatic restatements in CAPS to the system prompt.",
            "D": "Move enforcement to a `PreToolUse` hook that rejects `DROP TABLE` against prod targets.",
        },
        correct="D",
        explanation=(
            "AP3: hooks > prompts for invariants. A, B, and C are all AP3 variants — wishful "
            "prompt-stacking that any jailbreak can defeat."
        ),
        anti_pattern_ref=3,
    ),

    Question(
        id="m2-d1-q09",
        domain=Domain.AGENTIC,
        stem=(
            "A hub-and-spoke research system has a coordinator and three subagents "
            "(web-search, doc-reader, summarizer). The coordinator currently reads each "
            "subagent's free-text answer to decide what to do next. What is the canonical "
            "improvement?"
        ),
        options={
            "A": "Have subagents return structured JSON with explicit `status`, `result`, and `error` fields.",
            "B": "Train the coordinator on a corpus of subagent outputs to improve NL parsing.",
            "C": "Add a regex layer that extracts the 'answer' line from each subagent reply.",
            "D": "Let subagents call each other directly so the coordinator can be removed.",
        },
        correct="A",
        explanation=(
            "AP4: coordinator should consume structured results, not parse NL. B and C are AP4 "
            "variants (still NL parsing). D=AP5 (flat multi-agent destroys context isolation)."
        ),
        scenario=3,
        anti_pattern_ref=4,
    ),

    Question(
        id="m2-d1-q10",
        domain=Domain.AGENTIC,
        stem=(
            "A subagent occasionally writes 'I couldn't find anything' instead of returning "
            "an error. The coordinator mistakes this for an empty-but-successful result. "
            "What is the right fix?"
        ),
        options={
            "A": "Tell the coordinator to treat any negative phrasing as an error.",
            "B": "Define a subagent return schema with `status: success|error|empty` and a typed `error` block.",
            "C": "Have the coordinator re-prompt the subagent: 'are you sure?'.",
            "D": "Increase the subagent's iteration cap so it tries harder before responding.",
        },
        correct="B",
        explanation=(
            "AP4: structured results with explicit status. A=AP4 (still NL parsing). C=AP1/AP3 "
            "(prompt-based control). D=AP2 (cap is unrelated)."
        ),
        anti_pattern_ref=4,
    ),

    Question(
        id="m2-d1-q11",
        domain=Domain.AGENTIC,
        stem=(
            "You inherit a system where five agents call each other peer-to-peer based on "
            "who has the relevant tool. Context bleeds between agents and debugging is "
            "painful. What architecture should you migrate to?"
        ),
        options={
            "A": "Keep the flat topology but add detailed inter-agent logging.",
            "B": "Merge all five into one big agent with all the tools attached.",
            "C": "Hub-and-spoke: one coordinator orchestrates four isolated, single-purpose subagents.",
            "D": "Let each agent maintain its own copy of the shared context for safety.",
        },
        correct="C",
        explanation=(
            "AP6 trap framing: distractor B is the monolithic-prompt fix (merge 5 agents into "
            "one mega-agent with all tools) — AP6 + AP9 stacked. The correct answer C is the "
            "AP5 hub-and-spoke fix. A keeps the flat anti-pattern. D causes context drift."
        ),
        scenario=3,
        anti_pattern_ref=6,
    ),

    Question(
        id="m2-d1-q12",
        domain=Domain.AGENTIC,
        stem=(
            "Why is hub-and-spoke preferred over flat multi-agent for most enterprise "
            "Claude systems?"
        ),
        options={
            "A": "It uses fewer tokens per request because subagents are smaller.",
            "B": "It enforces context isolation between subagents and a single, auditable control point.",
            "C": "It guarantees parallelism — subagents always run concurrently.",
            "D": "It removes the need to track `stop_reason` because the coordinator decides.",
        },
        correct="B",
        explanation=(
            "AP5 rationale: isolation + single control plane. A is incidental, not the primary "
            "reason. C is false — concurrency is optional. D conflates AP1 with topology."
        ),
        anti_pattern_ref=5,
    ),

    Question(
        id="m2-d1-q13",
        domain=Domain.AGENTIC,
        stem=(
            "A new hire writes a 4,000-token system prompt that tries to do extraction, "
            "summarization, classification, and translation in one call. Output quality "
            "is poor on every dimension. What is the recommended refactor?"
        ),
        options={
            "A": "Lower the temperature and re-test — the prompt is fine.",
            "B": "Wrap the same prompt in a retry loop until output passes validation.",
            "C": "Switch to a larger model so it can handle the complexity in one call.",
            "D": "Decompose into a prompt chain (extract → classify → summarize → translate), each step focused.",
        },
        correct="D",
        explanation=(
            "AP6: decompose monolithic prompts. A treats a structural problem cosmetically. "
            "B wastes tokens on a malformed design. C is a more-compute-fixes-everything fallacy."
        ),
        anti_pattern_ref=6,
    ),

    # ====================================================================== #
    # Domain 2 — Tool Design & MCP (10 questions)
    # APs: 7×3, 8×3, 9×3, 10×1
    # ====================================================================== #

    Question(
        id="m2-d2-q01",
        domain=Domain.TOOLS_MCP,
        stem=(
            "A `lookup_order` tool currently returns `'Operation failed'` on any failure. "
            "Claude often retries identically and burns tokens, or gives up when a retry "
            "would have worked. What structure should the tool's error responses adopt?"
        ),
        options={
            "A": "Return `{isError: true, errorCategory, isRetryable, message}` so Claude can branch deterministically.",
            "B": "Return the same string but log details to a server-side dashboard for humans.",
            "C": "Return a friendlier message like 'Sorry, something went wrong, please try again.'",
            "D": "Return an empty list `[]` so Claude treats it as 'no orders found'.",
        },
        correct="A",
        explanation=(
            "AP7: structured error envelope. B leaves Claude blind. C is still AP7 (generic). "
            "D=AP8 (silent empty masquerading as success)."
        ),
        anti_pattern_ref=7,
    ),

    Question(
        id="m2-d2-q02",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Which of the following error payloads gives Claude the strongest signal to "
            "decide between retry, escalate, or fail-fast?"
        ),
        options={
            "A": "`{error: 'rate_limit'}` with no additional fields.",
            "B": "`{message: 'Failed'}` and HTTP 500.",
            "C": "`{isError: true, errorCategory: 'rate_limit', isRetryable: true, retryAfterSeconds: 30, message: '...'}`.",
            "D": "An HTTP 200 with `result: null`.",
        },
        correct="C",
        explanation=(
            "AP7 canonical fix: category + retryability + actionable hint. A is too thin to drive "
            "behavior. B is AP7. D=AP8 (silent failure)."
        ),
        anti_pattern_ref=7,
    ),

    Question(
        id="m2-d2-q03",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Your `search_kb` tool returns `'Operation failed'` for both auth failures "
            "and transient 5xx errors. Why is this a problem for an agent?"
        ),
        options={
            "A": "Claude cannot distinguish a retryable transient failure from a fatal config failure, so it picks the wrong recovery action.",
            "B": "It isn't — Claude can re-read the prompt to figure out what happened.",
            "C": "Latency is higher because the string is longer than a JSON object.",
            "D": "It violates the MCP spec's required field ordering.",
        },
        correct="A",
        explanation=(
            "AP7 in plain terms: missing structure → wrong recovery. B is wishful thinking. C is "
            "false. D is fabricated."
        ),
        anti_pattern_ref=7,
    ),

    Question(
        id="m2-d2-q04",
        domain=Domain.TOOLS_MCP,
        stem=(
            "An MCP server's `search_customers` returns `[]` whenever the upstream CRM is "
            "unreachable. The agent quietly tells users 'no customers match'. What is the "
            "correct behavior?"
        ),
        options={
            "A": "Keep the `[]` return — the agent's NL response is already polite.",
            "B": "Log the upstream error server-side and still return `[]` to keep the contract simple.",
            "C": "Return `null` to signal 'unknown'.",
            "D": "Return `{isError: true, errorCategory: 'upstream_unavailable', isRetryable: true}` rather than masquerading as an empty success.",
        },
        correct="D",
        explanation=(
            "AP8 says distinguish access failure from genuinely empty results: D surfaces the "
            "failure with a structured envelope Claude can branch on. A and B are AP8 itself. "
            "C (`null`) is still ambiguous and not the canonical structured envelope."
        ),
        anti_pattern_ref=8,
    ),

    Question(
        id="m2-d2-q05",
        domain=Domain.TOOLS_MCP,
        stem=(
            "A `list_invoices` tool returns an empty list both when the customer has zero "
            "invoices AND when the database connection drops. Which fix correctly addresses "
            "AP8?"
        ),
        options={
            "A": "Return `[]` on success-with-zero-rows, and `{isError: true, errorCategory: 'db_unavailable', isRetryable: true}` on access failure.",
            "B": "Return `[]` always, but log the DB outage to a metrics endpoint.",
            "C": "Throw an exception that crashes the tool process so the agent retries.",
            "D": "Add a comment in the tool description saying 'empty list may mean error'.",
        },
        correct="A",
        explanation=(
            "AP8: distinguish access failure from empty success. B is the anti-pattern. C is "
            "operationally hostile. D=AP10 (description hand-waving instead of behavior)."
        ),
        anti_pattern_ref=8,
    ),

    Question(
        id="m2-d2-q06",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Which scenario most clearly illustrates the 'silent empty result' anti-pattern?"
        ),
        options={
            "A": "A tool returns an empty array when the user truly has no orders.",
            "B": "A tool returns an empty array when the auth token expired, indistinguishable from 'no orders'.",
            "C": "A tool returns a structured error with `isRetryable: true` on a 503.",
            "D": "A tool returns `{count: 0, customers: []}` with metadata about the query.",
        },
        correct="B",
        explanation=(
            "AP8 is precisely B: an access failure indistinguishable from a legitimate empty "
            "result. A is correct behavior. C is the AP7 fix. D is structured and unambiguous."
        ),
        anti_pattern_ref=8,
    ),

    Question(
        id="m2-d2-q07",
        domain=Domain.TOOLS_MCP,
        stem=(
            "A single agent has 22 tools attached covering CRM, billing, email, calendar, "
            "and analytics. Tool-selection accuracy on evals is below 60 %. What is the "
            "recommended structural change?"
        ),
        options={
            "A": "Keep all 22 tools — Claude can reason about any combination.",
            "B": "Split into subagents (CRM-agent, billing-agent, etc.), each holding 4–5 scoped tools, orchestrated by a coordinator.",
            "C": "Reorder the tool list alphabetically so Claude picks more consistently.",
            "D": "Raise temperature so Claude explores more tool combinations.",
        },
        correct="B",
        explanation=(
            "AP9: 4–5 tools per agent; scope via hub-and-spoke. A is the anti-pattern. C is "
            "cargo-cult. D worsens selection variance."
        ),
        scenario=1,
        anti_pattern_ref=9,
    ),

    Question(
        id="m2-d2-q08",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Why does attaching 18+ tools to a single agent degrade reliability?"
        ),
        options={
            "A": "Token cost scales linearly and exceeds the context window.",
            "B": "Tool-selection accuracy degrades as the model must disambiguate among many overlapping schemas.",
            "C": "The MCP protocol enforces a hard limit of 10 tools per session.",
            "D": "Claude refuses to call tools when more than 12 are present.",
        },
        correct="B",
        explanation=(
            "AP10 rationale: many tools with overlapping/vague descriptions force the model "
            "to disambiguate schemas at call time and selection accuracy drops. A is real but "
            "secondary (and is the AP9 framing). C and D are fabricated limits."
        ),
        anti_pattern_ref=10,
    ),

    Question(
        id="m2-d2-q09",
        domain=Domain.TOOLS_MCP,
        stem=(
            "You are designing a research system with web-search, fetch-url, summarize, "
            "and cite tools. A product manager suggests bundling all four onto every "
            "subagent 'for flexibility'. How do you push back?"
        ),
        options={
            "A": "Agree — flexibility outweighs the 4–5-tool guideline.",
            "B": "Bundle them but raise the temperature to encourage exploration.",
            "C": "Scope tools per subagent role: searcher gets search+fetch; summarizer gets summarize+cite. This preserves AP9's selection-accuracy guidance.",
            "D": "Bundle them and rely on a long system prompt to tell each subagent which tools to use.",
        },
        correct="C",
        explanation=(
            "AP9 fix: scope tools by role rather than bundling. A is AP9 itself. B is cargo-cult "
            "and irrelevant to selection accuracy. D=AP3 (prompt enforcing structural separation "
            "that should be enforced by tool scoping)."
        ),
        scenario=3,
        anti_pattern_ref=9,
    ),

    Question(
        id="m2-d2-q10",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Which tool description gives Claude the best chance of picking the right tool "
            "and calling it correctly?"
        ),
        options={
            "A": "'get_data: gets data.'",
            "B": "'lookup_order: retrieves order info.'",
            "C": "'lookup_order(order_id: str ISO-format, region: enum[US,EU,APAC]) → returns order with status, total in cents, currency code; raises `not_found` if order_id absent in region.'",
            "D": "'lookup_order: get order, see API docs.'",
        },
        correct="C",
        explanation=(
            "AP10 fix: input formats, units, edge cases, errors. A, B, D are all AP10 — vague "
            "descriptions force Claude to guess parameter shapes and failure modes."
        ),
        anti_pattern_ref=10,
    ),

    # ====================================================================== #
    # Domain 3 — Claude Code (10 questions)
    # APs: 11×3, 12×2, 15×2 + 3 non-AP (-p, batch, plan mode)
    # ====================================================================== #

    Question(
        id="m2-d3-q01",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "Your team agrees that all PRs must include a CHANGELOG entry. You add this "
            "rule to your `~/.claude/CLAUDE.md`. A teammate clones the repo and Claude "
            "Code never enforces the rule for them. What's the canonical fix?"
        ),
        options={
            "A": "Ask every teammate to paste the rule into their user-scope `CLAUDE.md`.",
            "B": "Put a one-line reminder in the README.",
            "C": "Move the rule into the project-scope `CLAUDE.md` checked into the repo so all teammates inherit it.",
            "D": "Add the rule to a slash command teammates must remember to invoke.",
        },
        correct="C",
        explanation=(
            "AP11: team rules belong in project-scope `CLAUDE.md`, user scope is for personal "
            "prefs. A is the anti-pattern. B is unenforced. D=AP12 (slash command for something "
            "that should be ambient)."
        ),
        scenario=4,
        anti_pattern_ref=11,
    ),

    Question(
        id="m2-d3-q02",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "Which `CLAUDE.md` scope is appropriate for the rule 'this project uses "
            "pnpm, not npm'?"
        ),
        options={
            "A": "User scope (`~/.claude/CLAUDE.md`) so the developer never forgets.",
            "B": "Project scope (committed `CLAUDE.md`) so every teammate's Claude inherits it.",
            "C": "A one-off slash command `/use-pnpm` invoked at the start of each session.",
            "D": "An environment variable read by a shell hook.",
        },
        correct="B",
        explanation=(
            "AP11: project-level facts go in project-scope `CLAUDE.md`. A is the anti-pattern. "
            "C=AP12. D is over-engineered and not the canonical location."
        ),
        anti_pattern_ref=11,
    ),

    Question(
        id="m2-d3-q03",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "A new engineer says 'Claude keeps suggesting our old testing framework even "
            "though we migrated to vitest'. Where is the migration policy most likely "
            "missing?"
        ),
        options={
            "A": "The user-scope `CLAUDE.md` — each dev must update theirs.",
            "B": "A slash command — there should be a `/use-vitest`.",
            "C": "The system prompt of every chat session.",
            "D": "The project-scope `CLAUDE.md` checked into the repo, which would propagate to all teammates.",
        },
        correct="D",
        explanation=(
            "AP11: team conventions go in project-scope `CLAUDE.md`. A is the anti-pattern. "
            "C is brittle. B=AP12."
        ),
        scenario=4,
        anti_pattern_ref=11,
    ),

    Question(
        id="m2-d3-q04",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "You have a code-review workflow used by every team member from many contexts "
            "(PR reviews, refactor sessions, audit runs). Currently it lives as a slash "
            "command in one user's config. What is the canonical packaging?"
        ),
        options={
            "A": "Keep it as a slash command; ask every teammate to copy the file.",
            "B": "Inline the workflow steps into the project `CLAUDE.md`.",
            "C": "Package it as a Skill (`SKILL.md` with `context: fork` and scoped `allowed-tools`) in the repo.",
            "D": "Turn it into a CI job and tell Claude to call the CI.",
        },
        correct="C",
        explanation=(
            "AP12: reusable, multi-context workflows are Skills. A is the anti-pattern. B "
            "bloats CLAUDE.md and gives no tool scoping. D unrelated."
        ),
        scenario=5,
        anti_pattern_ref=12,
    ),

    Question(
        id="m2-d3-q05",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "When should you choose a Skill over a slash command in Claude Code?"
        ),
        options={
            "A": "When the workflow is invoked from many contexts, needs tool scoping (`allowed-tools`), and should run in a forked context.",
            "B": "When the workflow is a single keystroke shortcut used by one developer in one repo.",
            "C": "When the workflow is so short it fits in a `CLAUDE.md` bullet.",
            "D": "When you want the workflow to run inside the main session's context.",
        },
        correct="A",
        explanation=(
            "AP12 fix: Skills for reusable, scoped, fork-context workflows. B is the slash-command "
            "use case. C makes it a doc, not automation. D defeats the purpose of `context: fork`."
        ),
        anti_pattern_ref=12,
    ),

    Question(
        id="m2-d3-q06",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "Your team has Claude generate code and then asks the same session to 'review "
            "your own code for bugs'. Reviews miss obvious issues. What is the canonical "
            "fix?"
        ),
        options={
            "A": "Run the review in a separate session (or subagent) with no access to the generation reasoning.",
            "B": "Increase the temperature for the review pass so it sees more possibilities.",
            "C": "Make the review prompt longer and more emphatic.",
            "D": "Ask the model to rate its own confidence and only escalate when low.",
        },
        correct="A",
        explanation=(
            "AP15: same-session self-review is biased by the generator's reasoning. B doesn't "
            "address bias. C is AP3-flavored prompt-stacking. D=AP14 (self-confidence as trigger)."
        ),
        scenario=5,
        anti_pattern_ref=15,
    ),

    Question(
        id="m2-d3-q07",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "Why is same-session self-review unreliable as a quality gate?"
        ),
        options={
            "A": "The model's KV-cache is corrupted by long sessions.",
            "B": "Claude refuses to critique its own output by default.",
            "C": "The API enforces a 1-review-per-session limit.",
            "D": "The reviewer shares the generator's reasoning context, anchoring it to the same assumptions and blind spots.",
        },
        correct="D",
        explanation=(
            "AP15 rationale: reasoning-context bias. A is unrelated. B is false — Claude will "
            "critique itself, that's exactly the problem. C is fabricated."
        ),
        anti_pattern_ref=15,
    ),

    Question(
        id="m2-d3-q08",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "You want to run Claude Code non-interactively from a CI job to lint commit "
            "messages. Which invocation is appropriate?"
        ),
        options={
            "A": "Run `claude` interactively under `expect` and pipe answers.",
            "B": "Open the IDE in headless mode and screen-scrape the output.",
            "C": "Use `claude -p \"...\"` (headless / print mode) and read stdout in CI.",
            "D": "Spawn a long-lived session and use a slash command via SSH.",
        },
        correct="C",
        explanation=(
            "`-p` is the supported headless mode for scripting. A, B, and D are brittle "
            "workarounds that fight the tool instead of using its built-in CI affordance."
        ),
        scenario=5,
    ),

    Question(
        id="m2-d3-q09",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "You need to process 10,000 documents through Claude tonight; latency per "
            "document doesn't matter, but cost does. Which API feature is most relevant?"
        ),
        options={
            "A": "Streaming responses to overlap network IO with model compute.",
            "B": "The Message Batches API, which offers ~50 % discount for asynchronous batch workloads with up to 24 h SLA.",
            "C": "Switching to a flagship model so each call is faster.",
            "D": "Tool use with `tool_choice: any` to force parallel tool calls.",
        },
        correct="B",
        explanation=(
            "Batches API is the canonical cost-optimization for large, latency-tolerant jobs. "
            "A doesn't reduce cost. C usually increases cost. D is unrelated."
        ),
        scenario=6,
    ),

    Question(
        id="m2-d3-q10",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "In Claude Code, you want to see and approve the plan before any file is "
            "written. Which feature is designed for this?"
        ),
        options={
            "A": "Plan Mode — Claude proposes a step-by-step plan and pauses for approval before executing.",
            "B": "Raising temperature to 0 so the plan never changes.",
            "C": "Adding `read_only: true` to every tool.",
            "D": "Running with `--dry-run` and grepping the logs.",
        },
        correct="A",
        explanation=(
            "Plan Mode exists exactly for this human-in-the-loop checkpoint. B doesn't gate "
            "execution. C is half-measure tool scoping. D isn't the canonical affordance."
        ),
        scenario=2,
    ),

    # ====================================================================== #
    # Domain 4 — Prompt Engineering & Structured Output (10 questions)
    # APs: 13×3, 14×3, 16×3 + 1 non-AP (XML tags)
    # ====================================================================== #

    Question(
        id="m2-d4-q01",
        domain=Domain.PROMPTING,
        stem=(
            "Your team's summarization prompt says 'write a good summary of the article'. "
            "Quality varies wildly. What is the canonical fix?"
        ),
        options={
            "A": "Increase max_tokens so the model has more room to be thorough.",
            "B": "Lower temperature to 0 and call it deterministic.",
            "C": "Replace 'good' with explicit, measurable criteria: '≤ 120 words, include cause/effect, no opinions, third person'.",
            "D": "Add three more positive adjectives — 'concise, accurate, engaging'.",
        },
        correct="C",
        explanation=(
            "AP13: vague → explicit measurable criteria. A scales the symptom. B doesn't define "
            "'good'. D is more AP13 (still vague)."
        ),
        anti_pattern_ref=13,
    ),

    Question(
        id="m2-d4-q02",
        domain=Domain.PROMPTING,
        stem=(
            "Which instruction best fixes the AP13 'write a high-quality response' problem?"
        ),
        options={
            "A": "'Respond in 80–120 words, cite at least two of the provided sources by id, use neutral tone, no first person.'",
            "B": "'Write the best possible response.'",
            "C": "'Be helpful, harmless, and honest.'",
            "D": "'Use your judgment to produce a great answer.'",
        },
        correct="A",
        explanation=(
            "AP13 fix: measurable bars. B, C, D are all AP13 variants — adjectives without "
            "verifiable criteria."
        ),
        anti_pattern_ref=13,
    ),

    Question(
        id="m2-d4-q03",
        domain=Domain.PROMPTING,
        stem=(
            "A classification prompt says 'pick a reasonable category'. Inter-rater "
            "agreement against humans is 41 %. What change moves the needle most?"
        ),
        options={
            "A": "Lower the temperature.",
            "B": "Ask Claude to return its self-confidence and only accept high-confidence labels.",
            "C": "Add 'be reasonable and accurate' twice in the system prompt.",
            "D": "Define an explicit, closed enum of categories plus a single-sentence definition for each, with one positive and one negative example.",
        },
        correct="D",
        explanation=(
            "AP13 fix: explicit closed enum + per-category definitions + examples. A is cosmetic "
            "and doesn't define 'reasonable'. B=AP14 (self-confidence as trigger). C is more AP13."
        ),
        scenario=6,
        anti_pattern_ref=13,
    ),

    Question(
        id="m2-d4-q04",
        domain=Domain.PROMPTING,
        stem=(
            "A reviewer agent escalates to a human only when Claude self-reports "
            "`confidence < 0.7`. Auditors find many wrong outputs were sent with "
            "`confidence: 0.95`. What's the canonical replacement?"
        ),
        options={
            "A": "Calibrate the model with a 'be honest about confidence' instruction.",
            "B": "Lower the threshold to 0.9.",
            "C": "Raise temperature so confidence varies more.",
            "D": "Replace self-confidence with structured triggers: schema-validation failures, policy-table lookups, out-of-distribution detectors.",
        },
        correct="D",
        explanation=(
            "AP14: self-reported confidence is not calibrated. A and B treat the symptom. C is "
            "unrelated to calibration."
        ),
        scenario=6,
        anti_pattern_ref=14,
    ),

    Question(
        id="m2-d4-q05",
        domain=Domain.PROMPTING,
        stem=(
            "Why is 'escalate when the model reports low confidence' an unreliable "
            "production gate?"
        ),
        options={
            "A": "Models are not well-calibrated; self-reported confidence does not correlate reliably with correctness, so high-confidence wrong answers slip through.",
            "B": "Confidence scores cost extra tokens.",
            "C": "The API doesn't allow returning floats.",
            "D": "Confidence always equals 1.0 by default.",
        },
        correct="A",
        explanation=(
            "AP14: calibration gap. B, C, D are factually wrong or trivial concerns."
        ),
        anti_pattern_ref=14,
    ),

    Question(
        id="m2-d4-q06",
        domain=Domain.PROMPTING,
        stem=(
            "You need a triage agent to route hard cases to humans. Which set of "
            "triggers is most robust?"
        ),
        options={
            "A": "Model self-reports `escalate: true` whenever it 'feels unsure'.",
            "B": "Schema-validation failure on the extraction output, OR no policy row matches the case, OR explicit cross-jurisdiction flag.",
            "C": "Always escalate on the third response if the user hasn't said 'thanks'.",
            "D": "Escalate whenever the response exceeds 500 tokens.",
        },
        correct="B",
        explanation=(
            "AP14 fix: structured, programmatic triggers. A is the anti-pattern. C and D are "
            "arbitrary heuristics unrelated to actual case complexity."
        ),
        scenario=1,
        anti_pattern_ref=14,
    ),

    Question(
        id="m2-d4-q07",
        domain=Domain.PROMPTING,
        stem=(
            "An extraction agent uses a JSON schema where every field is optional and "
            "free-text. Downstream systems crash on missing fields. What is the canonical "
            "redesign?"
        ),
        options={
            "A": "Keep all fields optional but add a final 'please fill everything' instruction.",
            "B": "Use enums where the value space is closed, mark genuinely required fields `required`, and provide an `'other'` enum value as the escape hatch.",
            "C": "Switch to YAML, which is more forgiving.",
            "D": "Have the model self-verify it filled all fields before returning.",
        },
        correct="B",
        explanation=(
            "AP16 fix: required + enum + `'other'` escape hatch. A is the anti-pattern. C swaps "
            "syntax not semantics. D=AP14/AP15-ish self-review."
        ),
        scenario=6,
        anti_pattern_ref=16,
    ),

    Question(
        id="m2-d4-q08",
        domain=Domain.PROMPTING,
        stem=(
            "Which JSON schema design best balances 'force structure' with 'don't make the "
            "model lie when the value is genuinely unknown'?"
        ),
        options={
            "A": "All fields optional; trust the model.",
            "B": "All fields required and free-text; trust the model.",
            "C": "Required fields with closed enums plus an `'unknown'` or `'other'` value, and an optional `notes` field for context.",
            "D": "Required fields with no enum and no escape hatch.",
        },
        correct="C",
        explanation=(
            "AP16 fix in detail. A is the anti-pattern. B forces structure but invites "
            "hallucinated values. D causes models to fabricate when ground truth is missing."
        ),
        anti_pattern_ref=16,
    ),

    Question(
        id="m2-d4-q09",
        domain=Domain.PROMPTING,
        stem=(
            "A clinical-data extractor returns valid JSON 100 % of the time but downstream "
            "validation rejects 40 % of records as 'nonsense'. Investigation shows every "
            "field is `string` and optional. What's the AP16 lens here?"
        ),
        options={
            "A": "The schema enforces syntax but not semantics — required fields and enums would force the model to choose from valid values or use `'other'`, exposing genuine gaps.",
            "B": "The model is fine; downstream validation is too strict.",
            "C": "Switch to free-text output; JSON is the problem.",
            "D": "Ask the model to score its own correctness and filter on score.",
        },
        correct="A",
        explanation=(
            "AP16: all-optional schemas don't enforce structure. B misattributes the bug. C "
            "abandons structure entirely. D=AP14 (self-confidence)."
        ),
        scenario=6,
        anti_pattern_ref=16,
    ),

    Question(
        id="m2-d4-q10",
        domain=Domain.PROMPTING,
        stem=(
            "Claude is mixing up which block in your prompt is the user's question and "
            "which is the source document. What is the recommended structuring technique?"
        ),
        options={
            "A": "Wrap each block in semantic XML tags (e.g. `<document>...</document>`, `<question>...</question>`) so the model can reliably reference each.",
            "B": "Concatenate everything with `---` separators and hope for the best.",
            "C": "Put the source after the question in a single paragraph.",
            "D": "Move all instructions to the user turn and leave the system prompt empty.",
        },
        correct="A",
        explanation=(
            "XML tagging is Anthropic's documented structuring convention for delimited blocks "
            "in long prompts. B/C/D are weaker alternatives that erode boundary clarity."
        ),
    ),

    # ====================================================================== #
    # Domain 5 — Context Management & Reliability (7 questions)
    # APs: 17×3, 18×3 + 1 non-AP (prompt caching)
    # ====================================================================== #

    Question(
        id="m2-d5-q01",
        domain=Domain.CONTEXT,
        stem=(
            "A legal-assistant agent runs out of context on long matters. The current "
            "design summarizes 'case facts' (parties, dates, statutes) into a one-paragraph "
            "synopsis and discards the originals. Outputs become subtly wrong over time. "
            "What is the canonical fix?"
        ),
        options={
            "A": "Make the summary shorter so more fits in context.",
            "B": "Summarize more aggressively, then ask Claude to reconstruct details when needed.",
            "C": "Increase temperature so the model fills gaps creatively.",
            "D": "Keep critical case facts verbatim; summarize only periphery (e.g., procedural chitchat). Use position-aware ordering — crucial facts at top or bottom of context.",
        },
        correct="D",
        explanation=(
            "AP17: never summarize critical facts; preserve verbatim + position-aware ordering "
            "to mitigate lost-in-the-middle. A and B deepen the anti-pattern. C invites hallucination."
        ),
        anti_pattern_ref=17,
    ),

    Question(
        id="m2-d5-q02",
        domain=Domain.CONTEXT,
        stem=(
            "Why does 'progressive summarization of critical facts' degrade reliability "
            "over a long conversation?"
        ),
        options={
            "A": "Each summarization pass lossy-compresses load-bearing details; errors compound and the model can no longer reason against the actual facts.",
            "B": "Summaries always exceed the context window.",
            "C": "Claude refuses to answer when summaries are present.",
            "D": "Tool calls become slower after summaries.",
        },
        correct="A",
        explanation=(
            "AP17 rationale: lossy compression of load-bearing data compounds. B is false. "
            "C is false. D is irrelevant."
        ),
        anti_pattern_ref=17,
    ),

    Question(
        id="m2-d5-q03",
        domain=Domain.CONTEXT,
        stem=(
            "Given the 'lost in the middle' effect, where should you place the user's "
            "critical case-fact block in a long prompt?"
        ),
        options={
            "A": "In the exact middle so it's surrounded by supporting context.",
            "B": "Distributed evenly throughout the prompt as inline citations.",
            "C": "At the top of the prompt and/or near the end, immediately before the question — i.e., position-aware ordering.",
            "D": "Summarized into a 200-token paragraph and placed anywhere.",
        },
        correct="C",
        explanation=(
            "AP17 / lost-in-the-middle: head and tail positions get the most attention. A is "
            "the worst place. B fragments load-bearing data. D is AP17 itself."
        ),
        scenario=3,
        anti_pattern_ref=17,
    ),

    Question(
        id="m2-d5-q04",
        domain=Domain.CONTEXT,
        stem=(
            "A support-bot escalates to a human 'whenever the customer sounds angry'. "
            "Auditors find calm but legally complex requests are NOT escalated, while "
            "frustrated 'where's my package?' chats ARE. What is the canonical fix?"
        ),
        options={
            "A": "Train a stronger sentiment classifier.",
            "B": "Escalate based on task complexity (policy-table miss, multi-jurisdiction, ambiguous identity) and policy gaps — not sentiment.",
            "C": "Lower the escalation threshold so more cases reach humans.",
            "D": "Add 'be empathetic' to the system prompt and reduce escalations.",
        },
        correct="B",
        explanation=(
            "AP18: sentiment is the wrong signal; complexity/policy-gap is right. A doubles "
            "down on the anti-pattern. C is a blunt instrument. D ignores the routing problem."
        ),
        scenario=1,
        anti_pattern_ref=18,
    ),

    Question(
        id="m2-d5-q05",
        domain=Domain.CONTEXT,
        stem=(
            "Which signal is the LEAST reliable basis for human escalation?"
        ),
        options={
            "A": "Schema-validation failure on the extracted case facts.",
            "B": "No matching row in the policy table for the customer's jurisdiction.",
            "C": "Customer-sentiment score derived from message tone.",
            "D": "Explicit policy flag like 'requires legal review'.",
        },
        correct="C",
        explanation=(
            "AP18: sentiment is decoupled from actual case difficulty. A, B, D are structured, "
            "policy-grounded triggers that correlate with cases humans should handle."
        ),
        anti_pattern_ref=18,
    ),

    Question(
        id="m2-d5-q06",
        domain=Domain.CONTEXT,
        stem=(
            "Your team proposes 'if the customer uses profanity, route to a manager'. "
            "How should you respond as the architect?"
        ),
        options={
            "A": "Approve — profanity is a clear signal of dissatisfaction.",
            "B": "Approve but raise the threshold to two profanities.",
            "C": "Lower temperature on the routing model so it triggers less.",
            "D": "Push back: AP18. Profanity correlates weakly with case complexity; route on policy gaps and unresolvable structured triggers instead.",
        },
        correct="D",
        explanation=(
            "AP18 in conversational form. A and B accept the anti-pattern. C is unrelated to "
            "the routing criteria question."
        ),
        scenario=1,
        anti_pattern_ref=18,
    ),

    Question(
        id="m2-d5-q07",
        domain=Domain.CONTEXT,
        stem=(
            "You re-send a 30k-token style guide as the system prompt on thousands of "
            "API calls per hour. Cost is your bottleneck. What is the most relevant "
            "Anthropic API feature?"
        ),
        options={
            "A": "Streaming responses.",
            "B": "Prompt caching: mark the large, stable prefix as cacheable so subsequent calls within the cache TTL pay a fraction of the input cost.",
            "C": "Increasing `max_tokens` so fewer round-trips are needed.",
            "D": "Switching to a smaller model and re-sending the same prefix.",
        },
        correct="B",
        explanation=(
            "Prompt caching is purpose-built for large stable prefixes. A doesn't reduce cost. "
            "C is unrelated. D may help cost but ignores the targeted feature."
        ),
    ),
]
