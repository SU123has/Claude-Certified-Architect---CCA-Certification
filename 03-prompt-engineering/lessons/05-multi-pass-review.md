# Lesson 2.5 — Multi-Pass Review & Judge Patterns

> **Time:** ~30 min · **Covers:** sub-lesson 2.9 of the module README.
>
> One LLM call is a _draft_. Two LLM calls is a _workflow_. The classic
> patterns: drafter+reviewer, judge, and panel — and the surprising fact
> that **separate sessions are usually better than the same session**.

---

## 1. Why one call isn't enough

A single LLM call is biased by:

- Its own first attempt. Once Claude has written _anything_, asking it to
  re-evaluate in the same turn anchors it to its own answer.
- The framing of the user prompt (priming).
- The implicit "be helpful, ship something" objective. The model rarely
  says "this is wrong, throw it out."

For high-stakes outputs — code, legal/medical summaries, policy decisions,
agent-generated plans — running **two passes** dramatically improves
quality. The cost is exactly 2× (or less, if the reviewer pass is shorter
or runs on Haiku).

---

## 2. Pattern A — Drafter + Reviewer (sequential, separate sessions)

```
draft  = drafter_model.create(...)            # Call 1: produce
review = reviewer_model.create(               # Call 2: critique
    system=REVIEWER_SYSTEM,
    messages=[{"role": "user",
               "content": REVIEW_PROMPT.format(draft=draft.text)}],
)
```

**Crucial:** the reviewer call is a **fresh `messages` list**. The
reviewer does _not_ see the drafter's `system` prompt, conversation
history, or chain-of-thought. It sees only the _output_.

### Why separate sessions

- **Independence of judgment.** If the reviewer inherits the drafter's
  context, it inherits the drafter's bias and is much more likely to
  rubber-stamp.
- **Reduced context size.** Reviewer is cheaper; sometimes runs on a
  smaller model.
- **Tighter security boundary.** The reviewer can't be "talked into"
  approval by something earlier in the conversation.

> **CS/statistics adjacency.** Two opinions are only worth more than one
> if they're (somewhat) **independent**. Same-session review violates
> independence; separate-session review approximates it. Same idea as
> "don't run two regressions on the same data and average them."

### Reviewer system-prompt template

```text
You are a strict reviewer. You receive a candidate ANSWER produced by
another model in response to a TASK. You must:

1. Decide if the ANSWER meets the CRITERIA listed below.
2. For each criterion: PASS / FAIL with a one-line reason.
3. Output the final verdict: ACCEPT or REJECT.
4. If REJECT, list the changes required.

You may NOT rewrite the answer yourself. You may not soften your
judgment to be polite. Use the `record_review` tool.

CRITERIA:
- <criterion 1>
- <criterion 2>
- ...

TASK:
<the original task description, ideally verbatim>

ANSWER:
<<<ANSWER>>>
{draft_text}
<<<END_ANSWER>>>
```

Notes:

- The reviewer is in a **different** session, so its `system` can be very
  different — it's a _reviewer_ persona, not a _helpful assistant_.
- The reviewer must produce **structured output** (use a tool, L2.3).
  Otherwise its verdict is hard to act on automatically.
- "You may not rewrite" prevents the reviewer from quietly fixing things
  — its job is to _grade_, not to be a second drafter.

---

## 3. Pattern B — LLM-as-Judge (pairwise / pointwise)

Same shape as drafter+reviewer, but the _output_ is a comparison or score:

- **Pointwise:** "Rate this answer 1-5 on relevance and 1-5 on accuracy."
- **Pairwise:** "Here are two candidate answers, A and B. Which better
  satisfies the criteria?"

Used to:

- Pick the best of N candidates (`temperature > 0`, generate 5 drafts,
  judge them, take the winner — known as "best-of-N sampling").
- Evaluate prompt changes in CI (regression-detect).
- Generate preference data (for fine-tuning, though we don't fine-tune
  Claude).

### Judge biases the exam may probe

| Bias                | What it is                                                  | Mitigation                                              |
| ------------------- | ----------------------------------------------------------- | ------------------------------------------------------- |
| **Position**        | Judges prefer whichever option appears _first_ (or _last_). | Run twice with order swapped; require both to agree.    |
| **Verbosity**       | Judges prefer the longer answer regardless of quality.      | Specify length criteria; or anonymize length.           |
| **Self-preference** | A judge prefers its own model's outputs.                    | Use a different model class (or, if not, normalize).    |
| **Anchoring**       | Earlier criteria sway later ones if listed in order.        | Randomize order; or score independently then aggregate. |

The mitigation pattern shared across all of these: **structure** the
judgment + **average across permutations**.

