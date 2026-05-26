# 🗺️ Master Study Map — Claude Certified Architect (Foundations)

> **Goal:** Pass the CCA-Foundations exam (≥720/1000) **and** become a strong
> LLM engineer / software engineer / system designer. Every lesson combines
> _theory → real-world example → working code → tests → CS/SWE adjacency_.
> **No Anthropic API key required** — Copilot Chat + a local mocked LLM client
> covers everything.

---

## 0. How to Read This Map

- **Modules 01–07** = exam-domain content (with CS/SWE depth woven in).
- **Module 08** = capstones (5 production projects covering all 6 exam scenarios).
- **Module 09** = mock exams.
- **Module 11** = **CS / System-Design Companion Track** — runs in parallel
  from Week 2. Pair one CS lesson per study day, ~15 minutes.
- **Lessons** = ~45–60 min units (CS lessons ~15 min). Each lesson has an
  objective, a real-world hook, theory, a runnable code example using
  `FakeClaudeClient`, a Copilot drill, and a mini-exercise.
- **Quizzes** (`Q#`) come _after every 2–4 lessons_. Treat them like unit tests.
- **Mock exams** (full 50-question, timed) live in Module 09.
- **SWE Insight / CS Adjacency** boxes connect every Claude topic to a CS or
  SWE principle (concurrency, schemas, distributed-system patterns, etc.).

**Testing cadence:** quiz every ~3 lessons → module quiz → cross-module quiz →
mini-mock → full mock. You'll sit **13 exam quizzes + 7 CS quizzes + 3 mocks**
before exam day.

---

## 1. Exam Snapshot

| Item          | Value                                |
| ------------- | ------------------------------------ |
| Issuer        | Anthropic (official)                 |
| Format        | Multiple choice, scenario-based      |
| Scenarios     | 4 of 6 (randomly selected)           |
| Passing score | **720 / 1000**                       |
| Cost          | Free (first 5,000 partner employees) |
| Domains       | 5 (weights below)                    |

**Domain weights (memorize):**

| Domain | Name                                   | Weight   |
| ------ | -------------------------------------- | -------- |
| 1      | Agentic Architecture & Orchestration   | **~25%** |
| 2      | Tool Design & MCP Integration          | ~20%     |
| 3      | Claude Code Configuration & Workflows  | ~20%     |
| 4      | Prompt Engineering & Structured Output | ~20%     |
| 5      | Context Management & Reliability       | ~15%     |

**6 Exam Scenarios:** Customer Support Resolution Agent · Code Generation with
Claude Code · Multi-Agent Research System · Developer Productivity with
Claude · Claude Code for CI/CD · Structured Data Extraction.

---

## 2. Learning Strategy (the "TDD of Learning")

1. **Red:** Predict the answer to the lesson's opening scenario question.
2. **Green:** Read the notes + run the working code (`pytest` should pass).
3. **Refactor:** Re-explain it in your own words in `notes-from-me.md`.
4. **Test:** Take the quiz. Wrong answers go to `01-meta/error-log.md`.
5. **Copilot drill:** Each lesson's `copilot-drills.md` has a prompt template.
   Paste into Copilot Chat (Claude selected) and compare with the reference
   answer. That's your "real LLM" exposure.

> **SWE Insight:** Coverage of _concepts_ mirrors coverage of _code_. Your
> error log is your bug tracker; revisit it weekly until it's empty.

---

## 3. The 14-Week Plan (with CS/SWE Companion)

Each row shows the day's **exam-track** work and the **CS/SWE companion** topic.

