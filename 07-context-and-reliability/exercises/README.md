# Module 06 — Exercises

Six exercises, one per lesson plus a synthesis. Close the reference
sections and try first.

---

## E6.1 — Position policy {#e61}

For each item, predict where you'd put it in the prompt (top /
middle / bottom) and why. Then check below.

1. The current user question.
2. A 200-line stack trace from a tool call two turns ago.
3. The customer ID `C-91482`.
4. A summary of the last 40 turns.
5. The instruction "always cite sources for factual claims."

### Reference

1. **Bottom** (recency-weighted attention; the model's last input
   should be the question to answer).
2. **Trim at the tool**, don't include verbatim. If it must
   appear, place in the **middle** (cognitive valley) and
   summarize aggressively.
3. **Top, verbatim** — case fact, operationally critical.
4. **Middle** (compressed periphery). Critical decisions extracted
   to top-level case facts.
5. **Top** (system prompt). And **repeat at bottom** if the model
   has been drifting from it in long sessions.

---

## E6.2 — Tool failure routing {#e62}

For each tool failure, decide: handle locally, retry, escalate-to-
human, fail-permanently. Justify in one sentence.

1. `search_kb` returned 0 results.
2. `search_kb` raised `ConnectionTimeout`.
3. `lookup_customer` returned `Err("not_found")`.
4. `issue_refund` returned `Err("amount_exceeds_threshold")`.
5. `email_customer` returned `Err("permission_denied")`.
6. `submit_form` returned `Err("rate_limited", retryable=True)`.
7. `validate_id` returned `Err("invalid_input")`.
8. `external_api` returned `Err("unknown")`.

### Reference

1. **Handle locally** — empty result is data, not an error. Tell
   the user "no matches found."
2. **Retry with backoff** — transient. Cap at ~3 retries.
3. **Handle locally** — respond "we don't have a record." Don't
   retry (`not_found` is final).
4. **Escalate** — policy threshold exceeded means human approval.
5. **Escalate** — permission errors are security-relevant; humans
   investigate.
6. **Retry with backoff** — rate-limited is transient.
7. **Reject the user input** — return a 4xx-style answer; don't
   retry.
8. **Escalate** — unknown error type; safety default.

---

## E6.3 — Long-session recovery {#e63}

You're 3 hours into a session. The agent has just proposed a
change that contradicts a decision made at hour 1. List your three
operational moves, in order.

### Reference

1. **Stop and write current decisions to the scratchpad.** Force
   the agent to enumerate "decisions made so far" and write them
   to `.scratch/decisions.md`. This is the externalization step;
   memory beyond the window.
2. **Add the contradicted decision to `.scratch/out-of-scope.md`**
   with the exact wording of the original rejection. Out-of-scope
   is the highest-signal scratchpad file because it survives
   summarization (the rule is verbatim in a file).
3. **`/compact` (only after writing the scratchpad)** to free
   tokens. Then tell the agent to re-read `.scratch/decisions.md`
   and `.scratch/out-of-scope.md` before any further proposals.

Optional 4th move: start a fresh session if the contradiction
keeps recurring; load _only_ the scratchpad files as initial
context.

---

## E6.4 — Review queue design {#e64}

You have 100 QA-minutes/day for an invoice pipeline processing
2,000 invoices/day across 12 fields. Vendor mismatch costs $500
on average; date errors cost $50; line-item errors cost $5.

Sketch your strata, sampling rates, and field selection rules.

### Reference

Strata (volume × expected error × cost):

| Stratum               | ~Daily volume | Sample rate | Rationale                                   |
| --------------------- | ------------- | ----------- | ------------------------------------------- |
| Novel vendor          | ~20           | 100%        | First exposure; high uncertainty.           |
| Regulatory (tax)      | All docs      | Field-only  | Universal review of `tax` field.            |
| Low-confidence vendor | ~50           | 100%        | Vendor errors cost $500 each.               |
| High-value (>$10K)    | ~100          | 50%         | High blast radius per error.                |
| Routine               | ~1,830        | 1-2%        | Drift detection; cheap audit defensibility. |

Field selection rules:

- Always review **all `low`-confidence fields**.
- For `medium`-confidence: review only the high-stakes fields
  (`vendor`, `total`, `tax`, `due_date`).
- For `high`-confidence: skip — **except** `tax` (regulatory) gets
  a 5% audit sample.

Math check: ~100 minutes ÷ 0.3 min/field ≈ 330 field-checks/day.
Most of that capacity goes to novel-vendor + low-conf-vendor.

---

## E6.5 — Provenance classification {#e65}

For each, classify as `well_established`, `contested`, or
`model_inference`:

1. "Acme's CEO is Jane Doe." (10 sources agree; named on About
   page.)
2. "Acme's market share is between 18% and 24%." (3 sources cite
   18%; 2 cite 22-24%.)
3. "Acme's strategy suggests they're preparing for an acquisition."
   (No source says this; model is reasoning from layoffs + cash.)
4. "Acme's Q3 revenue was $4.2B." (Only company's own release.)

### Reference

1. **well_established** — multiple independent sources, no
   contradiction.
2. **contested** — sources disagree numerically; render **both
   ranges** with their sources.
3. **model_inference** — no source supports; render with explicit
   "Based on the above…" framing, _not_ as fact.
4. **model_inference (weak)** — single-source primary-party
   claim. Render with the source attribution and a "per company
   filing" caveat; treat as weaker than two-source corroboration.

---

## E6.6 — Synthesis: design a multi-source research assistant {#e66}

Design (architecture only, no code):

1. Retrieval ranking strategy (BM25 / dense / hybrid; cutoff).
2. Per-source claim extraction prompt.
3. Cross-source clustering algorithm.
4. Contested-claim rendering policy.
5. Verbatim-quote validation (threshold, fuzzy or exact).
6. Closed-world citation enforcement.
7. Long-session discipline: scratchpad + manifest design.
8. Human review allocation across the pipeline's outputs.

Score against the M05 cascade-of-defenses mindset: every step that
_could_ hallucinate should have a _post-hoc deterministic check_.

→ This is Capstone-5 territory.
