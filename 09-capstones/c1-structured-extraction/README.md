# Capstone 1 — Structured Data Extraction Pipeline

**Exam scenario:** #6 (Structured Data Extraction).
**Stack:** Python 3.14 · `FakeClaudeClient` from `lib.anthropic_client`
· pytest. Zero network. Zero Anthropic key required.

---

## Problem

A finance ops team has a backlog of ~80,000 invoices arriving as
free-form PDFs (already OCR'd to text). They need a structured
record per invoice — vendor, invoice number, line items, tax,
total, due date — to feed accounts payable.

The team has tried a regex / template approach. It works on the
~12 "canonical" formats they've seen and falls over on the other
~150 tail formats. Manual data entry costs ~$1.80/invoice in
contractor hours.

**Mission:** an LLM-backed pipeline that handles the long-tail
formats, with **provable structural correctness, cost
visibility, and an eval gate against a golden set.** Production-
shape.

---

## Non-goals

- OCR (we accept already-extracted text).
- General document classification.
- Calling the real Anthropic API in tests (deterministic only).

---

## Architecture

```mermaid
flowchart LR
    in[Invoice text<br/>uploaded] --> norm[Normalize<br/>whitespace, strip control chars]
    norm --> sec[Untrusted-data fence<br/>injection guard]
    sec --> ex[Extractor<br/>forced tool_use call]
    ex --> v{Schema valid?}
    v -- no --> retry[Retry with error feedback<br/>max 2 attempts]
    retry --> ex
    v -- yes --> norm2[Post-process<br/>normalize currency, dates]
    norm2 --> out[InvoiceRecord<br/>+ provenance + cost]
    ex -.->|metrics| obs[(Token + cost log)]
```

The actual flow lives in [src/extractor.py](src/extractor.py)
and [src/batch.py](src/batch.py).

---

## Design decisions

- **Force `tool_use`.** Don't parse free-text JSON. Set
  `tool_choice={"type":"tool","name":"extract_invoice"}` so the
  model is structurally compelled to produce the right shape.
- **Validate twice.** Schema validation by Anthropic gives us
  field types. We do a **second pass** of semantic validation
  (line items sum to total, due date ≥ invoice date, currency
  in allowlist).
- **Retry with feedback, max 2.** If validation fails, we
  re-prompt with the specific error so the model can fix it.
  Bounded to prevent loops.
- **Untrusted-data fence.** Invoice text is treated as untrusted
  (it might contain prompt-injection). Wrapped in
  `<untrusted_invoice>` tags inside the user message.
- **Batch-aware cost tracking.** Per-invoice token + USD logged;
  per-batch summary at the end. Optional Anthropic Batch API path
  (24h SLA, ~50% off) for backlogs.
- **Eval gate before ship.** Golden set of 12 hand-labeled
  invoices in [evals/golden.py](evals/golden.py). The
  `test_eval` suite is part of CI — a regression breaks the
  build.

---

## Layout

```
c1-structured-extraction/
  README.md            ← this file
  diagram.md           ← Mermaid (slightly expanded)
  conftest.py          ← makes src/ importable for tests
  .env.example
  src/
    __init__.py
    schema.py          ← dataclasses + tool schema
    extractor.py       ← forced-tool-call + validation-retry
    batch.py           ← batch driver + cost ledger
  tests/
    __init__.py
    test_schema.py
    test_extractor.py
    test_batch.py
  evals/
    __init__.py
    golden.py          ← golden dataset
    test_eval.py       ← shipped-with-CI eval gate
  prompts/
    extract_invoice_v1.md
    extract_invoice_v2.md
```

---

## Running it

```powershell
# from repo root
.\.venv\Scripts\python.exe -m pytest 09-capstones/c1-structured-extraction
```

All tests use `FakeClaudeClient` — no API key needed.

---

## What this exercises (mapped to exam domains)

| Exam domain                                | Where in this capstone                              |
| ------------------------------------------ | --------------------------------------------------- |
| **D4 Prompt engineering & structured out** | forced `tool_use`, schema design, retry-on-validate |
| **D2 Tool design & MCP**                   | `extract_invoice` tool schema; argument validation  |
| **D5 Context management & reliability**    | retry with bounded attempts, error feedback         |
| **D1 Agentic architecture**                | extractor loop with stop conditions                 |
| **(M07 cross-cutting)**                    | injection fence, cost ledger, golden-set eval gate  |

---

## Postmortem-style notes

What surprised me in the build:

1. **The model "fixes" invented fields.** First version of the
   prompt let the model invent currency codes; v2 explicitly
   enumerates the allowed set + says "if unknown, return USD and
   set `confidence_currency=low`."
2. **Pin everything in the schema.** `additionalProperties:
false`, every string with `maxLength`, every number with
   `minimum`/`maximum` where it makes sense. Without these, the
   model occasionally returned absurdly long company-name
   strings.
3. **Validation must be two-tier.** JSON Schema alone doesn't
   know that line items must sum to the total. Semantic
   validation belongs after structural validation.
4. **Eval gate matters even at v1.** Of the 12 golden invoices,
   one had a hidden bug in v2 of my prompt that the v1 prompt
   got right (negative line item for a discount). Without the
   gate I would have shipped the regression.
5. **The Batch API is the right default for backlogs.** Real-
   time path exists for the one-off "I just got this, extract
   it now" case, but the backlog of 80k goes batch.

These are the patterns you'll see in every other capstone
(retry loop, schema discipline, eval gate, cost ledger). C1 is
where they land.
