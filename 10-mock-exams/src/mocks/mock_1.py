"""Mock Exam 1 — Survey.

Broadest coverage of the curriculum.  Every canonical anti-pattern (1..18)
and every scenario (1..6) is referenced at least once.  Distractors here are
the gentlest of the three mocks: a candidate who has actually studied the
material should recognise them, but they remain plausible to a skimmer.
"""

from __future__ import annotations

from schema import Domain, Question


MOCK: list[Question] = [
    # ===================================================================== #
    # Domain 1 — Agentic Architecture & Orchestration (13)
    # ===================================================================== #
    Question(
        id="m1-d1-q01",
        domain=Domain.AGENTIC,
        stem=(
            "Your support agent loop calls Claude in a while-loop, appending each "
            "assistant turn to the conversation and dispatching any tool calls. A "
            "teammate proposes terminating the loop when the assistant text contains "
            "the phrase 'Is there anything else I can help with?'. The product "
            "manager wants deterministic behaviour for the upcoming compliance "
            "review. Which loop-termination strategy should you ship?"
        ),
        options={
            "A": "Regex-match the trailing assistant text against a curated list of closing phrases.",
            "B": "Terminate when the response's `stop_reason` equals `end_turn`; continue while it equals `tool_use`.",
            "C": "Always run exactly 10 iterations to keep latency predictable.",
            "D": "Ask Claude in the system prompt to emit a literal '<<END>>' sentinel and grep for it.",
        },
        correct="B",
        explanation=(
            "B is correct: `stop_reason` is a contractual, deterministic signal "
            "(`tool_use` continues the loop; `end_turn` stops it). A is the "
            "canonical natural-language-parsing anti-pattern — phrasings drift "
            "across model versions and prompts, so the loop becomes flaky in "
            "production."
        ),
        scenario=1,
        anti_pattern_ref=1,
    ),
    Question(
        id="m1-d1-q02",
        domain=Domain.AGENTIC,
        stem=(
            "A new engineer caps every agent loop at 5 iterations because 'long "
            "runs scare ops'. After release, customers report the agent giving up "
            "mid-investigation on multi-tool research tasks. Leadership asks for "
            "your recommendation on iteration limits for the research workflow."
        ),
        options={
            "A": "Let the loop terminate naturally on `stop_reason=end_turn`; keep a generous cap (e.g. 25) only as a runaway safety net.",
            "B": "Lower the cap to 3 and add an apology template when it triggers.",
            "C": "Remove the cap entirely; trust the model to stop on its own.",
            "D": "Cap at 5 but retry the whole task three times on truncation.",
        },
        correct="A",
        explanation=(
            "A is correct: a small cap as primary termination logic causes "
            "premature exits on legitimate long work; the safety net should be "
            "high and rarely triggered. B doubles down on the anti-pattern, C is "
            "unsafe, and D wastes tokens repeating work the cap just killed."
        ),
        scenario=3,
        anti_pattern_ref=2,
    ),
    Question(
        id="m1-d1-q03",
        domain=Domain.AGENTIC,
        stem=(
            "The support agent issues refunds via an `issue_refund` tool. Finance "
            "mandates a hard cap of $500 per refund, no exceptions. The current "
            "implementation puts 'never refund more than $500' in the system "
            "prompt. A jailbreak post on social media demonstrates bypassing it. "
            "How should the cap be enforced going forward?"
        ),
        options={
            "A": "Lengthen the system prompt with stronger language and forbidden examples.",
            "B": "Move the rule into a few-shot example set of refund decisions.",
            "C": "Enforce the cap in a `PostToolUse` hook that intercepts `issue_refund` and rejects calls over $500.",
            "D": "Add a second Claude call that audits the first one's refund amount.",
        },
        correct="C",
        explanation=(
            "C is correct: hooks are deterministic and unbypassable by prompt "
            "wording. A is the classic prompt-based-enforcement anti-pattern — "
            "probabilistic and jailbreakable. B and D are still probabilistic LLM "
            "checks that share the same failure mode."
        ),
        scenario=1,
        anti_pattern_ref=3,
    ),
    Question(
        id="m1-d1-q04",
        domain=Domain.AGENTIC,
        stem=(
            "A research coordinator delegates 'find clinical trial outcomes for "
            "drug X' to a subagent. The subagent currently replies in prose: 'I "
            "looked at three trials and most showed improvement.' The coordinator "
            "then asks Claude to extract the structured findings from that prose. "
            "What is the right fix?"
        ),
        options={
            "A": "Add a system prompt to the coordinator instructing it to 'parse the subagent reply carefully'.",
            "B": "Re-run the subagent twice and pick the longer answer.",
            "C": "Switch the coordinator to a larger model so prose parsing is more reliable.",
            "D": "Have the subagent return a structured object with `findings[]`, `sources[]`, `confidence`, and `errors[]`; the coordinator consumes it directly.",
        },
        correct="D",
        explanation=(
            "D is correct: subagents must return structured results so the "
            "coordinator is doing data plumbing, not NLP. A–C all keep the "
            "coordinator-parses-NL anti-pattern (4) and inherit its brittleness, "
            "no matter how much prompt-tuning or model-scaling is layered on top."
        ),
        scenario=3,
        anti_pattern_ref=4,
    ),
    Question(
        id="m1-d1-q05",
        domain=Domain.AGENTIC,
        stem=(
            "Your team is designing a multi-agent system: a planner, a code "
            "generator, a code reviewer, and a test runner. The first draft has "
            "any agent able to invoke any other agent directly. Reviews complain "
            "of context bleed and cycle risk. Which orchestration topology should "
            "you adopt instead?"
        ),
        options={
            "A": "Keep the peer-to-peer mesh but add a 'do not call yourself' rule in each prompt.",
            "B": "A single shared scratchpad that every agent reads and writes.",
            "C": "Hub-and-spoke: a coordinator owns the plan and dispatches to isolated subagents that return structured results.",
            "D": "Daisy-chain: planner → generator → reviewer → test runner, each passing its full transcript forward.",
        },
        correct="C",
        explanation=(
            "C is correct: hub-and-spoke isolates subagent contexts and "
            "centralises control flow, killing cycles. A is the flat-multi-agent "
            "anti-pattern with a band-aid. B reintroduces global context bleed; D "
            "balloons context windows by chaining full transcripts."
        ),
        scenario=2,
        anti_pattern_ref=5,
    ),
    Question(
        id="m1-d1-q06",
        domain=Domain.AGENTIC,
        stem=(
            "A code-review workflow today is one mega-prompt: 'Read the diff, "
            "identify bugs, suggest fixes, write tests, and summarise for the PR.' "
            "Reviewers complain that long diffs cause skipped steps. You decide to "
            "decompose the workflow. Which decomposition is most appropriate for "
            "this fixed, known sequence?"
        ),
        options={
            "A": "Keep the mega-prompt but raise `max_tokens`.",
            "B": "Static prompt chaining: one prompt per step, with the previous step's structured output as input.",
            "C": "Adaptive decomposition where the model decides at runtime which steps to run.",
            "D": "Run the same mega-prompt three times and majority-vote the output.",
        },
        correct="B",
        explanation=(
            "B is correct: when the structure is known and fixed, static prompt "
            "chaining gives each step a focused context and lets you test each "
            "stage. C is overkill for a known pipeline; A and D leave the "
            "monolithic-prompt anti-pattern in place."
        ),
        scenario=5,
        anti_pattern_ref=6,
    ),
    Question(
        id="m1-d1-q07",
        domain=Domain.AGENTIC,
        stem=(
            "The research coordinator passes its entire prior transcript (10k+ "
            "tokens of planning, partial findings, and other subagent outputs) to "
            "every new subagent it spawns. Latency and cost are climbing. What's "
            "the recommended context-isolation pattern?"
        ),
        options={
            "A": "Pass only the specific task description and the inputs that subagent needs; the coordinator retains the global state.",
            "B": "Share the full transcript so subagents can self-coordinate.",
            "C": "Strip every other turn from the transcript before passing it.",
            "D": "Let subagents query the coordinator's memory via a tool call as needed.",
        },
        correct="A",
        explanation=(
            "A is correct: subagents should receive a minimal, task-scoped "
            "context. B is the context-bleed anti-pattern (5) that motivates "
            "hub-and-spoke in the first place. C is ad-hoc lossy compression; D "
            "inverts hub-and-spoke and creates coupling between peers."
        ),
        anti_pattern_ref=5,
    ),
    Question(
        id="m1-d1-q08",
        domain=Domain.AGENTIC,
        stem=(
            "You're choosing between prompt chaining and adaptive (plan-then-fan-"
            "out) decomposition for a new feature: 'given an arbitrary user "
            "research question, gather evidence from N sources and synthesise an "
            "answer.' The number and type of sources varies per question. Which "
            "is the right pattern?"
        ),
        options={
            "A": "Prompt chaining with a fixed 3-stage pipeline.",
            "B": "Adaptive decomposition: a planner emits a structured plan, then the coordinator fans out subagents per planned step.",
            "C": "A single mega-prompt because the model can figure it out.",
            "D": "Daisy-chain the user question through every available tool sequentially.",
        },
        correct="B",
        explanation=(
            "B is correct: adaptive decomposition handles variable structure that "
            "static chains cannot. A forces all queries through the same shape "
            "and degrades on shape-mismatched inputs. C is the monolithic-prompt "
            "anti-pattern; D is wasteful and brittle."
        ),
        anti_pattern_ref=6,
    ),
    Question(
        id="m1-d1-q09",
        domain=Domain.AGENTIC,
        stem=(
            "After a customer-support agent runs for several thousand turns in "
            "staging, ops notices ~2% of conversations exceed 40 iterations. "
            "Investigation shows the agent oscillates between two tools without "
            "making progress. The cap of 50 you set is functioning as designed. "
            "What is the correct interpretation and next step?"
        ),
        options={
            "A": "Raise the cap to 100 and ship.",
            "B": "Lower the cap to 10 so it fails fast.",
            "C": "The cap caught a real loop bug; investigate the oscillation (tool design, hook logic) and keep the cap as a safety net, not a fix.",
            "D": "Remove the cap; the model will eventually converge.",
        },
        correct="C",
        explanation=(
            "C is correct: the iteration cap is a safety net that surfaced a "
            "design defect — fix the underlying loop. A masks the bug; B turns "
            "the cap back into primary termination logic (the anti-pattern); D "
            "is unsafe and ignores the signal entirely."
        ),
        anti_pattern_ref=2,
    ),
    Question(
        id="m1-d1-q10",
        domain=Domain.AGENTIC,
        stem=(
            "The codegen workflow's reviewer subagent currently returns: 'Looks "
            "mostly fine, but I'd double-check the null handling on line 42.' "
            "Downstream automation needs to know whether to block the PR. What "
            "should the subagent return instead?"
        ),
        options={
            "A": "A longer prose review with more detail.",
            "B": "A confidence score appended to the prose ('confidence: 0.8').",
            "C": "Two prose reviews so the coordinator can majority-vote.",
            "D": "A structured verdict object: `{decision: approve|request_changes|block, findings: [...], severities: [...]}`.",
        },
        correct="D",
        explanation=(
            "D is correct: subagents must return structured results so downstream "
            "logic is deterministic. A–C leave the coordinator parsing NL — the "
            "anti-pattern — and self-reported confidence (B) is not a reliable "
            "escalation signal anyway."
        ),
        scenario=5,
        anti_pattern_ref=4,
    ),
    Question(
        id="m1-d1-q11",
        domain=Domain.AGENTIC,
        stem=(
            "Your team debates how to enforce 'never call the `delete_account` "
            "tool when the user_role is `read_only`'. Two proposals: (1) put the "
            "rule in the system prompt with strong wording; (2) implement a "
            "PreToolUse / PostToolUse hook that inspects calls and rejects "
            "violations. Which should ship to production?"
        ),
        options={
            "A": "Proposal 1 — it's faster to iterate on a prompt.",
            "B": "Proposal 2 — hooks enforce the rule deterministically and cannot be jailbroken.",
            "C": "Both, but treat the prompt as the source of truth.",
            "D": "Neither — add a second LLM reviewer to vet calls.",
        },
        correct="B",
        explanation=(
            "B is correct: programmatic hooks are the only deterministic "
            "enforcement point for critical authorisation rules. A is the "
            "prompt-enforcement anti-pattern. C still treats a probabilistic "
            "mechanism as authoritative; D is another LLM, still probabilistic."
        ),
        anti_pattern_ref=3,
    ),
    Question(
        id="m1-d1-q12",
        domain=Domain.AGENTIC,
        stem=(
            "An agent integrates `search_kb`, `create_ticket`, and `issue_refund`. "
            "A logging engineer suggests detecting agent completion by tailing "
            "stdout for the word 'done'. Why is this a poor primary signal even "
            "if it 'works' in dev, and what should the loop check instead?"
        ),
        options={
            "A": "'done' is too short and risks collisions with other tokens — pick a longer sentinel.",
            "B": "stdout buffering on Linux makes the read unreliable; switch to stderr.",
            "C": "It works fine — ship it; logs are a perfectly good control channel.",
            "D": "Natural-language signals are probabilistic and drift; `stop_reason` is contractual and provider-stable, so the loop should branch on `tool_use` vs `end_turn`.",
        },
        correct="D",
        explanation=(
            "D is correct: the principled answer is that loop control belongs to "
            "`stop_reason`, not text matching. A is a surface complaint that "
            "misses the deeper issue; B is unrelated; C endorses the anti-pattern."
        ),
        anti_pattern_ref=1,
    ),
    Question(
        id="m1-d1-q13",
        domain=Domain.AGENTIC,
        stem=(
            "A coordinator spawns subagents A, B, C in parallel. Subagent B fails "
            "with an access-denied error from one of its tools. The current code "
            "swallows the exception and treats B's result as empty. The "
            "coordinator then synthesises a final answer from A and C, unaware "
            "that B never ran. What's the architectural fix?"
        ),
        options={
            "A": "Retry B silently up to 5 times.",
            "B": "Surface B's failure as a structured error in the subagent result so the coordinator can decide whether to retry, escalate, or proceed with a documented gap.",
            "C": "Mark B as 'soft-success' and continue.",
            "D": "Always wait for all three to succeed before synthesising.",
        },
        correct="B",
        explanation=(
            "B is correct: structured error propagation lets the coordinator make "
            "an informed decision. A and C hide failures (the silent-suppression "
            "anti-pattern applied at the orchestration layer); D over-rotates "
            "and kills the workflow on any partial failure."
        ),
        scenario=3,
        anti_pattern_ref=8,
    ),

    # ===================================================================== #
    # Domain 2 — Tool Design & MCP (10)
    # ===================================================================== #
    Question(
        id="m1-d2-q01",
        domain=Domain.TOOLS_MCP,
        stem=(
            "A teammate's `lookup_invoice` tool returns the string 'Operation "
            "failed' on any error — auth, not-found, upstream timeout, malformed "
            "input. Claude either retries blindly or gives up. You're asked to "
            "redesign the error contract. What should errors look like?"
        ),
        options={
            "A": "Return `{isError: true, errorCategory: 'auth'|'not_found'|'upstream_timeout'|'bad_input', isRetryable: bool, message: '...'}`.",
            "B": "Always raise a Python exception so the SDK turns it into a 500.",
            "C": "Return `null` and let the model infer what happened.",
            "D": "Return the same 'Operation failed' string but log details server-side.",
        },
        correct="A",
        explanation=(
            "A is correct: structured errors give the model the categorical and "
            "retryability signal it needs to act. B leaks infra details and "
            "crashes the loop; C and D are the generic/silent-error anti-patterns."
        ),
        anti_pattern_ref=7,
    ),
    Question(
        id="m1-d2-q02",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Your `search_docs` tool currently returns `[]` whether the search "
            "service is unreachable or the query genuinely matched zero docs. The "
            "agent therefore can't tell whether to retry, escalate, or report 'no "
            "results'. How should the contract be tightened?"
        ),
        options={
            "A": "Always return at least one placeholder doc so the list is never empty.",
            "B": "Return `{isError: false, results: []}` when truly empty; `{isError: true, errorCategory: 'access_failure', isRetryable: true}` when the service failed.",
            "C": "Return `[]` for both, but add a server log so humans can investigate later.",
            "D": "Return a long prose explanation in a single fake doc.",
        },
        correct="B",
        explanation=(
            "B is correct: distinguishing access-failure from genuinely-empty is "
            "a core tool-design principle. C is the silent-suppression anti-"
            "pattern; A and D corrupt the data contract by inventing data."
        ),
        anti_pattern_ref=8,
    ),
    Question(
        id="m1-d2-q03",
        domain=Domain.TOOLS_MCP,
        stem=(
            "A new agent is wired to 18 tools spanning CRM, ticketing, billing, "
            "search, calendars, and admin actions. Selection accuracy on a "
            "held-out eval is 62% and degrades further on long sessions. You're "
            "asked to propose an architecture change. What's the recommended "
            "design?"
        ),
        options={
            "A": "Add a 19th tool that helps the agent pick among the others.",
            "B": "Keep all 18 tools but reorder them alphabetically in the schema.",
            "C": "Split the work across hub-and-spoke subagents, each scoped to 4–5 cohesive tools the coordinator routes to.",
            "D": "Switch to a larger model so tool selection improves.",
        },
        correct="C",
        explanation=(
            "C is correct: tool-selection accuracy degrades with breadth, so "
            "distribute tools across role-scoped subagents (~5 each). A doubles "
            "down on the count problem; B is cosmetic; D is expensive and doesn't "
            "address the root cause."
        ),
        anti_pattern_ref=9,
    ),
    Question(
        id="m1-d2-q04",
        domain=Domain.TOOLS_MCP,
        stem=(
            "A reviewer rejects a PR adding a tool described as 'get_data: "
            "retrieves data from the system'. They want concrete improvements. "
            "Which description best follows tool-design best practice?"
        ),
        options={
            "A": "'get_data: returns data. Returns a list of items.'",
            "B": "'fetch_orders: gets orders. Pass a customer ID.'",
            "C": "'orders_tool: please call when needed.'",
            "D": "'fetch_orders: returns up to 50 orders matching (customer_id, status, since_iso8601). Inputs: customer_id (UUID, required), status (enum: open|closed|cancelled, optional), since_iso8601 (string, UTC, optional). Returns: list of Order. Empty list = no matches; isError=true for access failures. Example: {customer_id: \"...\", status: \"open\"}.'",
        },
        correct="D",
        explanation=(
            "D is correct: it specifies inputs with types and units, output "
            "shape, edge-case behaviour, and an example. A, B, C are all "
            "variants of the vague-description anti-pattern that hurt tool-"
            "selection accuracy."
        ),
        anti_pattern_ref=10,
    ),
    Question(
        id="m1-d2-q05",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Your `.mcp.json` currently embeds an API key as a literal string for "
            "the staging server. Security flags it during review. The key rotates "
            "weekly. What's the correct configuration approach?"
        ),
        options={
            "A": "Move the key to `${MY_API_KEY}` env-var substitution; document the variable in the README and load it from the developer's secret manager.",
            "B": "Keep the key literal but add a `.gitignore` entry for `.mcp.json` so it doesn't get committed.",
            "C": "Base64-encode the key in the file.",
            "D": "Email the key to teammates each Monday.",
        },
        correct="A",
        explanation=(
            "A is correct: env-var substitution via `${VAR}` is the canonical MCP "
            "pattern and survives rotation without edits. B leaves the key on "
            "every developer's disk and ignores the rotation problem; C is "
            "obfuscation, not security; D is unsafe distribution."
        ),
        anti_pattern_ref=7,
    ),
    Question(
        id="m1-d2-q06",
        domain=Domain.TOOLS_MCP,
        stem=(
            "You're refactoring an agent that previously shelled out to `cat`, "
            "`sed`, and `grep -r` via the Bash tool for every file operation. "
            "Claude Code provides Read, Write, Edit, Grep, and Glob built-ins. "
            "When is Bash still the better choice?"
        ),
        options={
            "A": "Always — Bash is more flexible.",
            "B": "Never — built-ins are strictly better.",
            "C": "Use built-ins (Read/Edit/Grep/Glob) for file IO and search; reach for Bash only for genuine shell needs (running build scripts, invoking system binaries, pipelines the built-ins don't model).",
            "D": "Use Bash whenever you need recursive search.",
        },
        correct="C",
        explanation=(
            "C is correct: built-ins give Claude structured, parseable outputs "
            "and avoid shell-escaping bugs; Bash is appropriate for genuinely "
            "shell-shaped work. A and D miss the structured-output advantage; B "
            "is too absolute since builds and process invocation still need a "
            "shell."
        ),
    ),
    Question(
        id="m1-d2-q07",
        domain=Domain.TOOLS_MCP,
        stem=(
            "A teammate uses the Write tool to 'append a function' to a 1200-line "
            "module. The next run shows the module has been silently replaced by "
            "an 80-line file containing only the new function. Why, and what "
            "should they have done?"
        ),
        options={
            "A": "Write doesn't support files over 1000 lines.",
            "B": "Write replaces the ENTIRE file contents; for in-place edits in an existing file use Edit (or read the file, modify, then Write the full new contents).",
            "C": "Write is fine; they likely had a syntax error elsewhere.",
            "D": "Write appends by default but a flag was missing.",
        },
        correct="B",
        explanation=(
            "B is correct: Write is a full-file overwrite — that's the documented "
            "contract. Edit performs targeted in-file changes. A and D are "
            "factually wrong; C misdiagnoses the bug."
        ),
    ),
    Question(
        id="m1-d2-q08",
        domain=Domain.TOOLS_MCP,
        stem=(
            "An ingestion pipeline must classify each incoming document by calling "
            "a single `classify_document` tool. Letting the model also chat freely "
            "occasionally yields prose instead of a tool call, breaking the "
            "downstream parser. How should you constrain the request?"
        ),
        options={
            "A": "Lower temperature to 0 and hope for the best.",
            "B": "Append 'PLEASE USE THE TOOL' in caps to the user prompt.",
            "C": "Provide three tools and let the model pick.",
            "D": "Set `tool_choice` to force the specific tool (`{type: \"tool\", name: \"classify_document\"}`) so the model must emit that tool call.",
        },
        correct="D",
        explanation=(
            "D is correct: when exactly one tool is valid, force it via "
            "`tool_choice`. A reduces variance but doesn't eliminate prose "
            "responses; B is prompt-shouting; C introduces selection error you "
            "don't need."
        ),
    ),
    Question(
        id="m1-d2-q09",
        domain=Domain.TOOLS_MCP,
        stem=(
            "Two MCP servers your team uses ship config in `.mcp.json`. One "
            "developer's `.mcp.json` lives only on her laptop; nobody else can "
            "reproduce her agent setup. What's the right hygiene?"
        ),
        options={
            "A": "Keep `.mcp.json` per-laptop; reproducibility is overrated.",
            "B": "Encrypt the file and check in the encrypted blob.",
            "C": "Email the file when teammates ask.",
            "D": "Commit `.mcp.json` to the repo (with `${ENV_VAR}` substitution for secrets), so the toolchain is reproducible and reviewable.",
        },
        correct="D",
        explanation=(
            "D is correct: `.mcp.json` should be version-controlled, with secrets "
            "pulled from env vars at load time. A breaks reproducibility; B and "
            "C are ad-hoc workarounds that don't scale and create their own key-"
            "management problems."
        ),
        anti_pattern_ref=10,
    ),
    Question(
        id="m1-d2-q10",
        domain=Domain.TOOLS_MCP,
        stem=(
            "You're consolidating five small tools (`get_user`, `get_user_email`, "
            "`get_user_name`, `get_user_role`, `get_user_phone`) into one. What's "
            "the right shape and what does this teach about tool-count budgeting?"
        ),
        options={
            "A": "A single `get_user(user_id, fields: enum[])` tool that returns the requested fields; this also keeps total tool count near the 4–5/agent budget.",
            "B": "Keep them all — fine-grained tools are easier to describe.",
            "C": "Replace with one `query_anything` tool that takes a natural-language prompt.",
            "D": "Merge them into a Bash command that calls each in turn.",
        },
        correct="A",
        explanation=(
            "A is correct: a parameterised tool plus a field enum collapses five "
            "into one without losing precision, and respects the tool-count "
            "budget. B inflates count; C is too vague; D is a shell hack that "
            "loses structure."
        ),
        anti_pattern_ref=9,
    ),

    # ===================================================================== #
    # Domain 3 — Claude Code (10)
    # ===================================================================== #
    Question(
        id="m1-d3-q01",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "A new hire writes the team's code-style conventions into "
            "`~/.claude/CLAUDE.md` on her laptop. A week later a teammate asks "
            "why Claude ignores those conventions on his machine. Where should "
            "shared, team-wide rules live?"
        ),
        options={
            "A": "Project-scope `.claude/CLAUDE.md` checked into the repo, so every clone inherits the rules.",
            "B": "User-scope `~/.claude/CLAUDE.md` on each teammate's laptop, copy-pasted.",
            "C": "A pinned Slack message reminding folks of the rules.",
            "D": "The CI system's environment variables.",
        },
        correct="A",
        explanation=(
            "A is correct: project-scope `CLAUDE.md` is the canonical channel "
            "for team rules. B is the user-scope anti-pattern — drifts "
            "immediately. C and D are out-of-band; Claude never reads them."
        ),
        scenario=4,
        anti_pattern_ref=11,
    ),
    Question(
        id="m1-d3-q02",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "Your repo has a `/release-notes` slash command that fifteen "
            "developers use weekly across many different projects. They all "
            "manually copy it between repos when it changes. You want one source "
            "of truth and per-invocation context isolation. What's the right "
            "Claude Code primitive?"
        ),
        options={
            "A": "A slash command — it's purpose-built for this.",
            "B": "A custom CLAUDE.md per repo, copy-pasted.",
            "C": "A Bash alias in each developer's shell profile.",
            "D": "A skill (`SKILL.md` with `context: fork` and scoped `allowed-tools`), versioned in a shared location.",
        },
        correct="D",
        explanation=(
            "D is correct: skills are the reusable, sharable primitive with "
            "explicit context isolation and tool scoping. A is the slash-command-"
            "everywhere anti-pattern; B is the same copy-paste problem; C "
            "bypasses Claude Code entirely."
        ),
        scenario=4,
        anti_pattern_ref=12,
    ),
    Question(
        id="m1-d3-q03",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "A refactor touches 23 files across three packages and changes a "
            "public interface. A teammate suggests just letting Claude execute "
            "changes interactively. What mode should be used and why?"
        ),
        options={
            "A": "Direct execution — fastest path to a green build.",
            "B": "Plan mode first: Claude proposes the full change set, the engineer reviews and edits, then execution proceeds; reserved for multi-file architectural changes.",
            "C": "TDD mode: write all 23 file tests first, then have Claude implement.",
            "D": "Skip Claude and do it manually.",
        },
        correct="B",
        explanation=(
            "B is correct: plan mode is designed for exactly this — surface the "
            "blast radius before any edits land. A is fine for one-line fixes "
            "but risky for cross-package changes. C confuses TDD with planning; "
            "D is valid but not what was asked."
        ),
    ),
    Question(
        id="m1-d3-q04",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "You're wiring Claude Code into a nightly GitHub Action that triages "
            "newly-opened issues, tags them, and posts a summary. The job must "
            "run unattended and emit machine-readable output the next step can "
            "parse. Which invocation is correct?"
        ),
        options={
            "A": "Open the interactive REPL and pipe its scrollback to a file.",
            "B": "`claude code` with no flags; trust the default formatting.",
            "C": "`claude -p \"...\" --output-format json` so the run is non-interactive and produces parseable JSON.",
            "D": "Use a screen-scraping bot to drive the GUI.",
        },
        correct="C",
        explanation=(
            "C is correct: `-p` puts Claude Code in non-interactive print mode "
            "and `--output-format json` gives the downstream step a structured "
            "payload. A is fragile; B will hang waiting for a TTY; D is absurd."
        ),
        scenario=5,
    ),
    Question(
        id="m1-d3-q05",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "A nightly audit job runs Claude over ~2000 PRs from the past 24 "
            "hours. It is not latency-sensitive. The team is overspending on "
            "synchronous calls. Which mechanism is the right fit?"
        ),
        options={
            "A": "The Message Batches API (≈50% cost saving, up to 24-hour SLA).",
            "B": "Keep synchronous calls but lower temperature.",
            "C": "Run the audit at 9am instead of 2am to reduce 'priority' on the API.",
            "D": "Switch the audit to a smaller model and call it good.",
        },
        correct="A",
        explanation=(
            "A is correct: batches are designed for exactly this — large, "
            "tolerant-of-latency workloads at ~50% off. B doesn't change the "
            "price; C is folklore; D may degrade quality unnecessarily before "
            "the cost lever has even been pulled."
        ),
    ),
    Question(
        id="m1-d3-q06",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "A code-generation workflow uses one Claude session: it writes the "
            "code AND asks the same session to self-review the diff. The self-"
            "reviews almost always approve. Why is this a red flag, and what's "
            "the fix?"
        ),
        options={
            "A": "Self-review is fine; raise the temperature so the reviewer 'tries harder'.",
            "B": "Same-session self-review carries the generator's reasoning context and biases approval; run the reviewer in a separate session with only the diff and the rubric.",
            "C": "Add the phrase 'be very critical' to the system prompt.",
            "D": "Trust the model — Claude is good at self-correction.",
        },
        correct="B",
        explanation=(
            "B is correct: separate generator/reviewer sessions break reasoning "
            "contamination. A and C are prompt-band-aids over the structural "
            "flaw. D ignores the documented same-session self-review anti-pattern."
        ),
        scenario=2,
        anti_pattern_ref=15,
    ),
    Question(
        id="m1-d3-q07",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "You're adopting TDD with Claude Code on a new feature. Which "
            "iteration order best fits the documented workflow?"
        ),
        options={
            "A": "Write code, then write tests, then check coverage.",
            "B": "Generate 100 tests up front; implement against all of them in one shot.",
            "C": "Skip tests; rely on Claude's pattern-matching to avoid regressions.",
            "D": "Have Claude write a failing test that pins the spec, implement just enough code to pass, run the suite, then refine — repeating per slice of behaviour.",
        },
        correct="D",
        explanation=(
            "D is correct: the canonical Claude-Code TDD loop is failing-test → "
            "minimal implementation → run → refine, slice by slice. A is test-"
            "after; B balloons context and stalls feedback; C abandons TDD."
        ),
    ),
    Question(
        id="m1-d3-q08",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "A teammate built a `/refactor-component` slash command. It works "
            "well in his project but breaks in others because it assumes folder "
            "structure and lints. The team wants it reusable across repos with "
            "isolated context and explicit tool allowlists. What should they "
            "migrate it to?"
        ),
        options={
            "A": "Leave it as a slash command and document the assumptions.",
            "B": "A Bash script in `/usr/local/bin`.",
            "C": "A skill (`SKILL.md` with `context: fork`, `allowed-tools: [Read, Edit, Grep, Glob]`) parameterised on the project's layout.",
            "D": "A README section telling teammates 'be careful'.",
        },
        correct="C",
        explanation=(
            "C is correct: skills give you the cross-project reuse, context "
            "isolation, and tool scoping a slash command lacks. A and D leave "
            "the anti-pattern in place; B bypasses Claude Code entirely."
        ),
        scenario=4,
        anti_pattern_ref=12,
    ),
    Question(
        id="m1-d3-q09",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "Your `.claude/CLAUDE.md` is creeping past 5000 lines as every team "
            "appends their own preferences. Claude Code's responses are getting "
            "less focused. What's the recommended hygiene?"
        ),
        options={
            "A": "Move team-specific or transient rules into skills / project-scoped sub-docs; keep CLAUDE.md tight, high-signal, and at the project root.",
            "B": "Add 'IGNORE LINES 1000-4000 UNLESS RELEVANT' to the top.",
            "C": "Delete the file and start over.",
            "D": "Move all rules to `~/.claude/CLAUDE.md` instead.",
        },
        correct="A",
        explanation=(
            "A is correct: split team rules into skills and keep the root "
            "CLAUDE.md focused. D is the user-scope anti-pattern (rules don't "
            "propagate to other teammates). B is magical thinking; C loses "
            "institutional knowledge."
        ),
        anti_pattern_ref=11,
    ),
    Question(
        id="m1-d3-q10",
        domain=Domain.CLAUDE_CODE,
        stem=(
            "A developer-productivity dashboard tracks 'how often Claude Code "
            "responses match a teammate's coding style'. After a year, style "
            "compliance is good but architectural quality has drifted. The "
            "metrics team wants advice."
        ),
        options={
            "A": "Add a 'be more architectural' line to CLAUDE.md.",
            "B": "Add architectural-quality metrics (separation of concerns, dependency direction, test-pyramid health) alongside style, and review them per-project; style alone is a vanity metric.",
            "C": "Stop measuring; it's adding overhead.",
            "D": "Switch to a larger model.",
        },
        correct="B",
        explanation=(
            "B is correct: balanced metrics beat a single proxy. A is prompt-"
            "band-aid; C abandons observability; D throws money at a measurement "
            "problem rather than fixing the measurement."
        ),
        scenario=4,
    ),

    # ===================================================================== #
    # Domain 4 — Prompt Engineering & Structured Output (10)
    # ===================================================================== #
    Question(
        id="m1-d4-q01",
        domain=Domain.PROMPTING,
        stem=(
            "An extraction pipeline says 'tool_use guarantees we get well-formed "
            "JSON for the invoice fields, so we can skip validation'. In "
            "production, two weeks later, a downstream service crashes on "
            "`total_amount: -42.00` for what should be a positive invoice total. "
            "What does this teach about tool-use guarantees?"
        ),
        options={
            "A": "Tool_use guarantees nothing; switch to free-form JSON in the response.",
            "B": "Tool_use guarantees STRUCTURE (the keys, types, enums on the wire) but not SEMANTICS (business rules); validate business invariants like 'amount > 0' separately.",
            "C": "The model needs more examples in the prompt.",
            "D": "Use a larger model so negatives never happen.",
        },
        correct="B",
        explanation=(
            "B is correct: structure ≠ semantics. A throws away the guarantee "
            "you do get. C and D conflate prompt tuning and model scaling with "
            "validation, which must be a post-hoc deterministic check."
        ),
        scenario=6,
    ),
    Question(
        id="m1-d4-q02",
        domain=Domain.PROMPTING,
        stem=(
            "Your extractor's validation-retry loop currently retries with 'try "
            "again, your output was invalid'. After 3 retries, ~30% of documents "
            "still fail. How should the retry feedback be redesigned?"
        ),
        options={
            "A": "Pass specific, field-level errors back to the model: 'total_amount must be > 0; you returned -42.00. invoice_date must be ISO-8601; you returned \"yesterday\".'",
            "B": "Increase retry count from 3 to 10.",
            "C": "Switch retries to a different model each time.",
            "D": "Lower temperature on every retry.",
        },
        correct="A",
        explanation=(
            "A is correct: actionable, field-level feedback gives the model "
            "exactly what to fix. B wastes tokens repeating a vague error; C "
            "and D adjust knobs without addressing the missing signal."
        ),
        scenario=6,
    ),
    Question(
        id="m1-d4-q03",
        domain=Domain.PROMPTING,
        stem=(
            "Your PM asks Claude to 'write a good executive summary' of customer "
            "research findings. Outputs vary wildly in length, tone, and "
            "structure. Which rewrite is most effective?"
        ),
        options={
            "A": "Add 'be concise and helpful' to the prompt.",
            "B": "Add 'try harder this time' at the end.",
            "C": "Give explicit, measurable criteria: '≤120 words, bullet form, must include (1) top 3 themes, (2) confidence per theme, (3) recommended next action; no opinions or hedging language.'",
            "D": "Provide no constraints; the model writes better when free.",
        },
        correct="C",
        explanation=(
            "C is correct: measurable criteria collapse the variance and let "
            "you evaluate output deterministically. A and B are the vague-"
            "instructions anti-pattern; D doubles down on the same problem."
        ),
        anti_pattern_ref=13,
    ),
    Question(
        id="m1-d4-q04",
        domain=Domain.PROMPTING,
        stem=(
            "An escalation policy reads: 'if Claude self-reports confidence < "
            "0.7, route to a human.' QA finds escalations are sporadic and "
            "routine tickets sometimes get escalated while high-stakes policy "
            "gaps do not. What's wrong with the design?"
        ),
        options={
            "A": "0.7 is too low; raise to 0.9.",
            "B": "Self-reported confidence is fine; rotate models weekly.",
            "C": "Trust whatever the model emits as the routing key.",
            "D": "Self-reported confidence is not a reliable signal; escalate on structured criteria — task complexity, missing policy coverage, validation-exhausted retries, explicit user request.",
        },
        correct="D",
        explanation=(
            "D is correct: LLM-reported confidence is poorly calibrated; "
            "escalation must be triggered by deterministic, structured criteria. "
            "A tunes a broken signal; B and C embrace the anti-pattern."
        ),
        scenario=1,
        anti_pattern_ref=14,
    ),
    Question(
        id="m1-d4-q05",
        domain=Domain.PROMPTING,
        stem=(
            "Your invoice schema marks every field optional 'in case Claude "
            "can't find one'. Downstream code now branches on every field's "
            "presence and frequently crashes. What's the right schema design?"
        ),
        options={
            "A": "Make all fields required; throw on any missing.",
            "B": "Mark genuinely required fields `required`; use enums where the value space is closed plus an `other` escape hatch; require an explicit `missing_reason` if a required field cannot be filled.",
            "C": "Make everything optional and add `try/except` everywhere.",
            "D": "Let the model omit fields freely.",
        },
        correct="B",
        explanation=(
            "B is correct: schemas that don't enforce structure (the optional-"
            "everywhere anti-pattern) push validation cost downstream. A is "
            "too rigid for real data (no escape hatch); C and D abandon schema "
            "design."
        ),
        scenario=6,
        anti_pattern_ref=16,
    ),
    Question(
        id="m1-d4-q06",
        domain=Domain.PROMPTING,
        stem=(
            "Your classifier handles 'animal species' with an enum of 50 values. "
            "Users occasionally submit photos of toys, plush animals, or cartoons. "
            "The model is forced into one of the 50 and produces garbage. What's "
            "the schema fix?"
        ),
        options={
            "A": "Expand the enum to 500 species.",
            "B": "Make the field free text instead.",
            "C": "Keep the enum but increase temperature so it 'thinks creatively'.",
            "D": "Keep the enum and add an `other` value plus an `other_notes` string for the model to describe the situation.",
        },
        correct="D",
        explanation=(
            "D is correct: enum + `other` escape hatch is the canonical pattern. "
            "A is unbounded growth; B loses structure; C tries to fix a schema "
            "problem with sampling."
        ),
        anti_pattern_ref=16,
    ),
    Question(
        id="m1-d4-q07",
        domain=Domain.PROMPTING,
        stem=(
            "Your team wants to ship a few-shot classifier for support-ticket "
            "intent. They include 20 examples covering the most common intent. "
            "Production accuracy on rare intents and edge cases is poor. What "
            "should change about the few-shot examples?"
        ),
        options={
            "A": "Keep 2–4 well-chosen examples that include explicit edge cases (ambiguous, multi-intent, out-of-scope) rather than 20 examples of the easy majority class.",
            "B": "Add 200 more examples of the common intent.",
            "C": "Remove all examples — the model can figure it out.",
            "D": "Use chain-of-thought instead of examples.",
        },
        correct="A",
        explanation=(
            "A is correct: 2–4 carefully chosen examples that include edge "
            "cases outperform many examples of the easy case. B compounds the "
            "bias; C abandons few-shot; D solves a different problem."
        ),
    ),
    Question(
        id="m1-d4-q08",
        domain=Domain.PROMPTING,
        stem=(
            "A reviewer subagent is supposed to flag bugs in generated code. It "
            "runs in the same session as the generator and approves nearly "
            "everything. Independent of any prompt tweak, what's the structural "
            "fix?"
        ),
        options={
            "A": "Add more rules to the reviewer prompt.",
            "B": "Lower the reviewer's temperature.",
            "C": "Run the reviewer in a fresh session with only the diff and an explicit rubric; do not share the generator's reasoning context.",
            "D": "Use a smaller model for the reviewer to 'avoid agreement bias'.",
        },
        correct="C",
        explanation=(
            "C is correct: separating sessions removes reasoning contamination "
            "that biases approval. A and B are prompt/sampling band-aids; D is "
            "folklore and likely degrades review quality."
        ),
        anti_pattern_ref=15,
    ),
    Question(
        id="m1-d4-q09",
        domain=Domain.PROMPTING,
        stem=(
            "A multi-pass review pipeline performs three structured passes "
            "(style, security, performance). Each pass returns JSON. A reviewer "
            "suggests letting each pass write prose 'so reviewers see "
            "reasoning'. What's the architectural concern?"
        ),
        options={
            "A": "Prose is fine; rendered Markdown reads nicely.",
            "B": "Prose is preferable so the model can be more flexible.",
            "C": "It depends on the model size.",
            "D": "Prose breaks the contract: downstream aggregation, gating logic, and metrics need each pass to return enforced JSON (findings[], severity, location); render prose explanations from the structured payload, don't replace it.",
        },
        correct="D",
        explanation=(
            "D is correct: structured JSON enables deterministic gating and "
            "metrics. A and B trade rigour for cosmetics; C is a dodge — the "
            "architectural answer is independent of model size."
        ),
        scenario=5,
        anti_pattern_ref=16,
    ),
    Question(
        id="m1-d4-q10",
        domain=Domain.PROMPTING,
        stem=(
            "You're authoring evaluation criteria for a summarisation prompt. "
            "Which set is most useful to the team?"
        ),
        options={
            "A": "'Summaries should be good.'",
            "B": "(1) ≤120 words; (2) covers the 3 named sections of the input; (3) preserves all numeric figures verbatim; (4) no first-person; (5) returns `{summary, missing_sections[]}` JSON.",
            "C": "'Summaries should sound professional.'",
            "D": "'Summaries should make the reader happy.'",
        },
        correct="B",
        explanation=(
            "B is correct: each criterion is measurable and machine-checkable, "
            "so you can build a deterministic eval and a retry loop around it. "
            "A, C, D are all variants of the vague-instructions anti-pattern."
        ),
        anti_pattern_ref=13,
    ),

    # ===================================================================== #
    # Domain 5 — Context Management & Reliability (7)
    # ===================================================================== #
    Question(
        id="m1-d5-q01",
        domain=Domain.CONTEXT,
        stem=(
            "A support agent handles long, multi-turn cases. The architect "
            "proposes 'summarise the case every 10 turns to save tokens, "
            "including the customer's account number, order IDs, and refund "
            "thresholds.' Two weeks in, refunds are issued for the wrong orders. "
            "What was the design error?"
        ),
        options={
            "A": "Critical case facts (account number, order IDs, refund thresholds) must remain verbatim in an immutable block at the top of context; only summarise peripheral history.",
            "B": "Summarise more aggressively to free more tokens.",
            "C": "Drop the case facts entirely; Claude can ask again.",
            "D": "Trust the summariser; raise temperature on the summariser to capture nuance.",
        },
        correct="A",
        explanation=(
            "A is correct: progressive summarisation of case-critical specifics "
            "is the documented anti-pattern. B doubles down; C is unsafe; D "
            "worsens the fidelity of the very thing you can't afford to lose."
        ),
        scenario=1,
        anti_pattern_ref=17,
    ),
    Question(
        id="m1-d5-q02",
        domain=Domain.CONTEXT,
        stem=(
            "A long-context research workflow places the user's actual research "
            "question in the middle of a 60k-token document bundle. Answers are "
            "frequently off-topic. The team has heard of 'lost in the middle'. "
            "What positional discipline should they adopt?"
        ),
        options={
            "A": "Centre the question in the prompt — it's most balanced.",
            "B": "Put the research question and key constraints at the top OR bottom of the prompt; place bulk reference material in the middle where positional attention is weakest.",
            "C": "Repeat the question 10 times throughout the prompt.",
            "D": "Shuffle the document order randomly each run.",
        },
        correct="B",
        explanation=(
            "B is correct: exploit position-aware attention by placing crucial "
            "data top or bottom. A doubles down on the lost-in-the-middle anti-"
            "pattern; C wastes tokens and introduces inconsistency; D is chaos."
        ),
        scenario=3,
        anti_pattern_ref=17,
    ),
    Question(
        id="m1-d5-q03",
        domain=Domain.CONTEXT,
        stem=(
            "Your escalation policy currently routes to a human if 'the customer "
            "uses ALL CAPS or profanity'. After rollout, complex policy-gap "
            "cases are missed and routine venting eats human time. What's the "
            "correct escalation design?"
        ),
        options={
            "A": "Keep sentiment-based routing but add more keywords.",
            "B": "Detect ALL CAPS more reliably.",
            "C": "Lower the sentiment threshold.",
            "D": "Escalate on task complexity, missing policy coverage, validation-exhausted retries, or explicit user request; treat sentiment as at most a deprioritisation hint, not the trigger.",
        },
        correct="D",
        explanation=(
            "D is correct: sentiment is a poor escalation signal. A, B, C "
            "double down on the sentiment-based-escalation anti-pattern and "
            "continue to miss the cases that actually need a human."
        ),
        scenario=1,
        anti_pattern_ref=18,
    ),
    Question(
        id="m1-d5-q04",
        domain=Domain.CONTEXT,
        stem=(
            "Your research system pulls evidence from arXiv, blog posts, and a "
            "trusted internal wiki. Two sources contradict each other on a key "
            "fact. Currently the synthesiser picks 'whichever was returned "
            "last'. What's the deterministic design?"
        ),
        options={
            "A": "Random tiebreak — each gets a fair shake.",
            "B": "Always pick arXiv — it's peer-reviewed.",
            "C": "Attach source + confidence + URL to every claim; resolve conflicts by source confidence, then by canonical URL precedence, then defer to human review if still tied.",
            "D": "Concatenate both claims and let the model average them.",
        },
        correct="C",
        explanation=(
            "C is correct: information-provenance metadata plus a deterministic "
            "conflict-resolution policy gives auditable, reproducible answers. "
            "A is non-deterministic; B is a hardcoded heuristic that fails on "
            "preprints; D fabricates."
        ),
        scenario=3,
    ),
    Question(
        id="m1-d5-q05",
        domain=Domain.CONTEXT,
        stem=(
            "A coordinator dispatches three subagents in parallel. One returns a "
            "structured error with `errorCategory: 'policy_gap'`. Currently the "
            "coordinator logs and ignores it. What's the right reliability "
            "pattern?"
        ),
        options={
            "A": "Retry the failed subagent 5 times.",
            "B": "Propagate the `policy_gap` error up: pause the workflow and escalate to human review rather than fabricating an answer from the two successful subagents.",
            "C": "Drop the user's request silently.",
            "D": "Synthesise from the other two and hope the gap isn't critical.",
        },
        correct="B",
        explanation=(
            "B is correct: structured error propagation plus human-review on "
            "policy-gap is the canonical reliability pattern. A retries an "
            "unretryable category; C is user-hostile; D is the silent-"
            "suppression anti-pattern at the coordinator layer."
        ),
        anti_pattern_ref=18,
    ),
    Question(
        id="m1-d5-q06",
        domain=Domain.CONTEXT,
        stem=(
            "A long-running case context contains: customer profile, immutable "
            "case facts, conversation history, tool outputs, and a running "
            "summary. The team wants to order these blocks to maximise "
            "reliability on multi-turn refund decisions. Which ordering is "
            "best?"
        ),
        options={
            "A": "Conversation history (full) → running summary → case facts → profile.",
            "B": "Random — order doesn't matter beyond a few thousand tokens.",
            "C": "Tool outputs first so the model 'sees the data'.",
            "D": "Case facts (top, immutable) → customer profile → running summary of peripheral history → recent conversation turns (bottom) → tool outputs (bottom).",
        },
        correct="D",
        explanation=(
            "D is correct: pin immutable case facts at the top and recent "
            "specifics at the bottom, so positional attention favours the parts "
            "the decision depends on. A and C bury or omit the case facts that "
            "drive correctness; B denies the lost-in-the-middle phenomenon."
        ),
        scenario=1,
        anti_pattern_ref=17,
    ),
    Question(
        id="m1-d5-q07",
        domain=Domain.CONTEXT,
        stem=(
            "A multi-pass code-review system retries validation up to 3 times "
            "with field-level feedback. On the 4th failure, what's the correct "
            "behaviour?"
        ),
        options={
            "A": "Stop retrying and escalate to human review with the full retry trail, last validation error, and a structured `error: validation_exhausted` payload.",
            "B": "Retry indefinitely; the next attempt may work.",
            "C": "Silently approve to keep the pipeline moving.",
            "D": "Mark the run successful and log a warning.",
        },
        correct="A",
        explanation=(
            "A is correct: validation-exhausted is a structured escalation "
            "trigger and the retry trail is exactly the evidence a human "
            "reviewer needs. B wastes budget; C and D are the silent-"
            "suppression anti-pattern that lets bad code ship."
        ),
        scenario=5,
        anti_pattern_ref=18,
    ),
]
