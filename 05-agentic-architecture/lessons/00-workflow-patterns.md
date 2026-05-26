# Lesson 4.0 â€” Workflow Patterns: The Foundation of Agentic Systems

> **Time:** ~45 min Â· **Covers:** Anthropic's workflow taxonomy, decision framework for "workflow vs agent vs single LLM", and the five canonical patterns.
>
> Before you build an agent, you must decide: *what* are you building? A deterministic workflow orchestrated by code? A model-directed agent? Just a single strong prompt call with retrieval? Anthropic draws this distinction sharplyâ€”and it's worth $100k in wasted engineering. This lesson lays the vocabulary and decision ladder.

---

## 1. Two Definitions: The Core Distinction

Anthropic (and we, by extension) use these precise definitions:

### 1.1 **Workflow**

A **workflow** is an LLM-driven system where control flow is orchestrated by **deterministic code you write**.

The LLM responds to a prompt; _your code_ decides what to do next. The sequence of steps is known (or at least pre-planned) before execution. Think "linear pipeline" or "if-then decision tree."

**Examples:**
- Classify email â†’ route to handler â†’ draft response â†’ publish.
- Extract structured data â†’ validate â†’ retry if invalid â†’ archive.
- Plan â†’ implement â†’ test â†’ review â†’ merge.

### 1.2 **Agent**

An **agent** is an LLM-driven system where control flow is directed by **the model's reasoning about prior output** and environmental feedback.

The LLM decides what to do next based on the outcome of its last action. The sequence is **not pre-planned**; it emerges based on tool results, error messages, and the model's judgment. Think "dynamic task graph" or "learned control flow."

**Examples:**
- "Investigate this bug" (might search 5 files or 50; agent decides when enough).
- "Resolve customer issue" (escalate to human, issue refund, update policyâ€”agent picks).
- "Write and ship code" (test failures trigger different retry strategies).

> **CS adjacency â€”** Control flow as code (workflow) is **compile-time dispatch**. Control flow learned/sampled (agent) is **run-time dispatch**. In distributed systems, this is the difference between static DAGs (Airflow) and dynamic work-stealing schedulers (Kubernetes).

---

## 2. The Three-Tier Escalation Ladder: Decision Framework

Not every task needs an agent. Not every task even needs a workflow. Here's how to decide:

| **Tier** | **When to use** | **Why** | **Cost/Latency** | **Debuggability** | **Example** |
|----------|-----------------|--------|------------------|-------------------|-----------|
| **Tier 1: Single LLM call** | Task is self-contained; fixed input/output shape; no branching needed. | Simplest; fewest tokens; instant feedback. | Lowest | Highest | Summarize a doc; extract JSON from article |
| **Tier 2: Workflow** | Task has known, fixed steps; conditional logic is deterministic (code, not NL). | Predictable latency; full control; debuggable. | Medium | High | Classification â†’ specialized handler; plan â†’ implement â†’ review |
| **Tier 3: Agent** | Task steps depend on prior output; model must reason about what's next; success criteria are complex. | Only way to handle open-ended tasks. | Highest | Low | Bug investigation; customer support; code refactoring |

**Decision heuristic:**
- Start at **Tier 1**. Optimize prompt + retrieval + structured output.
- Move to **Tier 2** (workflow) if a single call can't fit the task or accuracy improves with decomposition.
- Move to **Tier 3** (agent) only if the model's decision-making, not step sequencing, is the bottleneck.

> **Exam rule of thumb.** "Should this be an agent?" If you can describe the steps in pseudo-code, it's a workflow. If you can'tâ€”if the steps emerge from reasoningâ€”it's an agent. Most exam scenarios are workflows; agents are rarer (and more expensive).

---

## 3. The Five Workflow Patterns (Anthropic's Named Taxonomy)

Workflows come in five canonical shapes. Learn them; recognize them; reuse them.

### 3.1 **Prompt Chaining** â€” Sequential decomposition with gates

**Definition:** Break a task into a sequence of LLM calls where each call processes the output of the prior one. Optionally add **gates** (programmatic checks) between steps.

```
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  LLM Call 1 â”‚  â”€â”€â†’  [extract plan]
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
       â†“
  â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”  
  â”‚ Gate Check â”‚  â”€â”€â†’  [is plan valid?] (code, not NL)
  â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
       â†“
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  LLM Call 2 â”‚  â”€â”€â†’  [implement step]
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
       â†“
    ... loop ...
```

**When to use:**
- Task naturally decomposes into sequential sub-tasks.
- Each sub-task is simpler than the whole (more accuracy).
- You want to trade latency for quality.

**When NOT to use:**
- Next step is genuinely unpredictable until prior step completes.
- All sub-tasks are too simple to parallelize.

