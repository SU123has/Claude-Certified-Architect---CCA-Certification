# Module 01 — LLM & Claude Foundations

**Exam domain:** Pre-requisite knowledge underlying all 5 domains.
**Duration:** ~1 week (6 lessons + Quiz Q1).
**LLM access:** Copilot Chat for interactive prompts; `FakeClaudeClient`
(in `01-meta/lib/`) for runnable Python examples — no API key needed.

## Why this module

Before architecting _with_ Claude, you must understand _how it thinks_: tokens,
context windows, sampling, and the Messages API contract. Skipping this is the
#1 reason architects design bad prompts and over-priced systems.

## Lessons

| #   | Title                                           | Real-world hook                                     | CS/SWE Adjacency                                                        |
| --- | ----------------------------------------------- | --------------------------------------------------- | ----------------------------------------------------------------------- |
| 1.1 | Transformers in 30 minutes (just enough)        | Why Claude can't truly "remember" between calls     | Pure functions; stateless inference; attention as weighted sum          |
| 1.2 | Tokens, context windows, and cost math          | Estimating monthly bill for a 1M-doc pipeline       | 12-Factor: meter everything; Big-O of sequence length (O(n²) attention) |
| 1.3 | Sampling: temperature, top_p, stop sequences    | Why a "creative" chatbot fails compliance reviews   | Determinism vs probabilistic systems; PRNG seeds                        |
| 1.4 | The Claude model family (Opus / Sonnet / Haiku) | Picking models for cost/latency/quality             | Right-sizing infrastructure; performance budgets                        |
| 1.5 | The Messages API contract (mocked)              | First call via `FakeClaudeClient`; retry + timeout  | Hexagonal architecture: port/adapter; DRY library wrapping              |
| 1.6 | The Message Batches API                         | Nightly extraction of 250k invoices at 50% discount | Queue theory; Little's Law; throughput vs latency; idempotency keys     |

## CS/SWE Companion (Module 11 · CS1)

Run in parallel: BPE/WordPiece tokenization, Big-O recap, floating-point
stability, information theory (entropy & perplexity).

## Copilot Drills

See `copilot-drills.md` (created with this module): scripted prompts to paste
into Copilot Chat (Claude selected) so you experience the real model while we
build the mocked client.

## Exit Criteria

- [ ] Built `01-meta/lib/anthropic_client.py` — a reusable, tested
      `FakeClaudeClient` matching the Messages API contract.
- [ ] Ran `examples/01_hello_claude.py` against the fake client.
- [ ] Completed at least 3 Copilot drills.
- [ ] Quiz **Q1** ≥ 85%.
- [ ] Glossary updated with any new terms.

## After this module → Module 02 (Prompt Engineering)
