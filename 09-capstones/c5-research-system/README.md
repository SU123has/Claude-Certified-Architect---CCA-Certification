# C5 — Multi-Agent Research System

**Exam scenario covered:** 3 (multi-agent research).

A *lead-subagent delegation tree*: one orchestrator decomposes a
research question, spawns N research subagents in parallel (each
running its own bounded tool-use loop), then synthesises a cited
final report. A **citation checker** runs as a deterministic gate
before the report is returned — no claim escapes without an
attributable source.

## Pattern story so far

| Capstone | Pattern                       | Driver        | When to use it                                  |
| -------- | ----------------------------- | ------------- | ----------------------------------------------- |
| C2       | Agent loop                    | Model         | Tool sequence unknown ahead of time.            |
| C3       | Sequential workflow           | Host (linear) | Pipeline shape is fixed; roles differ.          |
| C4       | Scatter-gather + router       | Host (fan-out)| Per-file work independent; cost-aware routing.  |
| **C5**   | **Lead + parallel subagents** | **Hybrid**    | **Open-ended research; sub-questions independent.** |

C5 combines host-driven orchestration at the *top* (the lead is a
state machine) with model-driven agent loops at the *leaves* (each
subagent decides which searches to run).

## Pipeline

```
QUESTION ─→ LEAD.plan ─→ [SubQuestion ...] ─→ SUBAGENT loops (in parallel)
                                                      │
                                                      ▼
                                              [Finding ...]
                                                      │
                                                      ▼
                                  LEAD.synthesize ─→ ReportDraft
                                                      │
                                                      ▼
                                  CITATION CHECK ─→ final ResearchReport
```

See [diagram.md](diagram.md).

## Subagent tools

| Tool              | Returns                          | Notes                                         |
| ----------------- | -------------------------------- | --------------------------------------------- |
| `web_search`      | `[{title, url, snippet}]`        | Hits the in-memory corpus (host side).        |
| `fetch_document`  | `{url, title, content}`          | 404s become structured error dicts, no raise. |
| `record_finding`  | `{status, finding_id}`           | Side-effect: appends to subagent's report.    |

The subagent *cannot* finish without calling `record_finding` at
least `SUBAGENT_MIN_FINDINGS` times — the host enforces this. If
the budget runs out first, the subagent returns `status=partial`.

## Citation checker

The deterministic gate enforces three rules:

1. Every URL cited in the report must come from a recorded finding.
2. Every section must have at least one citation (unless empty).
3. A claim with `confidence=low` must be either flagged or dropped.

Violations make the workflow return `outcome=citation_violation`
with the offending claims listed — never silently shipped.

## Design decisions

1. **Lead never sees raw document text.** It sees structured
   findings only. Keeps prompt small and forces the subagent layer
   to do the reading work.
2. **Subagent loop is bounded by *findings* as well as iterations.**
   Otherwise a chatty model keeps searching without recording.
3. **Citations are URLs, not free-text.** Anything not in the
   findings index is a hallucination by construction.
4. **In-memory corpus.** Production swaps in a real search adapter;
   the tool boundary stays the same — classic hexagonal port.
5. **Subagents are stateless across questions.** Easier to parallelise
   and reason about; a single subagent owns one sub_question_id.
6. **Deterministic conflict gate before synthesis.** When two subagents
   return contradictory findings for the same sub_question, the host
   (not the model) resolves the conflict using the provenance fields
   we already track: highest `confidence` wins; ties broken by
   lexicographically smallest `citation_url`; a true tie (same
   confidence AND same URL with different claims) short-circuits to
   `outcome=conflict_unresolved` and escalates to the operator. The
   synthesis model only ever sees the winning findings — never asked
   to arbitrate, never tempted to "average" sources of different
   reliability. Implementation in `src/conflicts.py`, wired in
   `src/lead.py` between the subagent loop and synthesis.

## Exam-domain mapping

| Domain                      | Where it shows up                                  |
| --------------------------- | -------------------------------------------------- |
| Domain 1 — Architecture     | Hybrid orchestrator/agent; clear role boundaries.  |
| Domain 2 — Implementation   | Tool-use loop; structured findings.                |
| Domain 3 — Optimization     | Findings-bounded loop; Sonnet for subagents.       |
| Domain 4 — Eval & Production| Golden questions with expected citation set.       |
| Domain 5 — Security & Cost  | Citation gate; per-subagent + global budgets.      |

## Postmortem (what I'd change next)

- **True parallel subagents.** Current loop is sequential for test
  determinism; production uses `asyncio.gather`.
- **Confidence calibration eval.** Golden set includes cases where the
  ground truth is ambiguous to test whether the model marks `low`.
- **Subagent retry on partial.** A single retry with feedback ("you
  found zero sources for sub-question X — try broader terms").
- **Corpus freshness.** Today the search corpus is a static dict; in
  production hook a real index and add a freshness check.