**Curriculum cross-ref:** 
- [Capstone 3 â€” Codegen Workflow](../../../09-capstones/c3-codegen-workflow/) implements prompt chaining: planner â†’ tester (writes failing test from plan) â†’ implementer â†’ reviewer loop.
- [Capstone 4 â€” CI/CD Review](../../../09-capstones/c4-cicd-review/) chains pull-request stages: parse â†’ lint analysis â†’ security scan â†’ summary.

> **CS adjacency â€”** Prompt chaining is a **pipeline** (Airflow DAG, Jenkins stages). Each stage is a task; gates are synchronization points.

---

### 3.2 **Routing** â€” Classify then dispatch to specialized handler

**Definition:** Classify the input into a category, then route to a specialized downstream task (different LLM, different tools, different prompt).

```
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚  Classifier LLM Call            â”‚
â”‚  (what type of query?)          â”‚
â””â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”˜
       â”‚          â”‚          â”‚
    "billing"  "technical"  "account"
       â†“          â†“          â†“
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â” â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â” â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ Handler1 â”‚ â”‚ Handler2 â”‚ â”‚ Handler3 â”‚
â”‚(refund   â”‚ â”‚(debug    â”‚ â”‚(password â”‚
â”‚ logic)   â”‚ â”‚ tools)   â”‚ â”‚ reset)   â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜ â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜ â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

**When to use:**
- Different categories need genuinely different treatment (tools, tone, guardrails).
- Classification is accurate and cheap.
- Specialization improves quality (e.g., Haiku on easy queries, Sonnet on hard ones).

**When NOT to use:**
- Classification is uncertain.
- Most queries follow the same downstream path.

**Curriculum cross-ref:**
- [Capstone 6 â€” Dev Productivity Lead](../../../09-capstones/c6-dev-productivity/src/router.py) routes developer requests: "help me understand" â†’ analyzer, "write code" â†’ generator, "review this" â†’ critic.
- [Capstone 2 â€” Support Agent](../../../09-capstones/c2-support-agent/) routes support queries: "general question" â†’ knowledge-base lookup, "refund request" â†’ escalation check, "technical" â†’ debug assistant.

> **CS adjacency â€”** Routing is **polymorphic dispatch** (strategy pattern, visitor pattern). You're picking an algorithm based on input type, not intrinsic dispatch.

---

### 3.3 **Parallelization** â€” Two flavors: sectioning and voting

**Definition:** Run multiple LLM calls in parallel and aggregate their outputs.

- **Sectioning:** Break a task into N independent subtasks; run each in parallel; merge results.
- **Voting:** Run the same task N times (with different prompts/temperatures); aggregate via quorum/any-veto/ensemble.

```
Sectioning example:
           â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”       
      â”Œâ”€â”€â”€â”€â–¶â”‚Review 1 â”‚       
      â”‚     â”‚(safety) â”‚       
â”Œâ”€â”€â”€â”€â”€â”´â”€â”   â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜       
â”‚ Input â”‚   â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”       
â””â”€â”€â”€â”€â”€â”¬â”€â”   â”‚Review 2 â”‚       
      â”‚ â””â”€â”€â–¶â”‚(quality)â”‚       
      â”‚     â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜       
      â”‚     â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”       
      â””â”€â”€â”€â”€â–¶â”‚Review 3 â”‚       
            â”‚(style)  â”‚       
            â””â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”˜       
                 â†“            
            Merge & decide    

Voting example:
             â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”  
      â”Œâ”€â”€â”€â”€â”€â–¶â”‚Generator v1 â”‚  â”€â”€â–¶ "yes, valid"
      â”‚      â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜     
      â”‚      â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”     
Input â”‚ â”€â”€â”€â”€â”€â–¶â”‚Generator v2 â”‚  â”€â”€â–¶ "no, invalid"
      â”‚      â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜     
      â”‚      â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”     
      â””â”€â”€â”€â”€â”€â–¶â”‚Generator v3 â”‚  â”€â”€â–¶ "yes, valid"
             â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜     
                    â†“            
              Aggregate (2/3 yes)
