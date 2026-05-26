# Lesson 1.4 — The Claude Model Family (Opus / Sonnet / Haiku)

> **Objective:** Pick the right model for the right job. The exam tests
> _judgement_, not trivia — but knowing the family's shape makes that
> judgement automatic.

---

## 🔑 Opening scenario

> _"You're designing a research agent: one **coordinator** dispatches many
> **investigator subagents** to read pages and extract facts. The
> coordinator synthesizes. Which model goes where, and why?"_

---

## 1. The family, at a glance

Anthropic ships Claude in three families per generation. Names evolve;
**capabilities and trade-offs do not**:

| Tier       | Optimized for                                            | Typical use                                                              |
| ---------- | -------------------------------------------------------- | ------------------------------------------------------------------------ |
| **Opus**   | Hardest reasoning, multi-step planning, nuanced writing  | Critical decisions, complex syntheses, rare edge cases                   |
| **Sonnet** | The default workhorse: strong reasoning at moderate cost | Most production tasks: chat, structured output, coding                   |
| **Haiku**  | Speed and price; smaller but increasingly capable        | High-volume classification, routing, simple extraction, subagent legwork |

The exam will rarely name a specific version. It will describe a workload
and ask you to pick. The _shape_ of the decision is:

```
expensive ←────── reasoning depth ──────→ cheap
                   accuracy bar
                   latency budget
                   volume
```

---

## 2. The decision matrix

A short, exam-friendly decision matrix:

| Signal                                    | Push toward             |
| ----------------------------------------- | ----------------------- |
| High volume, narrow task, simple schema   | Haiku                   |
| Strict latency budget (sub-second p95)    | Haiku                   |
| Cost ceiling per request                  | Haiku → Sonnet          |
| Multi-step planning, tool orchestration   | Sonnet → Opus           |
| Multi-document synthesis with provenance  | Opus                    |
| Creative writing with brand voice         | Sonnet (Opus if budget) |
| Coordinator role in a hub-and-spoke agent | Sonnet/Opus             |
| Subagent doing focused lookup             | Haiku                   |

This last row is **exam-critical**. The pattern: **expensive coordinator +
cheap subagents** (Module 04). You delegate cheap, repetitive legwork to
Haiku; the coordinator (Sonnet/Opus) does the strategic thinking with the
_results_ in context.

> **SWE adjacency — right-sizing infrastructure.** Same reasoning as
> picking instance types in cloud: don't run your batch ETL on a GPU box.
> Don't run a Haiku-bar task on Opus. The exam phrases this as "tool
> distribution" / "model routing".

---

## 3. Solving the opening scenario

Research agent, hub-and-spoke:

- **Coordinator** = Sonnet (default) or Opus (if synthesis is gnarly).
  Reasons: it needs to plan, decide which sources to investigate, route
  subagent results, synthesize with provenance.
