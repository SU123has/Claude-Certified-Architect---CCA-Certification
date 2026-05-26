# Lesson 6.1 — Context positioning & the cost of summarization

**Sub-lessons folded in:** 6.1 (progressive summarization risks &
"lost in the middle"), 6.2 (positioning, "case facts" blocks,
trimming tool outputs).

> **Scenario (predict before reading).** You're building a contract-
> review assistant. Each contract is 40-60 pages. You stuff the
> whole document into the prompt and ask Claude to "list all
> indemnification clauses." It misses the one buried on page 28 —
> the _most important one_ for this deal. What went wrong, and how
> do you redesign the prompt so the critical clauses are reliably
> attended to? _Answer at the bottom._

---

## 1. The context window is not flat

Two empirical results dominate the design of any system that puts
"a lot of text" in front of an LLM:

1. **"Lost in the middle" (Liu et al., 2023; replicated since).**
   Across long contexts, accuracy at retrieving a single fact is
   highest when the fact is near the **beginning** or **end** of
   the prompt. The middle is a cognitive valley.
2. **Recency-weighted attention.** Recent tokens (end of prompt)
   exert disproportionate influence on the next-token
   distribution. A clause at position 0 is _less_ influential than
   a clause at position N-1, all else equal.

Concrete consequence: **where you put a fact matters as much as
whether you included it**. Token count is necessary but not
sufficient — _position_ is part of the contract.

```mermaid
graph LR
    A[System prompt] --> B[Tool definitions]
    B --> C[Case facts<br/>verbatim]
    C --> D[Background / sources<br/>summarized]
    D --> E[Recent turns]
    E --> F[Current question]
    F --> G[Model attention →]
```

The **floor and the ceiling** of the prompt are premium real
estate. The middle is the cheap seats. Position your most
operationally-critical content where the model will reliably read
it.

## 2. Summarization is lossy compression — and not the safe kind

Modern agentic systems lean on **progressive summarization**:
collapse old turns and tool outputs into shorter summaries to keep
the running context within budget. This is necessary. It is also
**dangerous in a specific way**: summarization is lossy compression,
but unlike audio or video compression, _you don't see what was
lost._

The exam-trap question is: "you summarized 6 turns into a
paragraph, and the user later asks about a detail from turn 3. The
model gives a confidently wrong answer. Why?"

Because the detail wasn't in the summary, and the model has no
_signal that it's missing_ — it just answers from whatever is
present. Compared to refusing or asking "I don't remember that
specifically", confident wrongness is the worst outcome.

### Categories of summarization risk

| Risk                        | Example                                                            | Mitigation                                                  |
| --------------------------- | ------------------------------------------------------------------ | ----------------------------------------------------------- |
| **Detail erasure**          | "Customer confirmed receipt of damaged item" → loses serial number | Keep IDs / numbers / dates **verbatim** in a "facts" block  |
| **Negation flip**           | "Customer is NOT eligible" → "Customer is eligible"                | Preserve negations explicitly; flag negation-bearing claims |
| **Quantifier softening**    | "Must not exceed 100" → "should be around 100"                     | Keep regulatory / numeric clauses verbatim                  |
| **Modality collapse**       | "We may consider" → "We will"                                      | Preserve modal verbs (may/must/shall/should)                |
| **Source attribution loss** | "Per regulation X" → just the rule, source dropped                 | Keep `(source: ...)` tags after every summarized claim      |

The general principle: **summarization is for periphery, not for
the operationally-critical core**.

## 3. The "case facts" block pattern

The reliable design pattern for long-document or long-history work
is a **two-tier context**:

1. **Verbatim core** — short, structured, hand-extracted facts.
   Numbers, names, IDs, dates, quotes. Kept word-for-word. Lives
   near the _top_ (and optionally repeated at the bottom).
2. **Summarized periphery** — narrative background, prior
   discussion, tool outputs older than N turns. Compressed.
   Lives in the middle.