| Wk  | Exam Track (45–60 min)                                                                                                                                                                                                                    | CS/SWE Companion (15 min)                                                                                                                                                                 | Quizzes / Milestones                             |
| --- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| 0   | Setup, `.env`, repo skeleton, `FakeClaudeClient` walkthrough                                                                                                                                                                              | Read CS Track overview (Module 11)                                                                                                                                                        | —                                                |
| 1   | **M01 — LLM & Claude Foundations**: L1.1 Transformers in 30 min · L1.2 Tokens, context windows, cost · L1.3 Sampling (temperature, top_p) · L1.4 Claude family · L1.5 Messages API contract (mocked)                                      | CS1.1 Tokenization algorithms (BPE, WordPiece) · CS1.2 Big-O recap · CS1.3 Floating-point & numerical stability · CS1.4 Information theory: entropy & perplexity                          | **Q1**                                           |
| 2   | **M02a — Prompt Engineering Fundamentals**: L2.1 Anatomy of a prompt · L2.2 Explicit criteria · L2.3 Few-shot · L2.4 System vs user roles                                                                                                 | CS2.1 Design by contract · CS2.2 Property-based testing (Hypothesis) · CS2.3 Determinism vs probabilistic systems · CS2.4 Specifying behaviour (TLA+-lite intro)                          | **Q2**                                           |
| 3   | **M02b — Structured Output**: L2.5 `tool_use` for guaranteed JSON · L2.6 JSON Schema design · L2.7 `tool_choice` · L2.8 Validation-retry loops · L2.9 Multi-pass review                                                                   | CS3.1 Schema evolution & backward/forward compatibility · CS3.2 JSON Schema vs Protobuf vs Avro · CS3.3 Parser combinators · CS3.4 Robustness principle ("be liberal in what you accept") | **Q3** · Capstone 1 kickoff                      |
| 4   | **M03a — Tool Design**: L3.1 Tool description best practices · L3.2 Input formats & edge cases · L3.3 Structured errors · L3.4 Tool distribution (≤4–5/agent)                                                                             | CS4.1 API design: REST vs RPC vs GraphQL · CS4.2 Idempotency & exactly-once illusion · CS4.3 Error taxonomies (transient vs permanent) · CS4.4 Robustness principle revisited             | **Q4**                                           |
| 5   | **M03b — MCP**: L3.5 What is MCP · L3.6 `.mcp.json` vs `~/.claude.json` · L3.7 Built-in tools (Read/Write/Edit/Bash/Grep/Glob) · L3.8 Build a custom MCP server                                                                           | CS5.1 Protocols: JSON-RPC, gRPC, SSE · CS5.2 Capability-based security · CS5.3 Sandboxing & process isolation · CS5.4 Plugin architectures (extension points)                             | **Q5** · Capstone 1 finish                       |
| 6   | **M04a — Agentic Loops**: L4.1 Loop lifecycle & `stop_reason` · L4.2 Anti-patterns: NL termination, arbitrary caps · L4.3 Build a minimal agent · L4.4 Errors & retries in-loop                                                           | CS6.1 Retries: exponential backoff, jitter · CS6.2 Circuit breakers · CS6.3 Idempotency keys · CS6.4 Saga pattern & compensating actions                                                  | **Q6** · Capstone 2 kickoff                      |
| 7   | **M04b — Multi-Agent**: L4.5 Hub-and-spoke vs flat · L4.6 Coordinator + `Task` subagents · L4.7 `fork_session`, parallel · L4.8 Task decomposition (chained vs adaptive) · L4.9 Context isolation                                         | CS7.1 Distributed systems: fan-out/fan-in · CS7.2 Map-reduce conceptual model · CS7.3 Actor model · CS7.4 Leader/follower vs peer-to-peer                                                 | **Q7**                                           |
| 8   | **M04c — Hooks, Workflows, Sessions**: L4.10 `PostToolUse` hooks · L4.11 Deterministic vs probabilistic enforcement · L4.12 Sessions: resume/fork/named/stale                                                                             | CS8.1 Aspect-oriented programming (cross-cutting concerns) · CS8.2 Policy-as-code (OPA-style) · CS8.3 Event sourcing & replay · CS8.4 Session affinity in distributed systems             | **Q8** · Capstone 2 finish                       |
| 9   | **M05a — Claude Code Config**: L5.1 `CLAUDE.md` hierarchy · L5.2 `@import` & `.claude/rules/` · L5.3 Commands vs Skills · L5.4 `SKILL.md` frontmatter                                                                                     | CS9.1 Configuration cascades (12-Factor revisited) · CS9.2 Conventions over configuration · CS9.3 Linters as policy enforcement · CS9.4 Developer Experience (DX) as a product            | **Q9** · Capstone 3 kickoff                      |
| 10  | **M05b — Plan Mode & CI/CD**: L5.5 Plan vs direct · L5.6 Iterative refinement / TDD · L5.7 CI/CD with `-p` flag · L5.8 Generator-vs-reviewer session isolation · L5.9 Message Batches API                                                 | CS10.1 CI/CD pipelines (DAGs, caching) · CS10.2 Pipeline as code (GH Actions internals) · CS10.3 Batch vs stream processing · CS10.4 Tail-latency engineering                             | **Q10** · Capstone 3 finish · Capstone 4 kickoff |
| 11  | **M06a — Context Management**: L6.1 Progressive summarization risks, "lost in the middle" · L6.2 Positioning & case facts · L6.3 Escalation (complexity not sentiment) · L6.4 Error propagation                                           | CS11.1 Caches: LRU/LFU/ARC · CS11.2 Working set theory · CS11.3 Error propagation models (panic vs Result/Either) · CS11.4 Information retrieval basics (BM25 mental model)               | **Q11**                                          |
| 12  | **M06b — Reliability & Provenance**: L6.5 Context degradation, scratchpads, `/compact` · L6.6 Crash recovery manifests · L6.7 Human review & stratified sampling · L6.8 Provenance & source mapping                                       | CS12.1 SLO/SLI/SLA & error budgets · CS12.2 Checkpointing & write-ahead logs · CS12.3 Sampling theory (stratified vs reservoir) · CS12.4 Provenance in data systems (lineage)             | **Q12** · Capstone 4 finish · Capstone 5 kickoff |
| 13  | **M07 — Cross-Cutting**: L7.1 Eval harnesses (LLM-as-judge done right) · L7.2 Observability (traces, spans, OTel) · L7.3 Security: OWASP-LLM Top 10, prompt injection, sandboxing · L7.4 Cost & latency: caching, batching, model routing | CS13.1 OpenTelemetry data model · CS13.2 Statistical evaluation: precision/recall/F1, McNemar test · CS13.3 Threat modeling (STRIDE) · CS13.4 Cost models & queuing theory (Little's Law) | **Q13** · Capstone 5 finish                      |
| 14  | **M09 — Mocks**: Anti-patterns full review · Mock 1 (50q) · Review · Mock 2 (timed) · Review · Mock 3 (timed) · Exam day                                                                                                                  | CS14 — System-design capstone interview: design a multi-tenant LLM platform                                                                                                               | **Mocks 1–3**                                    |

---

## 4. Quiz Inventory

### Exam-track quizzes

| ID         | After      | Topic                         | Length |
| ---------- | ---------- | ----------------------------- | ------ |
| Q1         | M01 L1.5   | LLM/Claude basics             | 10 q   |
| Q2         | M02a L2.4  | Prompt fundamentals           | 10 q   |
| Q3         | M02b L2.9  | Structured output, validation | 10 q   |
| Q4         | M03a L3.4  | Tool design & errors          | 10 q   |
| Q5         | M03b L3.8  | MCP & built-ins               | 10 q   |
| Q6         | M04a L4.4  | Agentic loops                 | 10 q   |
| Q7         | M04b L4.9  | Multi-agent orchestration     | 10 q   |
| Q8         | M04c L4.12 | Hooks, workflows, sessions    | 10 q   |
| Q9         | M05a L5.4  | `CLAUDE.md`, commands, skills | 10 q   |
| Q10        | M05b L5.9  | Plan mode, CI/CD, batches     | 10 q   |
| Q11        | M06a L6.4  | Context & escalation          | 10 q   |
| Q12        | M06b L6.8  | Reliability & provenance      | 10 q   |
| Q13        | M07 L7.4   | Eval, obs, security, cost     | 10 q   |
| **Mock 1** | Wk 14 d2   | Full mix, untimed             | 50 q   |
| **Mock 2** | Wk 14 d4   | Full, timed                   | 50 q   |
| **Mock 3** | Wk 14 d6   | Full, timed                   | 50 q   |

### CS/SWE companion quizzes (live in `11-cs-system-design/quizzes/`)

| ID    | After CS lessons | Theme                                   |
| ----- | ---------------- | --------------------------------------- |
| CSQ-A | CS1–CS3          | Foundations: tokens, contracts, schemas |
| CSQ-B | CS4–CS5          | API & protocol design                   |
| CSQ-C | CS6–CS8          | Distributed-system patterns             |
| CSQ-D | CS9–CS10         | DevEx & CI/CD                           |
| CSQ-E | CS11–CS12        | Caching, IR, reliability                |
| CSQ-F | CS13             | Observability, security, cost models    |
| CSQ-G | CS14             | System-design capstone (oral/written)   |

---

## 5. Capstone Projects (mapped to exam scenarios)

| #   | Project                                                   | Scenarios | Skills                                                          | CS/SWE depth                                              |
| --- | --------------------------------------------------------- | --------- | --------------------------------------------------------------- | --------------------------------------------------------- |
| C1  | **Structured Data Extraction Pipeline** (invoices → JSON) | 6         | Schemas, validation-retry, few-shot, field-level confidence     | Schema evolution, parser robustness, property-based tests |
| C2  | **Customer Support Resolution Agent**                     | 1         | Agent SDK, escalation, hook-based rules, structured errors      | Saga pattern, idempotency, OPA-style policy               |
| C3  | **Code Generation Team Workflow** (Claude Code)           | 2, 4      | `CLAUDE.md`, plan mode, commands, skills, TDD loop              | DX, configuration cascades, linter analogy                |
| C4  | **CI/CD Code Review Pipeline**                            | 5         | `-p` flag, JSON output, batch API, generator/reviewer isolation | Pipeline DAGs, queue theory, tail latency                 |
| C5  | **Multi-Agent Research System**                           | 3         | Hub-and-spoke, `Task` subagents, parallel, provenance           | Fan-out/fan-in, lineage, stratified sampling              |

Together: **all 6 exam scenarios covered**.

---

## 6. Anti-Patterns Master List (memorize before exam day)

| #   | Anti-pattern                                  | Correct approach                            |
| --- | --------------------------------------------- | ------------------------------------------- |
| 1   | Parsing NL for loop termination               | Check `stop_reason`                         |
| 2   | Arbitrary iteration cap as primary stop       | Let loop end via `stop_reason`              |
| 3   | Prompt-based enforcement of critical rules    | Programmatic hooks                          |
| 4   | Self-reported confidence for escalation       | Structured criteria + checks                |
| 5   | Sentiment-based escalation                    | Complexity / policy gaps                    |
| 6   | Generic error messages                        | `isError` / `errorCategory` / `isRetryable` |
| 7   | Silently suppressing errors (empty = success) | Distinguish access failure                  |
| 8   | 18+ tools per agent                           | 4–5 tools per agent                         |
| 9   | Same-session self-review                      | Separate sessions                           |
| 10  | Aggregate-only accuracy metrics               | Per-doc-type metrics                        |
| 11  | Progressive summarization of critical facts   | Verbatim case-facts blocks                  |
| 12  | Critical info mid-context                     | Position at top/bottom                      |
| 13  | Coordinator self-recovery before local retry  | Local retry first → escalate with context   |
| 14  | Coordinator parses NL from subagent           | Structured results                          |
| 15  | One mega-prompt                               | Decompose: chained or adaptive              |
| 16  | `tool_choice: any` when one valid             | Forced specific tool                        |
| 17  | All-optional schema                           | Required + enum + `"other"`                 |
| 18  | Slash command for cross-context reuse         | Skill                                       |

Full discussion in `01-meta/anti-patterns.md`.

---

## 7. Software Engineering & CS Principles Woven Throughout

| Principle                  | Where you'll practice it                                                                   |
| -------------------------- | ------------------------------------------------------------------------------------------ |
| **TDD**                    | Every example has `test_*.py` with `FakeClaudeClient`                                      |
| **DRY**                    | Shared `01-meta/lib/` (client, schemas, eval utils)                                        |
| **12-Factor**              | `.env` config, stateless examples, logs as streams                                         |
| **SOLID**                  | Tools, agents, hooks as single-responsibility modules                                      |
| **Hexagonal architecture** | LLM port + `FakeClaudeClient` adapter (Module 11.3)                                        |
| **Property-based testing** | Hypothesis tests for validators (Module 11.2)                                              |
| **Distributed systems**    | Backoff, idempotency, circuit breakers (Module 11.4)                                       |
| **Observability**          | OpenTelemetry traces for agentic loops (Module 11.6)                                       |
| **Security**               | OWASP-LLM Top 10, STRIDE, sandboxing (Module 11.7)                                         |
| **System design**          | 5 case studies in Module 11 (ChatGPT, RAG, code-review bot, multi-tenant LLM, agentic SRE) |
| **Cost engineering**       | Caching, batching, model routing, queue theory                                             |

---

## 8. Connecting to the Claude Cookbooks (read-only adaptation)

We adapt patterns from <https://github.com/anthropics/claude-cookbooks>.
Because we don't run real API calls, we read cookbook notebooks for
**architecture**, then re-implement the _patterns_ against `FakeClaudeClient`.

| Cookbook folder                                                                      | Where we adapt it |
| ------------------------------------------------------------------------------------ | ----------------- |
| `anthropic_cookbook/`                                                                | M01               |
| `misc/prompt_caching.ipynb`, `building_evals.ipynb`, `how_to_enable_json_mode.ipynb` | M02, M07          |
| `tool_use/` (calculator, customer_service_agent)                                     | M03, C2           |
| `claude_agent_sdk/` (vulnerability detection)                                        | M04, C5           |
| `patterns/agents/`                                                                   | M04               |
| `skills/`                                                                            | M05               |
| `extended_thinking/`                                                                 | M04, M06          |
| `capabilities/` (classification, RAG, summarization)                                 | M02, M07          |
| `observability/`                                                                     | M07, Module 11.6  |
| `managed_agents/`, `tool_evaluation/`                                                | M07               |

---

## 9. Daily Habit (≈ 60 min + 15 min CS)

- **5 min** — review `01-meta/error-log.md`.
- **15 min** — read the day's exam-track lesson.
- **25 min** — run + tweak the working example; commit.
- **10 min** — exercise; if quiz day, take the quiz.
- **15 min** — CS/SWE companion lesson (Module 11).
- **5 min** — update `notes-from-me.md` in your own words.

Weekly retro (Sundays, 45 min): module quiz review, error log refresh,
anti-pattern flashcard drill, CS quiz if due.

---

## 10. Ready Checklist

Before requesting the exam from the Skilljar portal:

- [ ] All 13 module quizzes ≥ 85%.
- [ ] All 7 CS/SWE quizzes ≥ 80%.
- [ ] All 3 mock exams ≥ 80%, last one timed.
- [ ] All 5 capstones running with passing tests, ≥80% coverage.
- [ ] Can whiteboard each of the 6 scenarios in <5 min.
- [ ] Can recite the 18 anti-patterns + correct alternatives.
- [ ] CS capstone (Module 11.14: design a multi-tenant LLM platform) complete.
- [ ] `error-log.md` reviewed; no unresolved misconceptions.

When the last box is ticked — **register for the exam**.

---

Next step → open [`01-meta/how-to-study.md`](./01-meta/how-to-study.md), then
start with [`02-foundations/README.md`](./02-foundations/README.md).
Run the CS companion side-by-side: [`11-cs-system-design/README.md`](./11-cs-system-design/README.md).
