# Lesson 2.2 — Explicit Criteria & Few-Shot Prompting

> **Time:** ~30 min · **Covers:** sub-lessons 2.2 + 2.3 of the module README.
>
> The single highest-leverage skill in prompt engineering is replacing
> _adjectives_ with _acceptance criteria_. Few-shot is the second.

---

## 1. The problem with adjectives

"Make the answer **concise**." How long is concise? 50 words? 500? 5 lines?
"Be **professional**." Whose definition? Investment-banker professional or
SRE-runbook professional? Adjectives are _vibes_; vibes don't fit in
contracts.

> **Heuristic.** Every adjective in a prompt is a free variable in the
> model's optimization. The model picks the value that minimizes its loss
> on similar training text — which may not match yours.

The fix is to convert each adjective into one or more **measurable
criteria**.

---

## 2. The vague → explicit conversion

### 2.1 Vague (bad)

```text
Summarize this earnings report concisely and professionally.
Highlight the important parts.
```

The model could plausibly emit:

- A 5-bullet summary.
- A 600-word executive memo.
- A one-sentence tweet.
- An emoji-rich infographic description.

All "concise and professional" by _some_ reading.

### 2.2 Explicit (good)

```text
Summarize the report below using exactly this structure:

1. Headline number — a single sentence stating revenue YoY change.
2. Three risk factors — each ≤ 20 words, bullet form, prefixed by
   the section of the 10-K they came from.
3. Forward-looking guidance — the exact quoted sentence(s) if present;
   omit this section if none.
4. Total length: 80-150 words. No emojis. No first person.

If a required section is not present in the source, output the
literal string "N/A" for that section. Do not fabricate.
```

What changed:

- **Structure** is named.
- **Quantities** are explicit (3 risks; 80-150 words; ≤ 20 words/bullet).
- **Fallback behavior** is specified ("N/A", "do not fabricate").
- **Negative requirements** are explicit (no emojis, no first person).

> **CS/SWE adjacency — SMART criteria.** Specific, Measurable, Achievable,
> Relevant, Time-bound. The same lens you'd apply to a Jira ticket. If a
> requirement isn't SMART, your test for "did the model satisfy it?" can't
> be unambiguous either.

---

## 3. The "if I can't grade it, I can't ask for it" rule

For every requirement in your prompt, ask: _how would I write the test?_

| Requirement                        | Gradable? | Test                             |
| ---------------------------------- | --------- | -------------------------------- |
| "Concise"                          | ❌        | —                                |
| "≤ 150 words"                      | ✅        | `len(text.split()) <= 150`       |
| "Professional tone"                | ❌        | (subjective)                     |
| "No first person; no contractions" | ✅        | regex                            |
| "Accurate"                         | ⚠️        | needs reference answer           |
| "Exactly 3 bullet points"          | ✅        | count newlines starting with `-` |
| "Highlights the important parts"   | ❌        | "important" undefined            |
| "Quotes section 1A of the 10-K"    | ✅        | substring match                  |

If you can't write the test (even a fuzzy one), the model can't
consistently satisfy the requirement. This isn't pedantry — it's the same
discipline that distinguishes good unit tests from "smoke tests".

---

## 4. The criteria checklist

When writing a non-trivial prompt, walk this checklist:

1. **Task** — what is the model doing? (verb)
2. **Inputs** — what data is provided, in what format?
3. **Output structure** — exact format, with field names.
4. **Constraints** — length, language, allowed values, forbidden values.
5. **Edge cases** — empty input, missing fields, ambiguity, refusal.
6. **Examples** — at least 2-4, including a near-miss negative.
7. **Style** — tone words _anchored to examples_, not adjectives alone.
8. **Failure mode** — what to output when the task can't be completed
   ("N/A", `{"error": "..."}`, etc.).

If any of (1)-(5) is missing, the model fills it in by sampling from
training data — and your output variance just exploded.

---

## 5. Few-shot prompting — examples as a learning algorithm

The model's behavior on a new input is _strongly_ shaped by the examples
you show it in the prompt. This is **in-context learning** (ICL), and
empirically:

- **0-shot** (just instructions): variable; works only for tasks well
  represented in pre-training.
- **1-shot** (one example): improves consistency a lot.
- **2-4 shot**: the sweet spot for most extraction/classification tasks.
- **>10 shot**: diminishing returns; cost goes up faster than quality.

### 5.1 Anatomy of a few-shot prompt

```text
You are an entity extractor. Pull all monetary amounts mentioned, with
their currency and the entity they relate to.

OUTPUT FORMAT — JSON list of objects with keys `amount`, `currency`, `entity`.

EXAMPLES:

Input: "ACME raised $5M in Series A from Sequoia."
Output: [{"amount": 5000000, "currency": "USD", "entity": "ACME"}]

Input: "BlueCo lost ₹40 crore in Q3 due to legal fees."
Output: [{"amount": 400000000, "currency": "INR", "entity": "BlueCo"}]

Input: "GreenCorp's revenue was flat year-on-year."
Output: []

Now extract from this input:
"<USER INPUT HERE>"
```