---

## 4. Pattern C — Panel / consensus

When the cost is justified, run **N independent reviewers** and require
consensus (majority, or unanimous):

```
verdicts = parallel([judge(draft) for _ in range(3)])
# Accept iff 2 of 3 ACCEPT.
```

Notes:

- The N judges should differ in _something_: different model, different
  temperature, different prompt phrasing. Otherwise you're just paying 3×.
- "Voting" is a noisy aggregator; consider weighting by confidence.
- This is the basic engine of **self-consistency** decoding for reasoning
  tasks (Wang et al., 2022).

---

## 5. Pattern D — Refinement loop

```
draft   = drafter(task)
for _ in range(MAX_REFINEMENTS):
    review = reviewer(task, draft)
    if review.verdict == "ACCEPT":
        return draft
    draft = drafter(task, prev_draft=draft, feedback=review.required_changes)
return draft  # or escalate
```

This is the **drafter+reviewer** pattern extended with re-drafts. Bound the
loop (same as L2.4). Most refinement gains are in the first 1-2 passes.

> **Anti-pattern.** "Self-refine in the same conversation": draft + ask
> "is this correct?" + revise — all in one `messages` list. The model is
> anchored to its first answer; the second pass mostly tweaks wording.
> Use _separate sessions_.

---

## 6. Cost & latency trade-offs

|                    | Cost    | Latency         | Quality improvement (typical) |
| ------------------ | ------- | --------------- | ----------------------------- |
| Single pass        | 1×      | 1×              | baseline                      |
| Drafter + reviewer | ~1.5–2× | 2× (sequential) | substantial on hard tasks     |
| Panel-of-3         | ~3–4×   | 1× (parallel)   | small over reviewer-of-1      |
| Refinement (×3)    | ~3–4×   | 3× (sequential) | diminishing past pass 2       |

Rules of thumb:

- For _evals_ (offline), spend liberally on judges.
- For _production_, use a cheap reviewer model (Haiku) reviewing a
  Sonnet/Opus drafter.
- Don't add a reviewer unless your evals show one is needed.

---

## 7. When to use a reviewer pass

Strong candidates:

- Code generation (the reviewer can run tests / static checks).
- Legal/medical/policy outputs (cost of error is high).
- Multi-step agent plans before execution.
- Refusal/safety decisions (a second independent check on borderline cases).

Weak candidates:

- High-volume classification (run evals offline; in production trust the
  drafter).
- Latency-sensitive UX (don't double-latency for a chat reply).
- Trivial extractions where schema validation already catches errors.

---

## 8. Tying back: separation of concerns

A clean two-pass system has three components:

```
                 ┌────────────┐         ┌────────────┐
   Task ────────▶│  Drafter   │ ─draft─▶│  Reviewer  │ ─verdict─▶ Accept / Re-draft
                 └────────────┘         └────────────┘
                       │                       │
                  (Sonnet/Opus)             (Sonnet/Haiku)
                  system: SOLVE             system: GRADE
```

Each call is a pure function of its inputs. Each has its own system prompt,
its own schema, its own observability. They can be tested independently
with `FakeClaudeClient`. They can be model-swapped independently. This is
the **port/adapter** pattern (Module 01 L1.5) applied at the _workflow_
level.

---

## 9. Mini-exercise

For each, propose the right multi-pass pattern. Answers in
[`../exercises/README.md`](../exercises/README.md#e25).

1. A coding assistant that generates Python functions; ~15% are wrong.
2. A medical letter drafter; clinicians complain of factual errors.
3. A FAQ bot that answers 200k tickets/day with 3% wrong-but-confident.
4. A SQL generator that occasionally invents column names.

---

## 10. Copilot drill

> _"I'm building a `draft → review` pipeline for legal summarization.
> Critique my reviewer's system prompt for: independence, structure,
> bias, and gradability. Suggest the JSON Schema for the verdict.
> [paste prompt]"_

Then ask:

> _"What position-bias and verbosity-bias controls do you recommend, and
> how do I verify they're working in CI?"_

---

## 11. Key takeaways

- **Two passes ≫ one** for high-stakes outputs; use **separate sessions**.
- **Drafter + reviewer** is the workhorse pattern.
- **LLM-as-judge** is the offline-eval engine; control for position,
  verbosity, self-preference, anchoring.
- **Panel/consensus** for expensive high-stakes decisions; require
  diversity across panelists.
- **Refinement** loops are useful but bounded; gains taper after pass 2.
- The reviewer must produce _structured_ output and be **forbidden from
  rewriting** the answer.

That's it for Module 02 lessons. **Take Quiz Q2** before doing the
examples; **take Quiz Q3** after.
