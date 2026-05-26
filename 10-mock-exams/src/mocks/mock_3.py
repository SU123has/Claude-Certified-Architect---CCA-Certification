"""Mock 3 — Scenario Integration (readiness gate).

Each question is anchored to one of the six exam scenarios and tests
composition of architectural decisions within that scenario. Hardest of the
three mocks.
"""

from __future__ import annotations

from schema import Domain, Question


MOCK: list[Question] = [
    Question(
        id='m3-d1-q01',
        domain=Domain.AGENTIC,
        stem='Your team is building the Customer Support agent (scenario 1). The agent must keep running tool calls until the issue is resolved. How should the host code decide when to exit the loop?',
        options={
            'A': "Check response.stop_reason: continue while it equals 'tool_use', exit on 'end_turn'.",
            'B': "Inspect the assistant's last text for words like 'resolved' or 'done'.",
            'C': 'Always run exactly 10 iterations then return whatever state exists.',
            'D': 'Track a self-reported confidence score and exit when it exceeds 0.9.',
        },
        correct='A',
        explanation='stop_reason is the contractual signal (tool_use continues, end_turn stops). C2 implements this in agent.py. A is anti-pattern 1 (NL parsing); D is anti-pattern 14.',
        scenario=1,
        anti_pattern_ref=1,
    ),
    Question(
        id='m3-d1-q02',
        domain=Domain.AGENTIC,
        stem=(
            'Scenario 1: the support agent at a mid-sized e-commerce company handles ~2,000 cases/day. '
            'Finance has issued a hard policy: no refund above $500 may be auto-approved; refunds $100–$500 need a '
            'supervisor sign-off; below $100 may be auto-issued. A previous incident occurred where a jailbreak '
            'prompt convinced the agent to refund $4,200, and post-mortem found the rule lived only in the system prompt. '
            'You are designing where the enforcement should now live so a future jailbreak cannot bypass it. '
            'Which placement is correct?'
        ),
        options={
            'A': 'A PostToolUse hook that inspects the refund tool call and blocks/escalates.',
            'B': "A sentence in the system prompt: 'never refund above $500'.",
            'C': 'A retry: if the model approves a large refund, ask it again with stronger wording.',
            'D': "The agent's chain-of-thought is parsed for the refund amount, then a regex blocks it.",
        },
        correct='A',
        explanation='Programmatic hooks are deterministic; prompts can be jailbroken. C2 implements post_tool_use_hook in capabilities.py. A is anti-pattern 3.',
        scenario=1,
        anti_pattern_ref=3,
    ),
    Question(
        id='m3-d1-q03',
        domain=Domain.AGENTIC,
        stem='Scenario 3 (multi-agent research): the coordinator wants its subagents to know the full conversation so far so they have context. What should it pass to each subagent?',
        options={
            'A': "Only the context relevant to that subagent's specific sub-question.",
            'B': 'The entire coordinator message history, so subagents share global state.',
            'C': 'Nothing — let subagents discover everything from scratch.',
            'D': "A summary of the coordinator's reasoning trace so far.",
        },
        correct='A',
        explanation='Hub-and-spoke isolates subagent contexts; only task-relevant context is passed (C5 lead.py). A is anti-pattern 5 (flat shared state); D loses specifics (anti-pattern 17).',
        scenario=3,
        anti_pattern_ref=5,
    ),
    Question(
        id='m3-d1-q04',
        domain=Domain.AGENTIC,
        stem='Scenario 3: two subagents return contradictory claims for the same sub-question. How should the coordinator resolve?',
        options={
            'A': 'Pick whichever subagent finished first.',
            'B': 'Ask the synthesis model to figure it out from the contradicting claims.',
            'C': 'Apply a deterministic policy: highest confidence wins, tiebreak by citation URL, escalate on a true tie.',
            'D': 'Average the two claims into a hedged statement.',
        },
        correct='C',
        explanation="Provenance-driven deterministic resolution is the canonical pattern (C5 conflicts.py). D is anti-pattern style 'averaging without provenance'.",
        scenario=3,
        anti_pattern_ref=4,
    ),
    Question(
        id='m3-d1-q05',
        domain=Domain.AGENTIC,
        stem="Scenario 3: a subagent's web_search tool returns zero results. How should the subagent report this back to the coordinator?",
        options={
            'A': "Return a structured record: status='partial', note='no_results', attempted query.",
            'B': 'Return an empty findings array and let the coordinator infer.',
            'C': "Return a polite paragraph: 'I couldn't find anything useful.'",
            'D': 'Retry the search up to 10 times with random query variations.',
        },
        correct='A',
        explanation='Subagents must return structured results that distinguish access failure from empty (C5). A is anti-pattern 8; C is anti-pattern 4.',
        scenario=3,
        anti_pattern_ref=4,
    ),
    Question(
        id='m3-d1-q06',
        domain=Domain.AGENTIC,
        stem=(
            'Scenario 1: in production traces of the support agent, you observe a long tail — most sessions finish in '
            '4–6 tool-using iterations, but one session has just hit iteration 23 because the model is retrying a '
            'flaky upstream tool. Your SRE wants a hard cap at iteration 25 to bound blast radius and cost. Another '
            'engineer pushes back that caps are an arbitrary number and the loop should rely solely on stop_reason. '
            'How should you reconcile this in the design — should the host enforce a hard cap at 25, and if so, '
            'with what role relative to stop_reason?'
        ),
        options={
            'A': 'No — caps are unreliable; use stop_reason exclusively.',
            'B': 'Yes, as the primary stopping mechanism — caps prevent runaway costs.',
            'C': "Yes, as a SAFETY NET; the loop should still normally terminate via stop_reason='end_turn'.",
            'D': 'Yes, set the cap at exactly 5 to keep latency low.',
        },
        correct='C',
        explanation='Caps are runaway protection, not the primary termination signal. Anti-pattern 2 is making the cap primary.',
        scenario=1,
        anti_pattern_ref=2,
    ),
    Question(
        id='m3-d1-q07',
        domain=Domain.AGENTIC,
        stem=(
            'Scenario 3: you are reviewing two competing design proposals for the multi-agent research system. '
            'Proposal A is FLAT — five peer subagents (web-search, code-search, doc-search, calculator, summariser) '
            'can directly call one another; rationale: “more flexible”. Proposal B is HUB-AND-SPOKE — a single '
            'coordinator dispatches each subagent in isolation, receives structured returns, and is the only entity '
            'that observes the global state. The team has been bitten before by an agent silently invoking another '
            'with mutated input. Which topology should you pick, and what is the primary architectural reason?'
        ),
        options={
            'A': 'Hub-and-spoke — isolated subagent contexts, structured returns to a single coordinator.',
            'B': "Flat — it's more flexible.",
            'C': 'Flat — subagents share full state, which is good for consistency.',
            'D': 'Either, depending on team preference.',
        },
        correct='A',
        explanation='Hub-and-spoke is the canonical pattern for context isolation and reliability boundaries (C5). Flat is anti-pattern 5.',
        scenario=3,
        anti_pattern_ref=5,
    ),
    Question(
        id='m3-d1-q08',
        domain=Domain.AGENTIC,
        stem='Scenario 2 (code generation): your workflow has planner, implementer, reviewer, tester stages. Should you combine these into one mega-prompt?',
        options={
            'A': 'No — decompose into stages; each stage gets a tight, testable prompt and its own validator.',
            'B': 'Yes — fewer LLM calls, lower cost.',
            'C': 'Yes, but only for trivial tasks.',
            'D': 'Only if the model supports a 200K context window.',
        },
        correct='A',
        explanation='Task decomposition (C3 workflow.py) — anti-pattern 6 is the monolithic prompt.',
        scenario=2,
        anti_pattern_ref=6,
    ),
    Question(
        id='m3-d1-q09',
        domain=Domain.AGENTIC,
        stem='Scenario 4 (developer productivity): your DeveloperLead orchestrator should pick ONE specialised subagent per task. The lead itself owns how many tools?',
        options={
            'A': 'Zero — the lead routes; only the chosen subagent has tools.',
            'B': 'All six built-in tools, so it can dispatch flexibly.',
            'C': 'Two — Read and Write, so it can verify the task before dispatching.',
            'D': 'Bash only, so it can shell out if no subagent fits.',
        },
        correct='A',
        explanation='Capability-routed dispatch keeps the lead toolless and each subagent at ≤5 tools (C6 router.py). A defeats the budget (anti-pattern 9).',
        scenario=4,
        anti_pattern_ref=9,
    ),
    Question(
        id='m3-d1-q10',
        domain=Domain.AGENTIC,
        stem="Scenario 1: after several turns, the agent has forgotten the customer's account ID. Why, and what's the fix?",
        options={
            'A': 'Progressive summarization dropped it; keep an immutable case-facts block.',
            'B': 'Token limit was hit; switch to a smaller model.',
            'C': 'The tool returned an empty result; retry the lookup.',
            'D': 'stop_reason fired early; raise the iteration cap.',
        },
        correct='A',
        explanation='Anti-pattern 17 — summarization silently drops specifics. C2 prepends a CaseFacts block.',
        scenario=1,
        anti_pattern_ref=17,
    ),
    Question(
        id='m3-d1-q11',
        domain=Domain.AGENTIC,
        stem="Scenario 3: should the coordinator parse a subagent's prose paragraph to extract findings?",
        options={
            'A': 'No — subagents must return structured records with explicit fields and error types.',
            'B': 'Yes — NL is flexible and Claude is good at writing.',
            'C': 'Only when the subagent indicates high confidence.',
            'D': 'Yes, as long as the prose follows a strict template.',
        },
        correct='A',
        explanation='Anti-pattern 4 — coordinator parsing NL is fragile. Structured returns are mandatory (C5 SubagentReport).',
        scenario=3,
        anti_pattern_ref=4,
    ),
    Question(
        id='m3-d1-q12',
        domain=Domain.AGENTIC,
        stem="Scenario 5 (CI/CD): nightly runs an audit over yesterday's merged PRs. Sync or batch?",
        options={
            'A': 'Synchronous — simpler code.',
            'B': 'Synchronous — caching saves cost.',
            'C': 'Message Batches API — 50% cheaper, 24h SLA is fine for nightly.',
            'D': 'Either — cost is identical.',
        },
        correct='C',
        explanation='Batches API is the right tool for non-urgent fan-out (C4 batch_audit.py).',
        scenario=5,
        anti_pattern_ref=None,
    ),
    Question(
        id='m3-d1-q13',
        domain=Domain.AGENTIC,
        stem='Scenario 1: the support agent should escalate to a human when…',
        options={
            'A': "...the customer's message contains negative sentiment words.",
            'B': "...the model's self-reported confidence is below 0.7.",
            'C': '...an explicit user request, a policy gap, a capability limit, or a business threshold is hit.',
            'D': '...the conversation length exceeds 5 turns.',
        },
        correct='C',
        explanation='Escalation triggers are structured (C2 capabilities.py). A is anti-pattern 18; B is anti-pattern 14.',
        scenario=1,
        anti_pattern_ref=18,
    ),
    Question(
        id='m3-d2-q01',
        domain=Domain.TOOLS_MCP,
        stem="Scenario 4: a Read tool's documentation in the schema reads only 'gets file contents'. The agent often picks Bash('cat foo') instead. What's the most effective fix?",
        options={
            'A': "Rewrite the description with input shape, edge cases, an example, and a clear preference over Bash('cat …').",
            'B': 'Switch to a larger model.',
            'C': "Add a system prompt sentence: 'always use Read'.",
            'D': 'Reduce temperature to 0.',
        },
        correct='A',
        explanation="Tool descriptions ARE the model's selection signal (C6 tools_catalog.py — every tool ≥80 char description). A is anti-pattern 10 fix variant; C is anti-pattern 3.",
        scenario=4,
        anti_pattern_ref=10,
    ),
    Question(
        id='m3-d2-q02',
        domain=Domain.TOOLS_MCP,
        stem=(
            'Scenario 4: an internal developer-productivity agent ships with 18 tools '
            '(read, write, edit, glob, grep, bash, web_fetch, web_search, run_tests, '
            'lint, format, type_check, git_status, git_diff, git_commit, gh_pr_create, '
            'gh_pr_review, slack_notify). Eval reports show wrong-tool-selection rates climbing past 30%, especially '
            'across overlapping pairs (bash vs the dedicated builtins). Your lead asks for a fix. '
            'Which option is the correct architectural change?'
        ),
        options={
            'A': 'Make the tool descriptions longer.',
            'B': 'Switch from Sonnet to Opus.',
            'C': 'Reduce to 4–5 tools per agent; distribute the rest across specialised subagents.',
            'D': 'Fine-tune the model on your tool inventory.',
        },
        correct='C',
        explanation="Anti-pattern 9 — tool-selection accuracy collapses past ~5 tools. C6's router gives each subagent ≤3 tools.",
        scenario=4,
        anti_pattern_ref=9,
    ),
    Question(
        id='m3-d2-q03',
        domain=Domain.TOOLS_MCP,
        stem="Scenario 4: an agent calls Bash('grep TODO src/'). The dispatcher should…",
        options={
            'A': "Reject with error='wrong_tool', suggest='Grep' — the agent must use the dedicated tool.",
            'B': 'Execute it — Bash is general-purpose.',
            'C': 'Execute but log a warning.',
            'D': 'Return an empty result so the agent gives up.',
        },
        correct='A',
        explanation='Built-in tools beat Bash for file ops (C6 handle_bash). A is anti-pattern 9-adjacent; D is anti-pattern 8.',
        scenario=4,
        anti_pattern_ref=10,
    ),
    Question(
        id='m3-d2-q04',
        domain=Domain.TOOLS_MCP,
        stem='Scenario 4: where do project-wide MCP server secrets live?',
        options={
            'A': 'In .mcp.json using ${ENV_VAR} placeholders that resolve at runtime.',
            'B': 'Hardcoded as literal tokens in .mcp.json so the team shares them.',
            'C': 'In ~/.claude.json so each developer has their own.',
            'D': 'In the system prompt as a Bearer header.',
        },
        correct='A',
        explanation='Project .mcp.json + env substitution is the published pattern (C6 mcp_config.py). A is the hardcoded-secret anti-pattern.',
        scenario=4,
        anti_pattern_ref=None,
    ),
    Question(
        id='m3-d2-q05',
        domain=Domain.TOOLS_MCP,
        stem=(
            'Scenario 4: a developer subagent needs to correct a single mistyped constant on line 743 of a '
            '2,000-line configuration file. The file also contains uncommitted edits another teammate is in the '
            'middle of making (unsaved buffer state on disk). You must pick a strategy that preserves every '
            'untouched byte and minimises the risk of clobbering the colleague’s work. '
            'Which tool call shape is correct?'
        ),
        options={
            'A': 'Write the entire file with the corrected line.',
            'B': 'Read then Write the whole file back.',
            'C': "Bash('sed -i …').",
            'D': 'Edit(file, old_str=typo, new_str=fix) — preserves untouched bytes.',
        },
        correct='D',
        explanation='Edit preserves bytes; Write replaces ENTIRE file and risks losing content (C6 edit handler).',
        scenario=4,
        anti_pattern_ref=10,
    ),
    Question(
        id='m3-d2-q06',
        domain=Domain.TOOLS_MCP,
        stem="Scenario 1: the lookup_customer tool can't find the customer. The tool should return…",
        options={
            'A': 'An empty object {} so the agent continues normally.',
            'B': 'Raise an exception that crashes the agent loop.',
            'C': "A polite English message: 'Sorry, no customer with that ID.'",
            'D': "{'error': 'customer_not_found', 'customer_id': cid, 'isRetryable': false}.",
        },
        correct='D',
        explanation='Structured errors with isError/category/isRetryable (C2 tools.py). A is anti-pattern 8; C is anti-pattern 7.',
        scenario=1,
        anti_pattern_ref=7,
    ),
    Question(
        id='m3-d2-q07',
        domain=Domain.TOOLS_MCP,
        stem='Scenario 1: search_orders found the customer but they have zero orders in window. Which response is best?',
        options={
            'A': 'Same as customer_not_found — an error.',
            'B': 'Empty list with no status — the agent can infer.',
            'C': 'Retry with a wider date window automatically.',
            'D': "{'orders': [], 'count': 0, 'status': 'no_matches'} — distinguished from access failure.",
        },
        correct='D',
        explanation='Anti-pattern 8 — must distinguish access failure from empty. C2 search_orders does exactly this.',
        scenario=1,
        anti_pattern_ref=8,
    ),
    Question(
        id='m3-d2-q08',
        domain=Domain.TOOLS_MCP,
        stem="Scenario 3: how should the research subagent's tool schema describe `record_finding`?",
        options={
            'A': "'Saves a finding.'",
            'B': 'A long paragraph repeating the system prompt.',
            'C': 'Just the field names with no descriptions.',
            'D': 'Concrete: required fields (claim, citation_url, confidence enum), constraints (URL must come from a returned source), an example, edge-case behavior.',
        },
        correct='D',
        explanation='Tool descriptions guide selection AND argument quality (C5 tools.py). A is anti-pattern 10.',
        scenario=3,
        anti_pattern_ref=10,
    ),
    Question(
        id='m3-d2-q09',
        domain=Domain.TOOLS_MCP,
        stem="Scenario 6 (structured extraction): the extractor uses one tool. Should tool_choice be 'auto' or specific?",
        options={
            'A': "'auto' — let Claude pick.",
            'B': "Use 'any' so the model can also answer in plain text if it prefers.",
            'C': "Don't supply tool_choice; the model usually picks right.",
            'D': "tool_choice={'type': 'tool', 'name': 'extract_invoice'} — force the only valid tool.",
        },
        correct='D',
        explanation='When only one tool is valid, force it. C1 extractor.py does this. C/D allow the model to skip the tool entirely.',
        scenario=6,
        anti_pattern_ref=16,
    ),
    Question(
        id='m3-d2-q10',
        domain=Domain.TOOLS_MCP,
        stem="Scenario 4: a subagent inadvertently requests a tool it wasn't given. The dispatcher should…",
        options={
            'A': 'Execute it anyway if the tool exists somewhere in the catalog.',
            'B': 'Silently no-op.',
            'C': 'Re-route to whichever subagent owns that tool.',
            'D': "Return {'error': 'tool_not_allowed', 'allowed': [...]}; never bypass the assignment.",
        },
        correct='D',
        explanation='Per-subagent tool sets are static and host-enforced (C6 subagent.run). D is anti-pattern 8 (silent failure).',
        scenario=4,
        anti_pattern_ref=9,
    ),
    Question(
        id='m3-d3-q01',
        domain=Domain.CLAUDE_CODE,
        stem='Scenario 2: your team wants every teammate to use the same lint command and commit message format. Where do these rules live?',
        options={
            'A': '~/.claude/CLAUDE.md so each developer can customise.',
            'B': 'A README that everyone is supposed to read once.',
            'C': 'Inline comments in every source file.',
            'D': 'Project .claude/CLAUDE.md, version-controlled.',
        },
        correct='D',
        explanation='Project-scope CLAUDE.md is the canonical home for team standards (C3 .claude/CLAUDE.md). A is anti-pattern 11.',
        scenario=2,
        anti_pattern_ref=11,
    ),
    Question(
        id='m3-d3-q02',
        domain=Domain.CLAUDE_CODE,
        stem=(
            'Scenario 2: your engineering team has just rolled out Claude Code across the organisation. You are '
            'authoring internal guidance on when to invoke plan mode vs jump directly into execution. The team’s '
            'workload is bimodal: ~70% of tasks are one-file bug fixes or small renames, and ~30% are multi-file '
            'refactors that touch the data layer, API layer, and tests together. Junior engineers tend to either '
            'use plan mode for everything (slow) or skip it entirely (risky). Which guideline should you publish?'
        ),
        options={
            'A': 'Always — explicit plans are safer.',
            'B': 'Only when the test suite is failing.',
            'C': 'Never — it wastes a turn.',
            'D': 'For multi-file architectural changes; for simple single-file fixes use direct execution.',
        },
        correct='D',
        explanation='Plan mode amortises across multi-file work; direct for small fixes (C3 default_complexity_classifier).',
        scenario=2,
        anti_pattern_ref=None,
    ),
    Question(
        id='m3-d3-q03',
        domain=Domain.CLAUDE_CODE,
        stem="Scenario 2: a complex refactor needs isolated exploration that won't pollute the main session. Slash command or skill?",
        options={
            'A': 'Slash command — simpler.',
            'B': 'Slash command if it runs from one context; skill if from many.',
            'C': 'Neither — just describe the refactor in the prompt.',
            'D': 'Skill — SKILL.md with `context: fork` and `allowed-tools` restrictions.',
        },
        correct='D',
        explanation='Skills isolate context with fork + allow-list (anti-pattern 12 is the slash-command-everywhere reflex). D is half right but mixes the criteria.',
        scenario=2,
        anti_pattern_ref=12,
    ),
    Question(
        id='m3-d3-q04',
        domain=Domain.CLAUDE_CODE,
        stem='Scenario 5: how do you invoke Claude Code from a GitHub Action so it returns parseable results?',
        options={
            'A': 'Start interactive mode and pipe commands via stdin.',
            'B': 'Run synchronously without flags and parse the raw text output.',
            'C': 'SSH in and start a tmux session.',
            'D': 'Use the `-p` flag for non-interactive mode with `--output-format json`.',
        },
        correct='D',
        explanation='-p + --output-format json is the canonical CI shape (C4 cli.py). D is anti-pattern-ish (parsing free text).',
        scenario=5,
        anti_pattern_ref=None,
    ),
    Question(
        id='m3-d3-q05',
        domain=Domain.CLAUDE_CODE,
        stem=(
            'Scenario 5: your CI pipeline uses Claude Code to generate small patches for low-risk Dependabot updates, '
            'and you want a second Claude pass to review each patch before opening the PR. A teammate proposes '
            'reusing the same Claude Code session for both generation and review — “it already has all the context, '
            'why throw it away?”. You have data showing that same-session reviewers approve their own output 96% of '
            'the time, while a fresh-session reviewer only approves 71%. '
            'Should generator and reviewer share a session?'
        ),
        options={
            'A': 'Yes — fresh in context, the reviewer remembers everything.',
            'B': 'Yes, but with temperature=0 to make the review deterministic.',
            'C': 'Sometimes — depends on complexity.',
            'D': "No — fresh session for the reviewer; the same context biases the reviewer toward the generator's reasoning.",
        },
        correct='D',
        explanation='Anti-pattern 15 — same-session self-review carries confirmation bias. C4 pipeline.py uses separate sessions.',
        scenario=5,
        anti_pattern_ref=15,
    ),
    Question(
        id='m3-d3-q06',
        domain=Domain.CLAUDE_CODE,
        stem="Scenario 5: nightly audit over yesterday's 200 merged PRs. Best architecture?",
        options={
            'A': '200 synchronous review calls in parallel.',
            'B': 'Skip the audit and rely on PR-time review.',
            'C': 'Synchronous calls, but with prompt caching to amortise.',
            'D': 'One Message Batches submission with 200 entries — 50% cost, 24h SLA acceptable.',
        },
        correct='D',
        explanation='Batches API is THE pattern for non-urgent fan-out (C4 batch_audit.NightlyAuditBatcher).',
        scenario=5,
        anti_pattern_ref=None,
    ),
    Question(
        id='m3-d3-q07',
        domain=Domain.CLAUDE_CODE,
        stem=(
            'Scenario 2: in the multi-stage codegen workflow (planner → implementer → reviewer → tester), the team '
            'is debating where the tester stage belongs in the pipeline ordering. One camp wants tests written after '
            'implementation — “you cannot test code that doesn’t exist yet.” The other camp argues from the TDD '
            'tradition that tests should be written from the plan, before implementation, so the implementer has a '
            'falsifiable target and the design pressure of red-green-refactor is preserved. '
            'Which placement is correct, and what is the architectural justification?'
        ),
        options={
            'A': 'After the reviewer approves — tests confirm the final state.',
            'B': 'Only on demand from the developer.',
            'C': 'Concurrently with the implementer.',
            'D': 'Before the implementer — write a failing test from the plan, then implement to pass it.',
        },
        correct='D',
        explanation="TDD failing-test-first is the canonical pattern (C3 _run_plan_mode). 'Implement then test' loses the design pressure of TDD.",
        scenario=2,
        anti_pattern_ref=13,
    ),
    Question(
        id='m3-d3-q08',
        domain=Domain.CLAUDE_CODE,
        stem='Scenario 5: the gate stage must emit a verdict the CI script can act on. How do you enforce the shape?',
        options={
            'A': "Ask politely in the prompt: 'please output JSON'.",
            'B': 'Trust that the model knows what JSON is.',
            'C': 'Parse the free text with a regex.',
            'D': 'Use a JSON schema enforced via tool_use; validate the parsed object against required fields.',
        },
        correct='D',
        explanation='tool_use + schema is structurally guaranteed (C4 schemas.py + pipeline validators). A and C are anti-pattern 16-adjacent.',
        scenario=5,
        anti_pattern_ref=16,
    ),
    Question(
        id='m3-d3-q09',
        domain=Domain.CLAUDE_CODE,
        stem="Scenario 2: refinement loop. Reviewer says 'make it better'. What's the fix?",
        options={
            'A': 'Use a smarter model.',
            'B': 'Skip the reviewer; tests are enough.',
            'C': 'Reviewer must produce explicit, measurable feedback items the implementer can address.',
            'D': 'Run the reviewer twice and average.',
        },
        correct='C',
        explanation='Anti-pattern 13 — vague refinement criteria. C3 reviewer_v1.md requires concrete feedback items.',
        scenario=2,
        anti_pattern_ref=13,
    ),
    Question(
        id='m3-d3-q10',
        domain=Domain.CLAUDE_CODE,
        stem="Scenario 2: a teammate stores team coding style rules in ~/.claude/CLAUDE.md. What's the consequence?",
        options={
            'A': 'It works — Claude reads user-scope on every session.',
            'B': 'Performance degrades because user-scope is read on every call.',
            'C': "Other teammates don't inherit them; team rules belong in project scope.",
            'D': 'It conflicts with .mcp.json.',
        },
        correct='C',
        explanation='Anti-pattern 11 — user scope is personal preferences only. Project scope is shared and version-controlled.',
        scenario=2,
        anti_pattern_ref=11,
    ),
    Question(
        id='m3-d4-q01',
        domain=Domain.PROMPTING,
        stem='Scenario 6: you guarantee the extractor returns valid JSON via tool_use + schema. Does that mean the data is correct?',
        options={
            'A': 'Yes — schema validation == correctness.',
            'B': 'Yes, if you use tool_choice to force the tool.',
            'C': 'No — tool_use guarantees STRUCTURE; you must validate SEMANTICS (business rules) separately.',
            'D': 'Yes, if temperature is 0.',
        },
        correct='C',
        explanation="Structure ≠ semantics (C1 InvoiceRecord.validate). The exam's #1 scenario-6 trap.",
        scenario=6,
        anti_pattern_ref=16,
    ),
    Question(
        id='m3-d4-q02',
        domain=Domain.PROMPTING,
        stem="Scenario 6: extraction fails validation (line items don't sum to total). What's the right retry message?",
        options={
            'A': "'There were errors, please try again.'",
            'B': 'Retry silently with no feedback.',
            'C': "'Re-extract. Fix: total $123.45 but line items sum to $120.00 — check item 3 amount.'",
            'D': 'Switch to a larger model and retry.',
        },
        correct='C',
        explanation='Specific field-level feedback (C1 _feedback_messages). A is the canonical anti-pattern variant.',
        scenario=6,
        anti_pattern_ref=13,
    ),
    Question(
        id='m3-d4-q03',
        domain=Domain.PROMPTING,
        stem="Scenario 6: how do you handle a document type that wasn't in your enum?",
        options={
            'A': 'Force-fit it into the closest enum value.',
            'B': 'Reject the document.',
            'C': 'Include an `other` enum value + `document_type_detail` free-text field; supply 2–4 few-shot examples of edge types.',
            'D': 'Make all type fields optional so anything passes.',
        },
        correct='C',
        explanation='Escape hatch + few-shot (C1 schema.DOCUMENT_TYPES). D is anti-pattern 16 (all-optional defeats enforcement).',
        scenario=6,
        anti_pattern_ref=16,
    ),
    Question(
        id='m3-d4-q04',
        domain=Domain.PROMPTING,
        stem='Scenario 5: the gate stage uses an all-optional schema for the verdict. What goes wrong?',
        options={
            'A': 'Nothing — flexibility is good.',
            'B': "The schema enforces no structure; the model can omit required signals like 'approve_status'.",
            'C': 'Validation is too slow.',
            'D': 'Token usage doubles.',
        },
        correct='B',
        explanation='Anti-pattern 16 — all-optional schemas enforce nothing. Required fields with enums + `other` are the fix.',
        scenario=5,
        anti_pattern_ref=16,
    ),
    Question(
        id='m3-d4-q05',
        domain=Domain.PROMPTING,
        stem="Scenario 1: the support agent is told 'write a helpful response'. The output varies wildly in quality. What's the fix?",
        options={
            'A': 'Lower temperature to 0.',
            'B': 'Use explicit, measurable criteria: must include order ID, refund amount, ETA, and an empathy line.',
            'C': 'Add more few-shot examples of helpful responses.',
            'D': 'Ask the model to self-assess after each response.',
        },
        correct='B',
        explanation='Anti-pattern 13 — vague instructions. Explicit criteria are the canonical fix.',
        scenario=1,
        anti_pattern_ref=13,
    ),
    Question(
        id='m3-d4-q06',
        domain=Domain.PROMPTING,
        stem=(
            'Scenario 6: you are tuning the invoice extraction prompt. You have a corpus of 12,000 historical invoices '
            'and a labelled gold set of 200. Candidate few-shot strategies range from 0 examples (“model is smart enough”) '
            'to dumping all 12k examples into context (“more data is always better”). Eval results show that 0–1 '
            'examples cause systematic misses on foreign-currency invoices and line-item rounding edge cases, while '
            '>4 examples push the request past your prompt-cache prefix boundary and inflate cost without measurable '
            'accuracy gain. Which strategy should you ship?'
        ),
        options={
            'A': 'Zero — examples bias the model.',
            'B': 'Exactly 1 — minimal context.',
            'C': '2–4, covering edge cases (foreign currency, line-item rounding, missing PO).',
            'D': '20 — more is always better.',
        },
        correct='C',
        explanation='2–4 edge-case examples is the published sweet spot. >4 wastes tokens; <2 leaves gaps.',
        scenario=6,
        anti_pattern_ref=None,
    ),
    Question(
        id='m3-d4-q07',
        domain=Domain.PROMPTING,
        stem="Scenario 3: the synthesis stage is told to 'cite sources'. The model invents URLs. What's the deterministic fix?",
        options={
            'A': 'Lower temperature.',
            'B': 'A host-side citation gate: every URL in the output must exist in the findings index; reject otherwise.',
            'C': "Ask the model 'please don't make up URLs'.",
            'D': 'Use a bigger model.',
        },
        correct='B',
        explanation='C5 citations.verify is the gate. Prompt-only fixes (C) are anti-pattern 3-style — never reliable.',
        scenario=3,
        anti_pattern_ref=3,
    ),
    Question(
        id='m3-d4-q08',
        domain=Domain.PROMPTING,
        stem=(
            'Scenario 5: the PR review stage in your CI pipeline must emit a risk verdict that downstream automation '
            'consumes — high-risk PRs are routed to a senior reviewer, medium-risk to any reviewer, and low-risk '
            'auto-mergeable after CI. The downstream router is a deterministic state machine and breaks if it sees '
            'anything other than the three known values. Past incidents have included the model emitting “Medium”, '
            '“moderate”, “7/10”, and “probably fine”. Which schema shape for the `risk` field is correct?'
        ),
        options={
            'A': "Free-text 'risk' field.",
            'B': "Enum: ['low', 'medium', 'high'], required.",
            'C': 'Numeric 0–100, optional.',
            'D': "Boolean 'risky'.",
        },
        correct='B',
        explanation='Required enum is the structured-output canonical shape (C4 schemas.py). A allows drift; C is unstructured.',
        scenario=5,
        anti_pattern_ref=16,
    ),
    Question(
        id='m3-d4-q09',
        domain=Domain.PROMPTING,
        stem='Scenario 6: a candidate proposes escalating to human review when the model self-reports confidence < 0.7. Best critique?',
        options={
            'A': 'Confidence is well-calibrated; this is fine.',
            'B': 'Confidence is poorly calibrated; escalate on programmatic signals (validation exhausted, ambiguous type detected).',
            'C': 'Use confidence but lower threshold to 0.5.',
            'D': 'Use confidence but only for high-stakes types.',
        },
        correct='B',
        explanation='Anti-pattern 14 — self-confidence as sole trigger. Programmatic checks are the fix.',
        scenario=6,
        anti_pattern_ref=14,
    ),
    Question(
        id='m3-d4-q10',
        domain=Domain.PROMPTING,
        stem="Scenario 2: in the planner→reviewer step, the reviewer is in the SAME session as the planner. What's the risk?",
        options={
            'A': 'Higher cost only.',
            'B': "Confirmation bias — reviewer retains planner's reasoning and rubber-stamps.",
            'C': 'No risk; same-session is fine.',
            'D': 'Slower response time.',
        },
        correct='B',
        explanation='Anti-pattern 15 — same-session self-review. C3 keeps roles in separate sessions.',
        scenario=2,
        anti_pattern_ref=15,
    ),
    Question(
        id='m3-d5-q01',
        domain=Domain.CONTEXT,
        stem="Scenario 1: after 8 turns, the agent has summarised earlier context including the customer's account ID. Now it asks the customer to repeat it. Diagnose.",
        options={
            'A': 'Token limit exhausted — switch models.',
            'B': 'Progressive summarization dropped critical facts; keep an immutable case-facts block verbatim.',
            'C': 'The tool returned stale data.',
            'D': 'stop_reason fired early.',
        },
        correct='B',
        explanation='Anti-pattern 17 — never summarise case facts. C2 prepends an immutable CaseFacts block.',
        scenario=1,
        anti_pattern_ref=17,
    ),
    Question(
        id='m3-d5-q02',
        domain=Domain.CONTEXT,
        stem=(
            'Scenario 1: a product manager files a feature request — “when a customer is angry, escalate to a human '
            'immediately.” Their proposed signal is to detect ALL-CAPS messages and exclamation-mark density. You '
            'know from prior incidents that the loudest customers are sometimes well-served by automation, while '
            'the most catastrophic failures (refund-policy gaps, account-recovery blocks) often arrive in calm, '
            'polite messages. You are writing the design memo: which escalation policy should ship?'
        ),
        options={
            'A': 'Yes — frustration is a strong signal.',
            'B': 'No — sentiment is noise; escalate on policy gap, capability limit, or explicit request.',
            'C': 'Only on caps + profanity together.',
            'D': 'Only if the sentiment classifier returns >0.8 anger.',
        },
        correct='B',
        explanation='Anti-pattern 18 — sentiment-based escalation. Triggers are structured (C2 capabilities.py).',
        scenario=1,
        anti_pattern_ref=18,
    ),
    Question(
        id='m3-d5-q03',
        domain=Domain.CONTEXT,
        stem="Scenario 3: two subagents disagree on the same fact. Both confidence='medium'. URLs differ. Resolve.",
        options={
            'A': 'Pick whichever finding came first.',
            'B': 'Average / hedge.',
            'C': 'Deterministic tiebreak: lexicographically smaller citation_url wins.',
            'D': 'Escalate as unresolved_tie immediately.',
        },
        correct='C',
        explanation='C5 resolve_conflicts policy: confidence → URL tiebreak → escalate only on true tie (same URL).',
        scenario=3,
        anti_pattern_ref=4,
    ),
    Question(
        id='m3-d5-q04',
        domain=Domain.CONTEXT,
        stem=(
            'Scenario 3: the synthesis stage receives ~25 structured subagent findings totalling ~40k tokens, plus '
            'the original user question. Telemetry shows the synthesis sometimes drifts off-topic and answers a '
            'tangential question. You suspect a context-positioning issue — the user question is currently placed '
            'in the middle of the prompt, right after the system instructions and before the findings array. '
            'Where should the question being researched appear in the synthesis prompt, and why?'
        ),
        options={
            'A': 'Buried in the middle so the model focuses on findings.',
            'B': 'At the top OR bottom — both ends survive lost-in-the-middle; never mid-context for crucial framing.',
            'C': 'Anywhere — Claude reads everything equally.',
            'D': 'Only at the bottom for recency.',
        },
        correct='B',
        explanation='Position-aware ordering. Mid-context is the lost-in-the-middle zone.',
        scenario=3,
        anti_pattern_ref=17,
    ),
    Question(
        id='m3-d5-q05',
        domain=Domain.CONTEXT,
        stem="Scenario 1: a subagent reports its lookup failed with `customer_not_found`. Should the coordinator silently treat that as 'no customer matches'?",
        options={
            'A': 'Yes — same outcome.',
            'B': 'No — access failure ≠ empty result; the coordinator should surface or escalate.',
            'C': 'Yes, but log a warning.',
            'D': 'Retry the lookup 5 times.',
        },
        correct='B',
        explanation='Anti-pattern 8 — silent suppression. Structured error propagation distinguishes the two (C2/C5).',
        scenario=1,
        anti_pattern_ref=8,
    ),
    Question(
        id='m3-d5-q06',
        domain=Domain.CONTEXT,
        stem="Scenario 3: when synthesis cites a URL not present in any subagent's findings, the host should…",
        options={
            'A': 'Trust the model — it might have memorised it.',
            'B': 'Reject the report with outcome=citation_violation; the URL was hallucinated.',
            'C': 'Append the URL to the known set.',
            'D': 'Replace the URL with a placeholder.',
        },
        correct='B',
        explanation='C5 citations.verify enforces closure on known URLs. A is anti-pattern 3-style (trust the prompt).',
        scenario=3,
        anti_pattern_ref=3,
    ),
    Question(
        id='m3-d5-q07',
        domain=Domain.CONTEXT,
        stem='Scenario 6: how do you monitor extraction quality across heterogeneous document types?',
        options={
            'A': 'Aggregate accuracy across all documents.',
            'B': 'Per-document-type stratified metrics (accuracy_by_type).',
            'C': 'Sample 10 documents weekly for human review only.',
            'D': 'Track latency only.',
        },
        correct='B',
        explanation='Stratified metrics surface per-type failures (C1 BatchReport.accuracy_by_type). A hides per-type collapse.',
        scenario=6,
        anti_pattern_ref=None,
    ),
]

assert len(MOCK) == 50, f"mock_3 has {len(MOCK)} questions; expected 50"