- **Investigators** = Haiku. Each one does a focused job ("extract the 3
  key facts from this URL"), is cheap and fast, and is _replaceable_ — you
  spawn 20 of them in parallel.

Resulting architecture:

```
        ┌──────────────────────┐
        │  Coordinator (Sonnet)│
        └────────┬─────────────┘
                 │  Task(...)
   ┌─────────────┼─────────────┐
   ▼             ▼             ▼
 Haiku         Haiku         Haiku
 subagent      subagent      subagent
```

Cost intuition: 20 Haiku calls (each ~few cents) + 1 Sonnet synthesis
(maybe a quarter dollar) is far cheaper than 1 monolithic Opus call doing
all 20 jobs sequentially in one big prompt — and the parallelism collapses
wall time.

This is the **multi-agent research scenario** (exam Scenario 3) in a single
diagram. You'll build it as Capstone 5.

---

## 4. Cost intuition refresher

From Lesson 1.2's toy prices:

| Model      | $/M input | $/M output |
| ---------- | --------- | ---------- |
| Opus       | 15.00     | 75.00      |
| Sonnet 4.5 | 3.00      | 15.00      |
| Haiku      | 0.80      | 4.00       |

So a Haiku call is ~4× cheaper than Sonnet, ~20× cheaper than Opus, on
both axes. For high-volume systems this dominates.

---

## 5. Other selection signals

**Tool use quality.** All Claude tiers support tools, but more complex tool
arguments (deeply nested JSON, large schemas) lean Sonnet/Opus. If your
tools are simple (search/lookup), Haiku is often fine.

**Long-context.** Even Haiku handles 200K tokens, but quality on _deep_
reasoning across that whole window favors Sonnet/Opus. Don't pay Opus
prices just to read a single 50-page PDF — pay them when the _reasoning
across_ that PDF is the hard part.

**Refusals and policy.** All tiers share Anthropic's safety policies; the
_reasoning quality about gray-area cases_ favors larger models.

**Streaming.** Same support across the family. Don't pick a model based on
streaming features — the SDK is uniform.

---

## 6. The "use Opus for everything" anti-pattern

This is one of the most common production mistakes. Symptoms:

- Monthly bill 5–10× higher than budgeted.
- p95 latency in the tens of seconds for tasks that should be <1s.
- Engineers stop iterating because each test costs them money.

The fix isn't "downgrade everything to Haiku" — that swings the pendulum
the other way. The fix is a **routing layer**:

1. Run an eval on a labeled sample with all three tiers.
2. Plot accuracy and cost per call.
3. Pick the cheapest tier that clears your accuracy bar; cascade upward on
   low confidence (Module 07).

> **CS adjacency — performance budgets.** Web teams set a performance
> budget (e.g., LCP < 2.5s) and every PR must respect it. LLM teams should
> set a _cost budget_ (¢/call) and an _accuracy floor_ (F1 > 0.9) and every
> model swap is judged against both. This is also Domain 5 territory
> (reliability metrics per document type).

---

## 7. Mini-exercise

Pick a tier for each, justify in one sentence:

1. Real-time classification of inbound support tickets into 12 buckets,
   100k/day.
2. Drafting board-meeting talking points from a quarterly metrics deck.
3. Writing a Python migration script from one ORM to another.
4. Subagent that reads one Wikipedia page and returns the 5 most-relevant
   sentences for a parent research question.
5. A 4-hour autonomous SRE-style agent investigating a production incident
   using logs, traces, and runbooks.

(Reference answers in [`exercises/README.md`](../exercises/README.md).)

---

## 8. Copilot drill

Paste into Copilot Chat:

```
You are a Claude model-selection consultant. For each scenario I give you,
answer with:
- Recommended tier (Opus / Sonnet / Haiku)
- One-sentence justification
- One sentence on when you'd swap upward or downward

S1: Customer-support chat with policy lookups and refund handling.
S2: Nightly bulk PII redaction over 5M log lines.
S3: Producing weekly competitor-research briefings.
S4: Generating unit tests for a Python codebase as part of CI.
S5: A coordinator agent that plans 5–10 subagent calls per session.
```

Compare with your mental model. Where you disagree with Copilot, write
down the trade-off in `notes-from-me.md`.

---

## 9. Anti-patterns this lesson kills

- "Pick the biggest model to be safe." → Right-size by eval, not gut.
- "Use Haiku because it's cheap." → Only if it clears the accuracy bar.
- "Coordinator and subagents should be the same model." → Usually no;
  cheap-and-many subagents + smarter coordinator is the canonical pattern.
- "Pin the family but not the version." → Versions ship with behavior
  changes. Pin the version for reproducibility.

---

## 10. Glossary additions

**Opus, Sonnet, Haiku, model routing, cascading models, performance
budget, cost budget, version pinning.**

Next → [Lesson 1.5: The Messages API contract (mocked)](./05-messages-api-contract.md)
