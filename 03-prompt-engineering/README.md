# Module 02 — Prompt Engineering & Structured Output

**Exam domain:** 4 (~20%). **Quizzes:** Q2, Q3. **CS/SWE companion:** CS2, CS3.

## Why this module

Domain 4 tests whether you can move from "vibes-based prompts" to _contracts_:
explicit criteria, schemas, validation loops, and multi-pass review. This is
the foundation for every reliable production LLM system.

## Lessons

| #   | Title                                                      | Real-world hook                                  | CS/SWE Adjacency                                              |
| --- | ---------------------------------------------------------- | ------------------------------------------------ | ------------------------------------------------------------- |
| 2.1 | Anatomy of a prompt (system / user / assistant)            | Why "you are a helpful assistant" is malpractice | Design by contract: pre/post-conditions                       |
| 2.2 | Explicit criteria over vague instructions                  | Reducing false positives in fraud screening      | Specification clarity; SMART acceptance criteria              |
| 2.3 | Few-shot prompting (2–4 examples)                          | Standardizing entity extraction across analysts  | Inductive bias; example selection as a learning algorithm     |
| 2.4 | Role separation: system vs user                            | Multi-tenant prompt isolation                    | Trust boundaries; OWASP-LLM01 (prompt injection)              |
| 2.5 | `tool_use` for guaranteed JSON output                      | Replacing brittle regex parsing                  | Parsing pipelines; deterministic interfaces                   |
| 2.6 | JSON schema design — required, optional, enums + `"other"` | Modeling invoices with unknown line-item types   | Schema evolution; openness/closedness; algebraic data types   |
| 2.7 | `tool_choice`: auto / any / forced                         | Forcing extraction in batch pipelines            | Strategy pattern; mode-selectors                              |
| 2.8 | Validation-retry loops                                     | Self-healing on schema violations                | Error-handling patterns; bounded retries                      |
| 2.9 | Multi-pass review (separate sessions)                      | Avoiding context-bias in self-review             | Independence of statistical samples; double-entry bookkeeping |

## CS/SWE Companion (CS2 · CS3)

Design by contract, property-based testing (Hypothesis), determinism vs
probabilistic systems, schema evolution, JSON Schema vs Protobuf vs Avro,
parser combinators, robustness principle.

## Copilot Drills

`copilot-drills.md` will give you side-by-side bad/good prompts to paste into
Copilot Chat so you can _feel_ the difference between vague and explicit
criteria.

## Quizzes

- **Q2** after L2.4 — prompt fundamentals.
- **Q3** after L2.9 — structured output, validation, review.

## Capstone milestone

Kick off **Capstone 1 — Structured Data Extraction Pipeline** at end of week.
