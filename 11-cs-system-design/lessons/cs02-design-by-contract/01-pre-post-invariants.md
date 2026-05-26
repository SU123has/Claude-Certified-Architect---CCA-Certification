# CS2.1 — Design by Contract: Pre-conditions, Post-conditions, Invariants

> Where it slots in: paired with Module 02 L2.1 + L2.2. ~15 minutes.

---

## 1. The idea (Bertrand Meyer, Eiffel, 1986)

A subroutine is a _contract_ between caller and callee:

- **Pre-condition** — what the caller guarantees on entry.
- **Post-condition** — what the callee guarantees on return.
- **Invariant** — what is always true (for both caller and callee).

If the pre-condition holds and the routine ran, the post-condition is
guaranteed. If the pre-condition is violated, the contract is void —
the routine may do anything (including crash).

This is not just academic; it's how you write code you can trust:

```python
def sqrt(x: float) -> float:
    """Compute √x.
    pre:  x >= 0
    post: result >= 0 and abs(result*result - x) < 1e-9
    """
    assert x >= 0, "pre-condition violated"
    r = x ** 0.5
    assert r >= 0 and abs(r * r - x) < 1e-9, "post-condition violated"
    return r
```

In language(s) with built-in DbC (Eiffel, D, modern Ada), the runtime
checks contracts for you. In Python, `assert` plus discipline gets you
~80% there.

---

## 2. Mapping DbC onto prompt engineering

The system prompt **is** the contract for an LLM call. Lesson 2.1's
section-template is just DbC in marketing language:

| DbC concept    | Prompt-engineering equivalent                                    |
| -------------- | ---------------------------------------------------------------- |
| Pre-condition  | "INPUT shape: a customer ticket with at most 4000 chars."        |
| Post-condition | "Output JSON with required fields X, Y, Z; X ∈ {…}."             |
| Invariant      | "Never disclose internal policy."                                |
| Contract void  | "If pre-condition violated, return `{status: 'invalid_input'}`." |

A well-written prompt is _executable design-by-contract_. The exam loves
this framing because it directly maps to JSON Schemas (post-conditions),
guard clauses (pre-conditions), and policy clauses (invariants).

---

## 3. Liskov Substitution Principle (LSP) — DbC's downstream

LSP says: a subclass `S` of `T` must accept _the same or weaker_
pre-conditions and produce _the same or stronger_ post-conditions as
`T`. Otherwise callers of `T` break when given an `S`.

Applied to prompts: if you swap one prompt template for another, the
new template must accept the same inputs (no extra required fields) and
produce outputs at least as constrained (no fewer required fields). This
is the discipline that lets you ship "prompt v2" without breaking
downstream parsers.

> Practical takeaway: when refactoring prompts, treat the _output schema_
> as a published API. Don't tighten enums, drop required fields, or change
> nullable defaults without versioning.

---

## 4. Worked example — porting an LLM call to DbC

Bad (no contract):

```python
def classify(ticket: str) -> dict:
    return llm.classify(ticket)        # returns *something*
```

Good (explicit contract):

```python
from pydantic import BaseModel, Field
Category = Literal["billing","tech","sales","other"]

class Classification(BaseModel):
    category: Category
    confidence: float = Field(ge=0, le=1)

def classify(ticket: str) -> Classification:
    """
    pre:  len(ticket.strip()) > 0
    post: result.category in Category; 0 <= result.confidence <= 1
    """
    assert ticket.strip(), "empty ticket"
    raw = llm.classify(ticket)         # returns dict
    return Classification.model_validate(raw)
```

The body of `classify` is now a _boundary_: untrusted input from the LLM
crosses into a typed value. Everything downstream can rely on the type.

---

## 5. Where to enforce the contract

- **At the trust boundary.** Validate LLM output the moment it returns.
- **At public API boundaries.** Validate request bodies.
- **At storage boundaries.** Don't trust the DB blindly either.
- _Not_ in deep internal helpers — once data is typed, you can rely on it.

Over-checking deep in the codebase makes every change a regex hunt. The
discipline is: **validate at the door, trust on the inside.**

---

## 6. Pre-condition vs guard clause

```python
# Pre-condition (caller's fault if violated)
assert len(items) > 0, "items must be non-empty"

# Guard clause (handle gracefully; caller might be untrusted)
if not items:
    return {"status": "no_items"}
```

The choice depends on **who the caller is**. Trusted callers (your own
code): `assert`. Untrusted callers (HTTP clients, end users, LLM
outputs): guard clauses that return a typed error.

LLM outputs are _untrusted callers_. Guard, don't assert.

---

## 7. Mini-exercise

For each function description, write the pre-condition, post-condition,
and (if any) invariant:

1. `parse_iso_date(s: str) -> datetime`
2. `transfer_funds(from_acct, to_acct, amount) -> None`
3. `summarize(client: LLMPort, text: str) -> Summary` (LLM-backed)
4. `dedupe(items: list[T]) -> list[T]`

Hints in the previous sections. Answer sketches:

1. Pre: `s` is non-empty. Post: result is timezone-aware, year ≥ 1900.
   Throws on malformed input.
2. Pre: both accounts exist; amount > 0; from_acct.balance ≥ amount.
   Post: `from_acct.balance` decreased by amount; `to_acct.balance`
   increased by amount. Invariant: total bank balance unchanged.
3. Pre: `client` satisfies `LLMPort`; `text` ≤ 100k chars. Post:
   `Summary.word_count ≤ 150`; refusal path returns `Summary(empty=True)`.
4. Pre: `T` is hashable. Post: `len(result) ≤ len(items)`; order preserved
   (or specified). Invariant: every element of result is in items.

---

## 8. Resources

- Bertrand Meyer, _Object-Oriented Software Construction_ (1997) — the canonical text.
- _Design by Contract by Example_ (Mitchell, McKim) — Java-focused, gentle.
- Hillel Wayne's blog — pragmatic DbC in Python and Ada.

Next CS lesson → [CS2.2 — Property-based testing](./02-property-based-testing.md)
