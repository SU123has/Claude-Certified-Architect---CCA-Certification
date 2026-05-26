# CS2.2 — Property-Based Testing (Hypothesis)

> Where it slots in: paired with Module 02 L2.3 & L2.4. ~15 minutes.

---

## 1. The limit of example-based tests

Most tests are example-based:

```python
def test_add(): assert add(2, 3) == 5
```

You assert on a handful of cases. The bugs that bite you in production
are in the cases you _didn't_ write. Property-based testing asks:

> What is _true for all valid inputs_?

…and then has a library generate hundreds of inputs to try to falsify it.

```python
from hypothesis import given, strategies as st

@given(st.integers(), st.integers())
def test_add_is_commutative(a, b):
    assert add(a, b) == add(b, a)
```

Hypothesis will generate (a, b) pairs — including the nasty ones
(0, INT_MAX, negatives, large negatives) — and _shrink_ any failing case
to the minimal example.

---

## 2. The recipe

For every function, ask: _what property holds for all valid inputs?_

| Function shape      | Useful properties                         |
| ------------------- | ----------------------------------------- |
| Pure transformation | Inverse: `decode(encode(x)) == x`.        |
| Sort/dedupe         | Idempotent: `f(f(x)) == f(x)`.            |
| Validation          | Round-trip: parse(format(x)) == x.        |
| Statistics          | Bounds: `0 ≤ score ≤ 1`.                  |
| Set operations      | Commutativity, associativity.             |
| Tokenizer           | `len(encode(s)) ≤ len(s)` (with subword). |
| Parser              | Successful parse of generated valid AST.  |

This is **how to find bugs you wouldn't have written tests for**. Every
serious library you depend on uses it.

---

## 3. Property-based testing for LLM apps

The challenge: the LLM is _not_ a pure function. Properties to assert on:

- **Schema validity.** For any valid input, the _parsed_ output matches
  the schema. (Use Hypothesis to fuzz the input, FakeClaudeClient for
  the model.)
- **Idempotence of validators.** `validate(validate(x)) == validate(x)`.
- **Pure-function guarantees of your own code** that wraps the model —
  cost calculators, criteria graders, retry-loop drivers.

Example: property-test the grader from
[`examples/01_explicit_criteria.py`](../../../03-prompt-engineering/examples/01_explicit_criteria.py):

```python
from hypothesis import given, strategies as st

@given(st.text(min_size=0, max_size=5000))
def test_no_emoji_never_raises(text):
    # No matter the input, the checker returns a CriterionResult, never raises.
    result = no_emoji()(text)
    assert isinstance(result.passed, bool)
```

The bar is: **your code around the LLM should be property-testable**,
because that's where deterministic bugs live.

---

## 4. Shrinking — the secret sauce

When Hypothesis finds a failing input, it tries to **shrink** it: it
replaces large strings with small ones, big ints with small ints, lists
with shorter lists — preserving the failure — until the input is
minimal. You then read the bug in the smallest possible example, which
is dramatically easier than debugging from the original 4000-char
counter-example.

This is why `hypothesis` >> hand-rolled fuzzing.

---

## 5. Settings you'll actually use

```python
from hypothesis import given, settings, HealthCheck, strategies as st

@settings(max_examples=200,
          deadline=None,                  # disable per-example time limit
          suppress_health_check=[HealthCheck.too_slow])
@given(st.text())
def test_thing(s): ...
```

- `max_examples` — usually 100; increase for high-coverage runs in CI.
- `deadline=None` — necessary when calling slow-ish code or a FakeClient.
- `suppress_health_check` — silences false-positive complaints.

---

## 6. When _not_ to use Hypothesis

- For acceptance criteria a stakeholder reads — example-based tests are
  more readable as documentation.
- For workflows over external systems — Hypothesis will hammer them.
- For "does the model produce good text?" — use evals (Module 07).

You typically have both: example-based tests for the spec, property-based
tests for the algebra.

---

## 7. Mini-exercise

Add a property test to
[`examples/02_token_cost_estimator.py`](../../../02-foundations/examples/02_token_cost_estimator.py):

- For any positive integer `calls`, `monthly_cost(workload(..., calls), m)`
  equals `calls × monthly_cost(workload(..., 1), m)` (linearity).
- For any model `m`, `monthly_cost(w, m) >= 0`.

Run with `hypothesis` already in your `requirements.txt`.

---

## 8. Resources

- _Property-Based Testing with PropEr, Erlang, and Elixir_ (Hébert).
- The Hypothesis docs (`hypothesis.works`).
- John Hughes, _Testing the hard stuff and staying sane_ (talk).

Next CS lesson → [CS2.3 — Schema design: JSON Schema vs Protobuf vs Avro](./03-json-schema-vs-protobuf.md)