```

**When to use sectioning:**
- Task naturally splits (review multiple aspects, analyze multiple documents, check multiple criteria).
- Subtasks are independent.
- Wall-clock time matters (parallel >> serial).

**When to use voting:**
- Single task, but high-stakes â†’ need diversity of reasoning.
- Quorum/consensus is your signal.
- Examples: code-review vulnerabilities (any-veto), content moderation (majority rules).

**When NOT to use:**
- Task is too simple to benefit (adds cost + latency overhead).
- Subtasks are not independent (they need each other's output).

**Curriculum cross-ref:**
- [Capstone 5 â€” Research System](../../../09-capstones/c5-research-system/) uses sectioning: lead coordinator dispatches researcher agents in parallel, each investigates a hypothesis.
- [Capstone 4 â€” CI/CD Review](../../../09-capstones/c4-cicd-review/) uses voting flavour: N reviewers evaluate the same code; pass if all agree.

> **CS adjacency â€”** Parallelization is **map-reduce** (fan-out, local work, fan-in). Voting is **ensemble methods** + **Byzantine fault tolerance** (quorum-based decision making).

---

### 3.4 **Orchestrator-Workers** â€” Dynamic task graph with central coordinator

**Definition:** A central orchestrator LLM dynamically breaks down the task (unlike chaining, where breakdown is pre-planned), delegates to worker LLMs, and synthesizes results.

```
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ Orchestrator â”‚  â”€â”€â–¶  Plan: "I need to"
â”‚              â”‚       1. Read tests
â”‚  "Fix bug    â”‚       2. Find failure cause
â”‚   in codebase"â”‚      3. Implement fix
â””â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”˜
       â”‚
  â”Œâ”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
  â”‚  [Dynamic decomposition] â”‚
  â”‚  (based on code, not      â”‚
  â”‚   pre-scripted)           â”‚
  â””â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
       â”‚
   â”Œâ”€â”€â”€â”¼â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”
   â”‚   â”‚   â”‚        â”‚
â”Œâ”€â”€â–¼â”€â” â”‚ â”Œâ”€â–¼â”€â”€â” â”Œâ”€â”€â–¼â”€â”€â”
â”‚W1  â”‚ â”‚ â”‚W2  â”‚ â”‚ W3  â”‚
â”‚(read)â”‚ â”‚(find)â”‚ â”‚(fix) â”‚
â””â”€â”€â”¬â”€â”€â”˜ â”‚ â””â”€â”€â”¬â”€â”€â”˜ â””â”€â”€â”¬â”€â”€â”˜
   â””â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”´â”€â”€â”€â”€â”¬â”€â”€â”€â”˜
        â”‚         â”‚
        â””â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”˜
             â†“
        Synthesize
        ("Here's the fix")
```

**When to use:**
- Task steps are unpredictable until you see prior output.
- Decomposition is complex (e.g., "fix a bug in a large codebase").
- Worker count/type varies per input.

**When NOT to use:**
- Decomposition is fixed (use prompt chaining instead).
- Task is simple enough for a single call.

**Curriculum cross-ref:**
- [Capstone 5 â€” Research System (`lead.py`)](../../../09-capstones/c5-research-system/) is a pure orchestrator-worker: lead plans "which hypotheses to test", then dynamically dispatches researchers.
- [Capstone 6 â€” Dev Productivity Lead](../../../09-capstones/c6-dev-productivity/) uses orchestrator-worker: the lead decides what needs doing (analyze, generate, review, refactor), then calls workers.
- [Lesson 4.3 â€” Multi-Agent Topology](./03-multi-agent-topology.md) covers hub-and-spoke (our term) = orchestrator-workers (Anthropic's term).

> **CS adjacency â€”** Orchestrator-workers is **dynamic task graphs** (Kubernetes daemonsets spawning pods), **work-stealing schedulers** (thread pools), and **HTN planning** (hierarchical task networks).

---

### 3.5 **Evaluator-Optimizer** â€” Generator + judge in a loop

**Definition:** One LLM generates a response; another evaluates it against criteria; if it fails, the generator revises. Loop until success or budget exhausted.

```
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚   Generator   â”‚  â”€â”€â–¶ Output v1
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
        â†‘
        â”‚ (if revision needed)
    â”Œâ”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
    â”‚                  â”‚
â”Œâ”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”   â”‚
â”‚    Evaluator     â”‚   â”‚
â”‚ (judge rubric)   â”‚   â”‚
â”‚  â”€â”€â–¶ "fail       â”‚   â”‚
â”‚   reasons: ..."  â”‚   â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜   â”‚
        â”‚             â”‚
        â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
        [loop bounded: 3â€“5 revisions max]