```python
system_prompt = f"""\
You are a contract-review assistant.

## CASE FACTS (verbatim — do not paraphrase)
- Counterparty: Acme Corp (EIN 12-3456789)
- Effective date: 2026-04-01
- Total value: USD 4,250,000
- Termination clause: §14.3 (90-day notice, no cause required)
- Indemnification cap: USD 1,000,000 (§9.2)
- Governing law: Delaware

## BACKGROUND (summarized)
{summarized_history_and_prior_correspondence}

## CURRENT QUESTION
{user_question}
"""
```

This pattern survives summarization because **the facts block
itself is never summarized**. The model sees the critical
identifiers on every turn, in a high-attention position.

## 4. Trimming tool outputs

Tool outputs (search results, file reads, API responses) are the
#1 source of context bloat in agent loops. Two principles:

1. **Truncate before injection.** A `search` tool that returns 50KB
   of HTML should pre-process: extract the relevant snippet, drop
   navigation chrome, keep ≤2KB. Do this in the **tool**, not in
   the prompt.
2. **Keep tool outputs in their place.** A tool result from turn 3
   should not be repeated in turn 12. The assistant block of turn 3
   already references it; the model can re-call the tool if needed.

Anti-pattern: stitching all prior tool outputs into the system
prompt "for reference". You're paying input tokens every turn for
data the model already consumed.

## 5. Position-aware prompt budgets

A practical budget allocation for a 200K-context system at steady
state:

| Section                      | Target % | Lives          | Position policy               |
| ---------------------------- | -------- | -------------- | ----------------------------- |
| System prompt (instructions) | 1-2%     | Stable         | Top, cached                   |
| Tool definitions             | 1-3%     | Stable         | Top, cached                   |
| Case facts (verbatim)        | 1-5%     | Updated rarely | Top + sometimes bottom        |
| RAG / retrieved context      | 30-50%   | Per-turn       | Middle (rank highest at ends) |
| Conversation history         | 20-40%   | Grows          | Middle (oldest summarized)    |
| Current user turn            | <1%      | Per-turn       | Bottom                        |
| Headroom for response        | 10-15%   | -              | -                             |

Two implementation rules that follow:

1. **Stable content lives at the top** so prompt caching (M03)
   actually works.
2. **Within retrieved chunks, rank-order matters.** The top-3 BM25
   hits go at the _ends_ of the retrieved block; weaker hits in
   the middle. Same lost-in-the-middle logic.

## 6. Mini-exercise

Predict where you'd put each item, and why:

1. The current user question.
2. A 200-line stack trace from a tool call two turns ago.
3. The customer ID `C-91482`.
4. A summary of the last 40 turns.
5. The instruction "always cite sources for factual claims."

Compare with [exercises/README.md → E6.1](../exercises/README.md#e61).

## 7. Copilot drill

> _"Here is my system prompt (paste). It's ~3,000 tokens. Critique
> on three axes: (a) is anything in the verbatim core that should
> be summarized? (b) is anything summarized that should be
> verbatim? (c) is the position-policy right — top/middle/bottom?
> Rewrite, marking each section with a one-line justification."_

## 8. Scenario answer

The indemnification clause on page 28 was in the _middle_ of the
prompt — the cognitive valley. Even with a 200K-token window, the
model under-attends to mid-prompt content.

**Fix:** don't dump the contract. Pre-process: extract candidate
indemnification clauses with regex or a cheap sub-call, place
them at the **top** of the prompt as a verbatim "Indemnification
clauses (literal)" block, and ask Claude to analyze that block.
The full contract becomes a fallback the model can re-read via a
`get_contract_section(page)` tool, not a context-window dump.

This is the **case-facts** pattern with retrieval doing the
pre-extraction. It's the design that consistently wins contract /
regulatory / clinical use cases.

## 9. Key takeaways

- The context window has a **floor, ceiling, and a middle valley**.
- Operationally-critical content lives **verbatim near the top**.
- Summarization is for **periphery**, never the core.
- Summarization risks: detail erasure, negation flip, quantifier
  softening, modality collapse, source loss.
- **Trim tool outputs in the tool**, not in the prompt.
- Position-aware budgets enable both correctness _and_ cache hit
  rate.
