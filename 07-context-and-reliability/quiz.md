# Module 06 — Quiz

Two quizzes (Q11, Q12) for exam domain 5 (~15% weight). Aim for
≥8/10 each.

---

## Quiz Q11 — Context optimization & escalation

### 1. "Lost in the middle" refers to

- A. A bug in tokenizers for non-English text.
- B. **The empirical finding that LLMs attend less to content in
  the middle of long contexts.**
- C. Information lost during tool-use serialization.
- D. The phenomenon where streamed tokens arrive out of order.

### 2. The right place for operationally-critical case facts is

- A. The most-recent assistant turn.
- B. Anywhere in the prompt; position doesn't matter.
- C. **Near the top of the prompt, verbatim, in a dedicated facts
  block.**
- D. Embedded inside a summarized history block.

### 3. The PRIMARY risk of progressive summarization is

- A. Higher latency.
- B. **Lossy compression that silently drops or flips operationally
  important details (negations, numbers, modal verbs).**
- C. Increased token cost.
- D. Reduced model creativity.

### 4. The right place to trim a 50KB tool output is

- A. In the system prompt.
- B. **In the tool itself, before injection — keep ≤2KB of
  relevant snippet.**
- C. By truncating the user's last message.
- D. After the response is generated.

### 5. The escalation signal you SHOULD route on is

- A. Customer sentiment / tone.
- B. Customer's stated VIP status.
- C. **Whether the agent can confidently resolve (complexity,
  policy gap, high-stakes irreversibility).**
- D. The number of words in the ticket.

### 6. An angry customer with a simple solvable issue should

- A. Always escalate to a manager.
- B. **Be handled by the agent (politely acknowledging tone) —
  sentiment is not complexity.**
- C. Be auto-refunded without verification.
- D. Be added to a low-priority queue.

### 7. The MOST reliable way to get a confidence signal from Claude is

- A. Ask for "your confidence in %".
- B. **Force a structured tool call with a confidence enum
  (`high`/`medium`/`low`).**
- C. Count adjectives in the response.
- D. Re-prompt with "are you sure?"

### 8. Multi-sample agreement is most useful for

- A. Reducing token costs.
- B. **High-stakes routing decisions where you want sampling-
  variance as a real uncertainty signal.**
- C. Improving latency.
- D. Avoiding rate limits.

### 9. The biggest problem with `except Exception: return {}` in a

tool is

- A. It's slower.
- B. It violates PEP 8.
- C. **The coordinator can't distinguish 'not found' from 'DB
  down' from '429' — recovery becomes guesswork.**
- D. It throws away the stack trace.

### 10. The `Result = Ok | Err` pattern's main benefit is

- A. It's faster than exceptions.
- B. **Failures become part of the type; the caller must
  acknowledge each category.**
- C. It works without Python type hints.
- D. It eliminates the need for testing.

---

## Quiz Q12 — Reliability, recovery, provenance, human review

### 1. The scratchpad pattern's role in long sessions is

- A. Cosmetic — keeps the chat clean.
- B. **Durable memory outside the context window, surviving
  summarization and eviction.**
- C. A debug log.
- D. A replacement for the system prompt.

### 2. The MOST under-used scratchpad file (per L6.3) is

- A. `decisions.md`
- B. `todos.md`
- C. `facts.md`
- D. **`out-of-scope.md`**

### 3. The right use of `/compact` is

- A. As a routine every 10 turns.
- B. Whenever the user feels the chat is getting long.
- C. **After writing key state to the scratchpad, when the window
  is >70% full and the next step is high-context.**
- D. Before every tool call.

### 4. A crash recovery manifest must be

- A. Stored inside the conversation context.
- B. Written eagerly before any work.
- C. **Atomically updated (tmp + rename) with each step's
  start/complete, and resumable from the first non-completed
  step.**
- D. Replicated to a database.

### 5. The invariant each step in a recovery manifest must satisfy

- A. Must be undoable.
- B. **Idempotent or compensable.**
- C. Must complete in <1 second.
- D. Must not call any tools.

### 6. Why is uniform random sampling the wrong default for QA

review at scale?

- A. It's hard to implement.
- B. **It allocates capacity proportional to volume, not to
  defect probability — wasting effort on routine cases.**
- C. It produces biased estimates.
- D. It can't be done in SQL.

### 7. Field-level review (vs document-level) is

- A. Less rigorous.
- B. **~10× more efficient at catching defects per QA-minute.**
- C. Equivalent.
- D. Only useful for tabular data.

### 8. A small random "control" stratum is included in stratified

sampling primarily to

- A. Make management happy.
- B. Reduce review-bias.
- C. **Detect drift in the model's behavior on the routine
  majority that would otherwise be unreviewed.**
- D. Validate the strata definitions.

### 9. The three claim statuses in a provenance system are

- A. Verified, disputed, unverified.
- B. **well_established, contested, model_inference.**
- C. true, false, unknown.
- D. cited, uncited, partial.

### 10. The single most effective check against fabricated citations

is

- A. Larger context windows.
- B. **Requiring a verbatim quote that matches the cited source
  (string or fuzzy match).**
- C. Forbidding model inference.
- D. Asking the model "are you sure?"

---

## Answer key & rationales

**Q11:** 1-B · 2-C · 3-B · 4-B · 5-C · 6-B · 7-B · 8-B · 9-C · 10-B.
**Q12:** 1-B · 2-D · 3-C · 4-C · 5-B · 6-B · 7-B · 8-C · 9-B · 10-B.

Recurring exam shapes tested:

- **Position matters as much as inclusion** (Q11.1, Q11.2, Q11.4).
- **Sentiment ≠ complexity** (Q11.5, Q11.6).
- **Structured confidence beats free-text confidence** (Q11.7, Q11.8).
- **Structured errors enable composable routing** (Q11.9, Q11.10).
- **Memory beyond the window = scratchpad + manifest** (Q12.1-Q12.5).
- **Review budget allocation is an optimization problem** (Q12.6-Q12.8).
- **Citations must be deterministically verifiable** (Q12.9, Q12.10).