```

**When to use:**
- You have clear, measurable evaluation criteria (rubric, checks, tests).
- Iterative refinement demonstrably improves output (e.g., writing, code).
- LLM can act on feedback (e.g., "make it more concise", "add error handling").

**When NOT to use:**
- Output is subjective (no clear rubric).
- One pass is typically good enough.
- Cost of loop > benefit.

**Curriculum cross-ref:**
- [Capstone 3 â€” Codegen Workflow (`implementer + reviewer` loop)](../../../09-capstones/c3-codegen-workflow/src/workflow.py) is a pure evaluator-optimizer: implementer generates code, reviewer checks, loops until approved.
- [Capstone 1 â€” Structured Extraction](../../../09-capstones/c1-structured-extraction/) uses validation-retry: generator produces JSON, validator checks schema, on fail generator revises.
- [Lesson 4.2](./02-in-loop-reliability.md) covers in-loop error handling; evaluator-optimizer is the happy-path case.

> **CS adjacency â€”** Evaluator-optimizer is **generate-and-test** search, **hill climbing** with a reward function, and **REPL with rubric** (test-driven iteration).

---

## 4. When to Use an Agent (vs Workflow)

Workflows are **predictable** â†’ workflows scale deterministically. Agents are **adaptive** â†’ agents scale flexibly but with overhead.

### 4.1 The agent advantage

Use an **agent** when:

1. **Steps are unknown until you see prior output.** You can't pre-script the sequence. Example: "Debug this failing test"â€”until you see the error, you don't know the next action.
2. **Feedback loops are tight and rich.** The tool results guide the next move. Example: "Resolve customer issue"â€”the tool returns `{isResolved: false, reason: "needs escalation"}`, and the agent decides to escalate.
3. **Success is defined pragmatically, not prescriptively.** There's no checklist; the agent decides when the goal is achieved. Example: "Make the system pass all tests"â€”pass/fail is binary, but getting there is open-ended.

### 4.2 The agent cost

Agents trade off:

| **Dimension** | **Workflow** | **Agent** |
|---------------|------------|---------|
| **Latency** | Predictable; serial steps add up | Loop overhead; typically 3â€“10 turns |
| **Cost** | Typically 1â€“3 LLM calls | 5â€“20 calls (depends on task) |
| **Debuggability** | Deterministic; replay one step | Non-deterministic; bisecting is hard |
| **Error radius** | Single step fails; others unaffected | One bad decision compounds |

### 4.3 Stopping criteria (not just iteration caps)

An agent loop must have a **real** stopping criterion, not just an arbitrary cap:

- **`stop_reason == "end_turn"`** â€” The model naturally ended; it thinks the task is done. (Primary; canonical.)
- **Explicit success oracle** â€” Your code checks: `"[SUCCESS]"` in response? Success. Test suite all-pass? Success.
- **Iteration cap** â€” Safety net only (e.g., 25 iterations). Raises an alert if hit (don't silently fail).

> **Anti-pattern:** Parsing NL like "the task is done" or checking "confidence > 0.8". Use `stop_reason`. [Anti-pattern #1](../../../01-meta/anti-patterns.md#domain-1---agentic-architecture--orchestration)

### 4.4 Reducing agent blast radius

Mitigate agent risk with:

- **[PostToolUse hooks](./05-hooks-and-enforcement.md)** â€” Intercept and validate tool calls before execution.
- **Tool budgets** â€” Enforce refund caps, rate limits, data deletion policies programmatically.
- **Session checkpoints** â€” Save state; resume if interrupted.
- **Subagent isolation** â€” If an agent delegates, each subagent is a firewall.

---

## 5. Mapping Table: Anthropic's Names â†” Our Curriculum Names

When you see Anthropic's terminology, map it to our existing lessons and capstones:

| **Anthropic Name** | **Our Curriculum Name** | **Reference** |
|-------------------|------------------------|---------------|
| **Workflow** | Agentic system with code-controlled orchestration | Lessons 4.1â€“4.12; all capstones |
| **Agent** | Agentic system with model-directed control flow | Lessons 4.1, 4.3; Capstone 2, 5 |
| **Prompt chaining** | Chained decomposition (deterministic DAG) | Capstone 3, 4; Lesson 4.8 |
| **Routing** | Mode-based dispatch / capability routing | Capstone 2, 6; Lesson 4.0 (this lesson) |
| **Parallelization (sectioning)** | Parallel subagents / fan-outâ€“fan-in | Lesson 4.3â€“4.4; Capstone 5 |
| **Parallelization (voting)** | Multi-agent review / any-veto consensus | Capstone 4; Lesson 4.3 |
| **Orchestrator-workers** | Hub-and-spoke multi-agent (coordinator + subagents) | Lesson 4.3â€“4.4; Capstone 5, 6 |
| **Evaluator-optimizer** | Multi-pass review / generator + critic loop | Capstone 1, 3; Lesson 4.8 |
| **Stop criterion** | `stop_reason == "end_turn"` | Lesson 4.1 |
| **Tool error envelope** | Structured error with `isRetryable`, `errorCategory` | Lesson 3.2 (Module 3); Lesson 4.2 |

---

## 6. Exam Pattern Recognition Drill

Read each scenario (2â€“3 lines, no answer visible). **Name the pattern(s).** Then flip to the reveal.

### Scenario 1: Code Refactoring at Scale

> A user uploads a messy Python module and asks, "Refactor thisâ€”better naming, type hints, unit tests. I don't know how many changes you'll need." The system must decide: how many files are affected? Which ones? In what order? When is it done?

**Your answer:** ________________

---

**Reveal:** **Orchestrator-workers** (or agent). The steps are not pre-known. The model inspects the code, decides what needs refactoring (maybe 1 file, maybe 10), plans the decomposition, and dispatches. [Capstone 3](../../../09-capstones/c3-codegen-workflow/) is similar but simpler (just bug fix); this is more open-ended â†’ true agent or orchestrator-worker.

---

### Scenario 2: Customer Support Triage

> Support emails arrive. A classifier tags each: "billing", "technical", "account". Billing emails go to a refund handler; technical â†’ debug tool provider; account â†’ password-reset bot.

**Your answer:** ________________

---

**Reveal:** **Routing**. Fixed downstream paths based on classification. Not an agent (no reasoning about next step); workflow (predetermined paths). [Capstone 2](../../../09-capstones/c2-support-agent/) does this.

---

### Scenario 3: Document Review Guardrail

> Before a generated document ships, three LLM calls review it *in parallel*: one checks for bias, one for factual accuracy, one for tone. If *any* says "no", the document is blocked and revised.

**Your answer:** ________________

---

**Reveal:** **Parallelization (voting, any-veto flavor)**. Independent evaluators; consensus-based gate. Related to [Capstone 4](../../../09-capstones/c4-cicd-review/) multi-pass review pattern.

---

### Scenario 4: Research Investigation

> A user asks, "Investigate whether our API response times have degraded in the past month." The system needs to: gather metrics, find anomalies, correlate with deployments, check logs, interview developers. The lead researcher doesn't pre-script the steps; it dynamically decides based on findings.

**Your answer:** ________________

---

**Reveal:** **Orchestrator-workers** or **agent** (the two are often the same in practice). Lead sees the first metric, decides "I need log analysis next," dispatches a log analyzer, sees results, decides "now interview DevOps", etc. [Capstone 5](../../../09-capstones/c5-research-system/) is exactly this.

---

### Scenario 5: Structured Data Extraction with Retry

> An LLM extracts customer records into JSON. A validator checks schema and required fields. If invalid, the LLM revises. Loop until valid or 5 attempts reached.

**Your answer:** ________________

---

**Reveal:** **Evaluator-optimizer** (or validation-retry). Generator (extractor) + evaluator (schema validator); feedback loop; bounded revision. [Capstone 1](../../../09-capstones/c1-structured-extraction/) does this.

---

### Scenario 6: Multi-Stage Code Pipeline

> A pull request is submitted. Stage 1: parse code & lint. Stage 2: security scan. Stage 3: performance review. Each stage sees the prior output; if stage 2 finds issues, stage 3 still runs. Final: summary. All steps are pre-defined.

**Your answer:** ________________

---

**Reveal:** **Prompt chaining** (static DAG). Steps are known upfront; each processes prior output. Gates might exist (e.g., "block merge if critical security issue"), but the sequence is fixed. [Capstone 4](../../../09-capstones/c4-cicd-review/) implements this.

---

## 7. Anti-Patterns & Common Mismatches

Learn the traps. They're in the [anti-patterns.md](../../../01-meta/anti-patterns.md) cheatsheet; here's how they apply:

### A. "Agentified" Workflow â€” Using an agent when steps are known

**Pattern:** "Let the model decide" even though you know the steps.

**Penalty:** 5â€“10Ã— cost, unpredictable latency, hard to debug, non-deterministic control flow.

**Fix:** Use prompt chaining if steps are pre-known. Reserve agent for genuinely open-ended tasks.

**Reference:** [Anti-pattern #6](../../../01-meta/anti-patterns.md#domain-1---agentic-architecture--orchestration) â€” "Monolithic prompt for a multi-step task" is the flip-side; break it into a workflow.

---

### B. Static Chain When Steps Depend on Prior Output

**Pattern:** Pre-script a sequence like "step 1 â†’ step 2 â†’ step 3" but step 2's input is "determine what step 3 should be."

**Penalty:** Step 3 is garbage because you didn't let the model re-plan.

**Fix:** Use **orchestrator-workers** if decomposition is dynamic. Let the model decide step 3 based on step 2's results.

**Reference:** [Lesson 4.8](./04-parallelism-and-decomposition.md) â€” "chained vs adaptive decomposition".

---

### C. Flat Multi-Agent When Hub-and-Spoke Fits

**Pattern:** All agents see each other; no coordinator.

**Penalty:** Context bleed, token waste, failure cross-contamination, debuggability nightmare.

**Fix:** Designate a coordinator; isolate subagents. [Lesson 4.3](./03-multi-agent-topology.md).

**Reference:** [Anti-pattern #5](../../../01-meta/anti-patterns.md#domain-1---agentic-architecture--orchestration) â€” "Flat multi-agent".

---

### D. Parsing NL to Decide Loop End

**Pattern:** Check `response.lower().find("done") >= 0` to decide if agent should stop.

**Penalty:** Probabilistic; fails randomly; non-deterministic control flow.

**Fix:** Check `stop_reason == "end_turn"`. [Lesson 4.1](./01-agentic-loop-lifecycle.md).

**Reference:** [Anti-pattern #1](../../../01-meta/anti-patterns.md#domain-1---agentic-architecture--orchestration) â€” "Parsing natural-language output to decide when the loop ends".

---

### E. Coordinator Parses NL Output from Subagents

**Pattern:** Coordinator says, "Read subagent response and extract its conclusion."

**Penalty:** Hallucination risk; aggregation is unreliable.

**Fix:** Require subagents to return **structured results** (JSON with error fields, summaries, metadata). [Lesson 4.3](./03-multi-agent-topology.md), section 4.

**Reference:** [Anti-pattern #4](../../../01-meta/anti-patterns.md#domain-1---agentic-architecture--orchestration) â€” "Coordinator parses NL output from subagents".

---

### F. Arbitrary Iteration Cap as Primary Stop Logic

**Pattern:** "Stop at 25 iterations" without a real stopping criterion.

**Penalty:** Tasks that truly need 26 iterations silently fail. Unpredictable behavior in production.

**Fix:** Primary stop: `stop_reason`. Cap is a **safety net** only (runaway protection). [Lesson 4.1](./01-agentic-loop-lifecycle.md).

**Reference:** [Anti-pattern #2](../../../01-meta/anti-patterns.md#domain-1---agentic-architecture--orchestration) â€” "Arbitrary iteration caps as the primary stopping mechanism".

---

## 8. Further Reading

- **Anthropic's source material:** ["Building Effective Agents"](https://www.anthropic.com/research/building-effective-agents) â€” Defines workflows, agents, the five patterns, and best practices (December 2024).
- **Our curriculum:**
  - [Lesson 4.1](./01-agentic-loop-lifecycle.md) â€” Agentic loop lifecycle & `stop_reason`.
  - [Lesson 4.2](./02-in-loop-reliability.md) â€” Anti-patterns: NL termination, arbitrary caps.
  - [Lesson 4.3](./03-multi-agent-topology.md) â€” Hub-and-spoke vs flat (orchestrator-workers in Anthropic's terms).
  - [Lesson 4.8](./04-parallelism-and-decomposition.md) â€” Task decomposition: chained vs adaptive.
  - [Lesson 4.10](./05-hooks-and-enforcement.md) â€” PostToolUse hooks for deterministic guardrails.
- **Capstones:**
  - [C1](../../../09-capstones/c1-structured-extraction/) â€” Validation-retry (evaluator-optimizer).
  - [C2](../../../09-capstones/c2-support-agent/) â€” Support agent with routing & escalation.
  - [C3](../../../09-capstones/c3-codegen-workflow/) â€” Prompt chaining + evaluator-optimizer (plan â†’ implement â†’ review).
  - [C4](../../../09-capstones/c4-cicd-review/) â€” Prompt chaining in a CI/CD pipeline.
  - [C5](../../../09-capstones/c5-research-system/) â€” Orchestrator-workers (lead + parallel researchers).
  - [C6](../../../09-capstones/c6-dev-productivity/) â€” Routing + orchestrator-workers (DeveloperLead).

---

## 9. Key Takeaways

- **Workflow:** You orchestrate; control flow is code.  
- **Agent:** Model orchestrates; control flow emerges from reasoning.  
- **Start at Tier 1** (single LLM call). Move to Tier 2 (workflow) or Tier 3 (agent) only when justified.  
- **Five patterns:** Prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer. Master them; they compose.  
- **Agents are for open-ended tasks.** If you can pseudo-code the steps, use a workflow.  
- **Stop criterion:** Primary = `stop_reason`. Cap = safety net.  
- **Context isolation** in orchestrator-workers (hub-and-spoke) is the scale move.  
- **Mapped to Anthropic:** This lesson translates their vocabulary to ours. Exams may use either term; you must recognize both.

---

## 10. Copilot Drill

> You're designing a system to "analyze a GitHub issue and propose a fix." The issue might be a one-liner or a novel. You don't know if the fix is 1 file or 50 files. You don't know if it's a bug, missing feature, or refactoring. **Pick the pattern. Justify. Identify a subagent topology (if any). What model for the orchestrator? What for workers?**

---

Next â†’ [Lesson 4.1 â€” Agentic Loop Lifecycle & `stop_reason`](./01-agentic-loop-lifecycle.md)
```

