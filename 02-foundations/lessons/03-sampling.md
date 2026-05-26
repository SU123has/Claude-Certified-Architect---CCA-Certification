# Lesson 1.3 — Sampling: Temperature, top_p, and Stop Sequences

> **Objective:** Master the three knobs that turn the model's probability
> distribution into actual text. Each is a one-line exam question waiting
> to happen.

---

## 🔑 Opening scenario

> *"You're shipping a Claude-based JSON extractor for invoices. The PM
> asks: 'Should we set temperature high so it's creative, or low so it's
> accurate?' What's the right answer, and what *other* sampling parameter
> deserves attention?"*

---

## 1. The setting

After every forward pass, the model produces **logits** — a real-valued
score for each token in the vocabulary (~100k entries). Softmax converts
them into a probability distribution:

```
P(token_i) = exp(logit_i / T) / Σ exp(logit_j / T)
```

The _sampling_ step then chooses one token from that distribution. The
three knobs control that choice.

> **CS adjacency — probabilistic systems.** A deterministic system always
> returns the same output for the same input. A probabilistic system has a
> random draw inside `f`. The Anthropic API is probabilistic by default,
> but you can move it arbitrarily close to deterministic with the right
> parameters. Reproducibility in distributed systems often hinges on this:
> log the random seed, freeze the sampler, replay.

---

## 2. Temperature (T)

`temperature` divides the logits _before_ softmax.

- `T = 0` (or near 0) → softmax collapses to **argmax**: pick the single
  most likely token. Deterministic up to library/hardware noise.
- `T = 1` → use the raw distribution.
- `T > 1` → flatten the distribution; more diverse, more "creative".

**Architectural guidance:**

| Use case                                          | Suggested T |
| ------------------------------------------------- | ----------- |
| Structured extraction, classification, code, math | **0.0**     |
| Customer-facing assistants where tone matters     | 0.2 – 0.5   |
| Brainstorming, drafts                             | 0.7 – 1.0   |
| Hallucination labs, "be weird" experiments        | > 1.0       |

> **Exam tip:** When a question describes a _production_, _compliance_, or
> _structured-output_ system, the right temperature is almost always
> `0.0`. Higher-temperature options are usually distractors.

---

## 3. `top_p` (nucleus sampling)

`top_p` keeps only the smallest set of tokens whose cumulative probability
mass ≥ p, then renormalizes and samples from that set.

- `top_p = 1.0` → no truncation; use the full distribution.
- `top_p = 0.9` → discard the long tail of rare tokens.
- `top_p = 0.1` → very tight, almost greedy.

**`temperature` vs `top_p`:** both narrow randomness, but differently:

- `temperature` _reshapes_ the whole distribution.
- `top_p` _truncates_ it.

Most teams **change one or the other, not both**. The Anthropic docs
generally recommend tuning `temperature`. If you set `temperature=0`,
`top_p` is effectively moot (the argmax wins regardless).

---

## 4. `stop_sequences`

A list of strings; if the model emits one, generation stops and `stop_reason`
becomes `"stop_sequence"`. The emitted stop string is _not_ included in the
output (or is truncated to it).

**Why it matters:**

- Cleanly end an answer at a delimiter (e.g., `"\n\nQ:"` so the model
  doesn't hallucinate the next Q/A pair).
- Bound output for parsing pipelines (`"</response>"`).
- Defend against runaway generations in agent loops (rare, but possible).

`stop_sequences` is **deterministic** — the model will stop the moment it
emits one. This is much more reliable than asking it in the prompt to
"please stop at X". Same lesson as Module 04's hooks: _deterministic
mechanisms beat probabilistic ones for hard constraints._

---

## 5. Other related fields (good to recognize)

- **`max_tokens`** — hard ceiling on output. If hit, `stop_reason == "max_tokens"`.
- **`top_k`** (not standard in Anthropic) — keep only the top-k logits.
- **`seed`** — _not_ exposed by Anthropic at the time of writing for the
  Messages API. Don't assume seed-based reproducibility; use `T=0` and pin
  the model version instead.
- **Model version pinning** — different Claude versions can sample
  differently. Pin the _exact_ model string (`claude-sonnet-4-5-20251022`,
  not just `sonnet`) for reproducible behavior.

---

## 6. The "creative" trap (real postmortem)

A team built a code-generator that wrapped Claude with `temperature=0.9`
because the docs example used it. Symptoms:

- Code compiled, but flaky on retry — variable names changed run-to-run.
- Their cache (keyed on prompt) had near-zero hit rate.
- Their evals were noisy; they couldn't tell if a change was an
  improvement or just variance.

Single line fix: `temperature=0`. Cache hits went from ~0% to ~30% (same
input → same output → identical cache key). Evals stabilized. Hallucination
rate dropped because the model wasn't being nudged into low-probability
tokens.

> **SWE adjacency — determinism enables caching.** If `f(x)` is
> deterministic, `cache(x)` is meaningful. If `f(x)` is random, you cache
> noise. This is also why Module 07's prompt-caching pattern works best
> with `T=0`.

---

## 7. Hands-on with the fake client

Our `FakeClaudeClient` ignores temperature internally (it's scripted), but
the _contract_ still records it. Use this fact in your tests:

```python
from lib.anthropic_client import FakeClaudeClient, ScriptedResponse

client = FakeClaudeClient(script=[ScriptedResponse(text="ok")])
client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=20,
    temperature=0.0,
    messages=[{"role": "user", "content": "ping"}],
)
assert client.last_call["temperature"] == 0.0
```

The point: when porting to a real client, your _application code_ already
demands `T=0`. There's no "we'll set it later" risk.

Run [`02-foundations/examples/03_sampling_lab.py`](../examples/03_sampling_lab.py)
for a worked illustration of the three knobs.

---

## 8. Mini-exercise (predict, don't run)

1. `temperature=0`, identical prompts, identical model version → same
   output? **Effectively yes** (modulo hardware/library noise).
2. `temperature=0`, model version differs → same output? **Not
   guaranteed.**
3. `temperature=1.0`, `top_p=0.01` → effectively which mode? **Very tight,
   near-greedy (only the top ~1% mass survives).**
4. A `stop_sequences=["\nUser:"]` prompt that emits "Hello User:" — what's
   the output? **"Hello "** (with `stop_reason="stop_sequence"`).

---

## 9. Copilot drill

Paste into Copilot Chat:

```
You are a Claude sampling expert. I'll describe a system. Recommend
temperature, top_p, max_tokens, stop_sequences, and *why*. Be specific.

System A: classify customer tickets into 12 categories. 500k/day.
System B: draft outreach emails for a sales team; brand voice matters.
System C: extract line items from invoices into JSON.
System D: chess move suggestor for a creative game variant.
```

Compare with the table in §2. Note any case where Copilot picked a
non-zero temperature for a structured task and why — sometimes there's a
legitimate reason (e.g., diversity in beam sampling for retries).

---

## 10. Anti-patterns this lesson kills

- "Higher temperature = smarter." → No; it = more random.
- "Set both `T=0` and `top_p=0.1` to be extra sure." → Redundant; pick one
  knob.
- "Tell the model in the system prompt to be deterministic." →
  Probabilistic enforcement of a probabilistic property; just set `T=0`.
- "Use stop sequences to do compliance." → Stop sequences stop **text**.
  Compliance enforcement belongs in **hooks** (Module 04).

---

## 11. Glossary additions

**Temperature, top_p, top_k, stop_sequences, max_tokens, sampling, nucleus
sampling, argmax decoding, model pinning.**

Next → [Lesson 1.4: The Claude model family](./04-claude-family.md)
