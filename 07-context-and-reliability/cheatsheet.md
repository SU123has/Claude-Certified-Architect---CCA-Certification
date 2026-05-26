# Module 06 — Cheatsheet

One-page reference. Dense. Memorize the **bold** bits.

---

## Context positioning

**Floor + ceiling are premium real estate; the middle is the cognitive valley.**

| Section               | Position         | Treatment                 |
| --------------------- | ---------------- | ------------------------- |
| System prompt         | Top              | Stable; cached            |
| Tool definitions      | Top              | Stable; cached            |
| Case facts (verbatim) | Top (and bottom) | Word-for-word             |
| Retrieved chunks      | Middle           | Best at **ends** of block |
| Conversation history  | Middle           | Oldest summarized         |
| Tool outputs          | Middle (trimmed) | Trim in the **tool**      |
| Current user turn     | Bottom           | Never truncate            |
| Response headroom     | -                | 10-15%                    |

## Summarization risks

| Risk                 | Mitigation                                                |
| -------------------- | --------------------------------------------------------- |
| Detail erasure       | Keep IDs/numbers/dates in verbatim case-facts block       |
| Negation flip        | Preserve negations verbatim; flag negation-bearing claims |
| Quantifier softening | Keep numeric/regulatory clauses verbatim                  |
| Modality collapse    | Preserve `may`/`must`/`shall`/`should`                    |
| Source attribution   | Keep `(source: ...)` tags after every summarized claim    |

## Position-aware budgets (200K context, steady state)

System+tools ~3% | Case facts ~3% | Retrieved 30-50% | History 20-40% | Tool outputs ~10% | Headroom 10-15%.

---

## Escalation

**Triggers:**

- Complexity beyond agent competence (multi-step uncertainty).
- Policy gap (situation not covered; rules conflict).
- High-stakes irreversibility (money > threshold, account closure, regulatory).

**Non-triggers:** sentiment, length, VIP status, urgency claims.

**Pattern:** force structured tool output → deterministic policy decides routing.

```
high conf + action=handle  → agent_handles
medium conf                 → human_l1
low conf                    → human_l1
action=escalate_l1          → human_l1
action=escalate_l2          → human_l2
```

For top 5% highest-stakes: **multi-sample agreement** (N=3 at non-zero temp; any disagreement → escalate).

---

## Error propagation

**Forbidden:** `except Exception: return {}` (or `None`, or any sentinel).

**Required:** `Result = Ok | Err` with categorized `Err`:

| Category            | Routing                       | Retryable? |
| ------------------- | ----------------------------- | ---------- |
| `not_found`         | respond locally               | No         |
| `transient`         | retry w/ backoff              | Yes        |
| `rate_limited`      | retry w/ backoff              | Yes        |
| `timeout`           | retry w/ backoff              | Yes        |
| `permission_denied` | **escalate**                  | No         |
| `policy_excluded`   | respond locally               | No         |
| `invalid_input`     | reject (4xx)                  | No         |
| `unknown`           | **escalate** (safety default) | No         |

Generic catch-Exception is the #1 silent-failure source on the exam.

---

## Long sessions

**Degradation triggers:** window pressure + recency bias + instruction fade.

**Discipline:**

```
.scratch/
  decisions.md    # append-only log
  todos.md        # mutable task list
  facts.md        # case facts
  out-of-scope.md # rules verbatim; high-signal
  manifest.yaml   # WAL of completed steps
```

**`/compact` rule:** **always write scratchpad first**, then `/compact`. Not routine; only when window > 70% AND next step is high-context.

**Re-read cadence:** every ~10 turns, agent re-reads `decisions.md` and `out-of-scope.md`.

---

## Recovery manifest (WAL)

| Property    | Requirement                                                  |
| ----------- | ------------------------------------------------------------ |
| Writes      | Atomic (write tmp → fsync → rename)                          |
| Step status | `pending` / `in_progress` / `completed` / `failed`           |
| Each step   | **Idempotent or compensable** (saga)                         |
| Outputs     | Content-addressed hash (skip on re-run)                      |
| Resume      | Reset `in_progress` → `pending`; walk to first non-completed |
| Storage     | **Outside** the conversation window                          |

---

## Human review

**Allocation is a budget problem.** Random uniform sampling is wasteful.

**Stratify:**

| Stratum               | Review rate        |
| --------------------- | ------------------ |
| Novel vendor/template | 50-100%            |
| Low-confidence fields | 100%               |
| Regulatory / tax      | 100% (field-level) |
| High-value docs       | 30-50%             |
| Routine               | 1-2% (control)     |

**Review at field level**, not doc level. ~10× more defects per QA-minute.

Keep a **routine-control stratum** for drift detection. Feed reviewer overrides into the eval set (M07).

---

## Provenance

| Status             | Rendering                                            |
| ------------------ | ---------------------------------------------------- |
| `well_established` | ≥2 independent sources agree; cite with `[N]`        |
| `contested`        | Render **both sides** with sources for each          |
| `model_inference`  | Frame as "Based on the above…"; never assert as fact |

**Verbatim-quote rule:** every claim has a `supporting_quote` that (string or fuzzy) matches the cited source. Reject otherwise. **Eliminates ~90% of fabricated citations.**

**Closed-world citations:** model may cite **only** the N retrieved sources. Unknown source_id → reject the claim.

**Pipeline:** retrieve → per-source extract → cluster → classify → render. _Not_ one giant "synthesize."

---

## CS adjacencies to recall on demand

Working-set theory; cache hierarchies (LRU/LFU/ARC); Result/Either monads; panic vs handled; IR (TF-IDF/BM25/dense); SLO/SLI/SLA & error budgets; checkpoints & WAL; sagas & compensating actions; stratified / reservoir sampling; data lineage / provenance systems; McNemar's test (M07).

---

## Numbers worth memorizing

- "Lost in the middle" — middle of long context is the **valley**.
- Tool-output trim cap: **≤2KB** typical.
- Per-tool-output token budget: **≤400** (this module's example).
- `/compact` trigger: window utilization **> 70%**.
- Scratchpad re-read cadence: every **~10 turns**.
- Multi-sample agreement: **N=3** for high-stakes routing.
- Verbatim-quote similarity threshold: **≥85%**.
- Stratified field review: **~10×** more defects per QA-minute than doc review.
- Routine-control sampling: **1-5%** for drift detection.
- Provenance: **≥2 independent sources** = well_established.
