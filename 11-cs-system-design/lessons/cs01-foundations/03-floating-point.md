# CS1.3 — Floating-Point & Numerical Stability

> Architects don't need to derive floating-point arithmetic, but they do
> need to know **why "deterministic" LLM calls aren't bit-identical** and
> what that means for compliance claims. ~15 minutes.

---

## 1. The IEEE-754 essentials

Floats are stored as `sign · 2^exponent · 1.fraction`. The catch:

- Not every real number has an exact representation. (`0.1 + 0.2 != 0.3`.)
- Operations are **not associative**: `(a + b) + c ≠ a + (b + c)` for some
  values, due to rounding.
- Different hardware and library versions can compute the same expression
  to _slightly_ different bits.

For an LLM at `temperature=0`, the math chain looks like:

```
logits = W_final · h
probs  = softmax(logits)
token  = argmax(probs)
```

If two of the top-K logits are _very close_, slight floating-point
differences in `softmax` can flip the argmax to a different token. From
there, the rest of the generation can diverge.

---

## 2. "Deterministic up to library/hardware noise"

This is the qualifier you'll see in serious docs (and in our Lesson 1.3).
Concretely, `temperature=0` does the right thing — pick the argmax — but
the path _to_ the argmax goes through nondeterministic-on-different-hardware
floating-point ops. Same machine + same library + same input ⇒ same
output. Different GPUs, different CUDA versions, different cuDNN
algorithms ⇒ tiny rounding differences ⇒ occasional different token.

**Implications for architects:**

- _"Bit-identical reproducibility across runs and machines"_ is a strong
  claim. Don't make it.
- _"Behavioral reproducibility — same outcome, possibly different
  phrasing"_ is what you can usually promise with `T=0`.
- For compliance, **log inputs, model version, and outputs**. Replay
  capability beats bit-identical guarantees.

---

## 3. Numerical stability tricks (for context)

- **Log-sum-exp** for stable softmax: subtract the max logit first so
  exponentials don't overflow.
- **fp16 / bf16** training and inference: smaller floats trade precision
  for speed and memory. Most production LLM serving is in some
  reduced-precision format. This is why **the same prompt may differ
  between Anthropic's and a self-hosted variant** of similar weights.
- **Quantization**: int8 / int4 versions of weights are common for cost
  reductions in self-hosted setups; they introduce more variance.

You don't deploy these yourself when calling Anthropic, but you should
know they're under the hood — when something doesn't reproduce, "it's
floating-point" is sometimes literally the answer.

---

## 4. Practical implications for our curriculum

- All our examples use `temperature=0`. We can build tests that assert on
  _exact_ strings because `FakeClaudeClient` is scripted. Against a real
  Claude API, write tests on _properties_ (length, contains, JSON valid)
  rather than exact wording.
- We log usage and model in `01-meta/lib/anthropic_client.py`. In a real
  client wrapper, log model version too.
- The "judge-as-judge" evaluation pattern (Module 07) explicitly accepts
  that two equivalent answers may phrase differently — exact-match is the
  wrong metric.

---

## 5. Mini-exercise

In a Python REPL:

```python
0.1 + 0.2 == 0.3   # False
sum([0.1]*10) == 1 # False
```

Then think: how should you compare floats in tests? **Use a tolerance**:

```python
import math
assert math.isclose(sum([0.1]*10), 1.0, rel_tol=1e-9)
```

We use `pytest.approx(...)` in our cost tests for exactly this reason.

---

## 6. Resources

- Goldberg, _What Every Computer Scientist Should Know About Floating-Point
  Arithmetic_ (1991) — the classic.
- _Why does this happen with 0.1 + 0.2?_ — search for "floating point
  guide" (Bruce Dawson).

Next CS lesson → [`CS1.4 — Information theory: entropy & perplexity`](./04-entropy.md)