---

## Summary

I've created **Lesson 4.0 â€” Workflow Patterns**, a comprehensive 750+ line lesson that serves as the foundational taxonomy before the numbered lessons. The file includes:

âœ… **Section 1:** Two definitions (Workflow vs Agent) with CS adjacency (compile-time vs run-time dispatch)  
âœ… **Section 2:** Three-tier escalation ladder (Tier 1: single call â†’ Tier 2: workflow â†’ Tier 3: agent)  
âœ… **Section 3:** All five Anthropic patterns with ASCII diagrams:
   - Prompt chaining (C3, C4 refs)
   - Routing (C2, C6 refs)
   - Parallelization: sectioning & voting (C5, C4 refs)
   - Orchestrator-workers (C5, C6 refs)
   - Evaluator-optimizer (C1, C3 refs)

âœ… **Section 4:** Agent vs workflow trade-offs; stop criteria (anti-patterns #1, #2)  
âœ… **Section 5:** Mapping table (Anthropic â†” our naming)  
âœ… **Section 6:** Six exam scenarios with reveals  
âœ… **Section 7:** Six anti-patterns with canonical numbers (#1, #2, #4, #5, #6) + fixes  
âœ… **Section 8:** Further reading with internal/external cross-refs  
âœ… **Section 9:** Key takeaways  
âœ… **Section 10:** Copilot drill  

**Style:** Matches existing lessons (headers, blockquotes, ASCII diagrams, "CS adjacency" callouts, "Exam rule of thumb" callouts, heavy cross-references).

Copy the markdown above to the specified path to complete the task.

> A user asks: "What are the three most recent papers on transformer efficiency, and synthesize their core claims?" The lead must decide what to search, run N searches in parallel, gate on citation quality, then synthesize.

**Your answer:** ________________

---

**Reveal:** **Orchestrator-workers + Parallelization (sectioning) + Evaluator-optimizer**. The lead dynamically decides what to search (orchestrator-workers); subagents run in parallel (sectioning); citations are gated before synthesis (evaluator-optimizer in spirit). This is the [Capstone 5 — Research System](../../../09-capstones/c5-research-system/) pattern: real systems often compose patterns.

---

### Scenario 5: Invoice Extraction

> A vendor mails 5,000 invoices in PDF. For each: extract structured fields (date, amount, line items). If line items don't sum to the total, re-prompt the model with a specific correction; otherwise persist.

**Your answer:** ________________

---

**Reveal:** **Evaluator-optimizer** (per invoice) wrapped in a deterministic batch loop. The validation gate IS the evaluator (programmatic, not LLM); the model is the optimizer. [Capstone 1 — Structured Extraction](../../../09-capstones/c1-structured-extraction/) is exactly this. Note: the outer loop over 5,000 invoices is plain code, not an agent.

---

### Scenario 6: Resolve a Customer's Refund

> "Customer asks for a  refund on a damaged order. The agent must verify the account, check the policy, decide whether to issue or escalate, and respond — handling whatever sub-cases come up."

**Your answer:** ________________

---

**Reveal:** **Agent** (with PostToolUse hooks for the refund cap). The steps are not pre-scripted — verification might succeed or fail, the policy might apply or not, escalation might or might not be needed. Model-directed control flow. [Capstone 2 — Support Agent](../../../09-capstones/c2-support-agent/) implements this with refund-cap hooks as the safety rail.

---

## 7. Anti-Patterns & Common Mismatches

The most common (and expensive) architecture mistakes are using the **wrong tier or pattern** for the task.

### 7.1 "Agentified" workflow — using an agent when steps are known

**Symptom:** A loop where every iteration follows the same script (plan → implement → review). Cost: 3× the tokens, non-deterministic latency, harder to debug than a chained workflow would have been.

**Fix:** Lift control flow into your code (prompt chaining or orchestrator-workers). Anti-pattern adjacent to [AP 6 — Monolithic prompt](../../../01-meta/anti-patterns.md) — same root cause (failure to decompose at the right granularity).

### 7.2 Static chain when steps depend on prior output

**Symptom:** A fixed 5-step DAG, but step 3 sometimes needs to skip ahead to step 5, or loop back to step 2. The static DAG can't express this without sprawling conditionals.

**Fix:** Use **orchestrator-workers** — let an LLM decide the next worker call based on the prior output. Trade determinism for flexibility; gate the orchestrator with hooks and budgets.

### 7.3 Single monolithic prompt where task has natural decomposition

**Symptom:** A 4,000-word system prompt that tries to do classification + extraction + summarization + review in one call. Accuracy collapses; failures are unattributable.

**Fix:** **Prompt chaining**, one LLM call per concern. This is [AP 6 — Monolithic prompt](../../../01-meta/anti-patterns.md) in its purest form.

### 7.4 Flat multi-agent when hub-and-spoke fits

**Symptom:** Three peer agents pass messages to each other; context bleeds; debugging is impossible. Token cost balloons.

**Fix:** **Orchestrator-workers** (hub-and-spoke). One coordinator dispatches, subagents return structured results. This is [AP 5 — Flat multi-agent](../../../01-meta/anti-patterns.md).

### 7.5 Iteration cap as primary termination signal

**Symptom:** Loop runs for `25` iterations even when the model would have stopped at iteration 4. Or worse — loop terminates at the cap silently, ships incomplete output.

**Fix:** Use `stop_reason == "end_turn"` as the primary signal; iteration cap is a SAFETY NET that should rarely fire. This is [AP 2 — Iteration cap as primary](../../../01-meta/anti-patterns.md).

### 7.6 NL parsing of "done"

**Symptom:** Code does `if "complete" in response_text: break`. The model says "I'll complete this now" and the loop exits prematurely.

**Fix:** Trust `stop_reason`, not text content. This is [AP 1 — NL parsing of stop](../../../01-meta/anti-patterns.md).

---

## 8. Further Reading & Cross-References

### External

- **Anthropic — "Building Effective Agents"** (Dec 2024).
  <https://www.anthropic.com/research/building-effective-agents>.
  The source for the workflow-pattern taxonomy in this lesson.
- **Anthropic — "Effective Context Engineering for AI Agents"**.
  Pairs with this lesson's "what to pass between coordinator and subagent" guidance.
- **Anthropic SDK / Tool use docs**. The mechanics of `stop_reason`,
  `tool_use` content blocks, and `tool_choice`.

### Internal — pattern implementations

| Pattern | Lesson | Capstone |
|---|---|---|
| Prompt chaining | [4.8 — Task decomposition](./04-parallelism-and-decomposition.md) | [C3 codegen](../../09-capstones/c3-codegen-workflow/), [C4 CI/CD](../../09-capstones/c4-cicd-review/) |
| Routing | This lesson §3.2 | [C2 support](../../09-capstones/c2-support-agent/), [C6 dev productivity](../../09-capstones/c6-dev-productivity/) |
| Parallelization (sectioning) | [4.4 — Parallelism](./04-parallelism-and-decomposition.md) | [C5 research](../../09-capstones/c5-research-system/) |
| Parallelization (voting) | [4.4 — Parallelism](./04-parallelism-and-decomposition.md) | [C4 CI/CD multi-pass](../../09-capstones/c4-cicd-review/) |
| Orchestrator-workers | [4.3 — Multi-agent topology](./03-multi-agent-topology.md) | [C5 research](../../09-capstones/c5-research-system/), [C6 dev](../../09-capstones/c6-dev-productivity/) |
| Evaluator-optimizer | [4.2 — In-loop reliability](./02-in-loop-reliability.md) | [C1 extraction](../../09-capstones/c1-structured-extraction/), [C3 codegen](../../09-capstones/c3-codegen-workflow/) |

### Internal — supporting concepts

- [Lesson 4.1 — Agentic loop lifecycle](./01-agentic-loop-lifecycle.md) — the `stop_reason` mechanics.
- [Lesson 4.2 — In-loop reliability](./02-in-loop-reliability.md) — retries, backoff, idempotency.
- [Lesson 4.5 — Hooks & enforcement](./05-hooks-and-enforcement.md) — agent blast-radius mitigation.
- [Module 03 — Tools & MCP](../../04-tools-and-mcp/) — ACI design (the model side of agentic systems).
- [01-meta/anti-patterns.md](../../01-meta/anti-patterns.md) — the 18 canonical anti-patterns.

---

## 9. Key Takeaways

1. **Workflow vs Agent is the most important architectural decision.** Workflows = your code controls flow; Agents = the model controls flow.
2. **Escalate up the tier ladder, not down.** Start with one LLM call; add workflow only when it helps; reach for an agent only when you must.
3. **Five named patterns cover ~90% of real systems.** Prompt chaining, routing, parallelization (sectioning + voting), orchestrator-workers, evaluator-optimizer.
4. **Production systems compose patterns.** A research system is orchestrator-workers + parallelization + evaluator-optimizer. Recognise the components.
5. **Agents need real stopping criteria, not iteration caps.** `stop_reason == "end_turn"` + budgets + hooks. Iteration cap is only a safety net.
6. **Tool design (ACI) is the other half of agentic systems.** See [Module 03 L3.1 §12 — ACI](../../04-tools-and-mcp/lessons/01-tool-design-principles.md#12-aci--agent-computer-interface).