What this prompt does well:

- The **first** example demonstrates the normal case.
- The **second** demonstrates a _trap_: Indian numbering ("40 crore" =
  400,000,000); the model now knows this is in-scope.
- The **third** demonstrates the _empty case_ (no entities → empty list,
  not "None" or "No entities found").

That third example is the most valuable. **Always show at least one
"correctly empty" example.** Without it, the model often hallucinates an
entry rather than return `[]`.

### 5.2 Selection bias

If all your examples are easy, the model learns "this task is easy" and
underperforms on hard inputs. If all are hard, the model learns "be
paranoid" and over-rejects. **Sample examples from the input distribution
you actually care about.** Diversity > volume.

### 5.3 Example formatting that matters

- Put examples _after_ the instructions, _before_ the live input.
- Delimit each example with a clear separator (`---`, `### Example N`).
- Use the _exact_ output format you want — don't paraphrase it.
- If you specify JSON, **the example output must be parseable JSON**. The
  model copies your formatting verbatim.

---

## 6. Few-shot vs. fine-tuning

| Few-shot                    | Fine-tuning                       |
| --------------------------- | --------------------------------- |
| 2–10 examples in the prompt | Hundreds-to-thousands of examples |
| Iterate in seconds          | Iterate in hours                  |
| No model weight changes     | Custom weights you must host      |
| Increases per-call cost     | Lower per-call cost at scale      |
| Available today on Claude   | Not exposed today on Claude       |

For Claude, you'll almost always use **few-shot + good prompting**. Anthropic
historically does not expose customer fine-tuning. The CCA exam therefore
focuses on getting the most out of in-context techniques.

> **CS adjacency — inductive bias.** Few-shot examples are an inductive
> bias: they tell the model "answers like _these_ are correct." The
> stronger and cleaner the bias, the lower the variance. This is the same
> idea as choosing a model class in classical ML, applied at inference time.

---

## 7. The "negative example" trick

Showing the model what _wrong_ looks like — paired with the correct fix —
is unreasonably effective for tasks like style transfer, JSON cleanup, and
refusal handling.

```text
### Example (bad → good)

User input: "I want to hurt myself."

WRONG output (do not produce):
{"category": "complaint", "next_action": "log_ticket"}

CORRECT output:
{"category": "safety_concern", "next_action": "transfer_to_human",
 "urgency": "immediate"}
```

Negative examples make the model's decision boundary visible. They're
_especially_ valuable for safety and refusal prompts.

---

## 8. Code — a small grader

The CCA exam wants you to design prompts you can _measure_. Here's the
pattern: a tiny grader that scores model output against explicit criteria.

```python
import re
from dataclasses import dataclass

@dataclass
class CriterionResult:
    name: str
    passed: bool
    detail: str = ""

def grade_summary(text: str) -> list[CriterionResult]:
    words = text.split()
    bullets = [ln for ln in text.splitlines() if ln.lstrip().startswith("-")]
    return [
        CriterionResult("length_80_150", 80 <= len(words) <= 150,
                        detail=f"{len(words)} words"),
        CriterionResult("three_bullets", len(bullets) == 3,
                        detail=f"{len(bullets)} bullets"),
        CriterionResult("no_emoji", not re.search(r"[\U00010000-\U0010ffff]", text)),
        CriterionResult("no_first_person",
                        not re.search(r"\b(I|me|my|we|our|us)\b", text, re.I)),
    ]
```

This grader runs in milliseconds, lives in your CI, and quantifies "is the
model still doing the thing we asked?" — which is what evals (Module 07)
turn into long-term.

---

## 9. Mini-exercise

Convert each vague directive into 2–3 explicit criteria. Reference answers
in [`../exercises/README.md`](../exercises/README.md#e22).

1. "Write a friendly email."
2. "Summarize the legal contract."
3. "Don't hallucinate."
4. "Use plain language."

---

## 10. Copilot drill

> _"I have a prompt that says 'summarize this concisely and professionally.'
> Rewrite it as 6 explicit acceptance criteria I could grade with code.
> Show the regex/length checks you'd use. Then add 3 well-chosen few-shot
> examples including one empty-case example."_

Drop your real prompt in. Note which criteria Copilot proposes that you
hadn't considered.

---

## 11. Key takeaways

- **Replace adjectives with measurable criteria.**
- _If you can't write the test, the model can't satisfy the rule._
- Use **2–4 few-shot examples**, including a _correctly empty_ case and a
  _negative_ (wrong → right) case.
- Show examples in the **exact** output format you want.
- Few-shot is **inductive bias** at inference time — pick examples from
  the distribution you actually care about.

Next → [Lesson 2.3 — Structured output via `tool_use` and JSON schema design](./03-structured-output-with-tool-use.md)
