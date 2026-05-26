# Module 04 — Quiz

Three quizzes covering the largest exam domain. Aim for ≥8/10 each.
Justify _why_ each wrong answer is wrong — not just which is right.

---

## Quiz Q6 — Agentic loop & in-loop reliability

### 1. The cleanest signal that an agentic loop should terminate is

- A. The model's last text contains "I'm done" or similar.
- B. **The `stop_reason` field equals `end_turn`.**
- C. The conversation has reached `max_steps`.
- D. The tool result is empty.

### 2. A loop sees `stop_reason == "max_tokens"`. The correct response is

- A. Retry with the same `max_tokens` setting.
- B. **Surface as a recoverable bug; increase `max_tokens` or compact context, then retry once.**
- C. Treat as a refusal and stop.
- D. Append "please continue" and reissue.

### 3. Which of these belongs only in the _harness_, never the model?

- A. Choosing which tool to call.
- B. **Counting retries and enforcing the step budget.**
- C. Drafting the final response.
- D. Deciding to call a subagent.

### 4. The right combination of liveness guards for an agent loop is

- A. Step budget only.
- B. Wall-clock deadline only.
- C. **Both step budget AND wall-clock deadline.**
- D. Neither — the model self-terminates.

### 5. Which error category is _not_ retryable?

- A. `rate_limited`
- B. `upstream_unavailable`
- C. `timeout`
- D. **`permission_denied`**

### 6. Full-jitter backoff means

- A. Fixed delay = `base * 2^n`.
- B. Delay = `base * 2^n + small_random()`.
- C. **Delay = uniform random between 0 and `min(cap, base * 2^n)`.**
- D. Delay grows by random amount each retry.

### 7. The circuit breaker's Half-Open state exists to

- A. Avoid permanently disabling the upstream.
- B. **Probe with a single call to test recovery without flooding it.**
- C. Provide an intermediate failure threshold.
- D. Switch traffic to a backup tool.

### 8. When the breaker is Open, the envelope it returns should set

- A. `isRetryable: true` so the model retries.
- B. **`isRetryable: false` so the model doesn't pile on during cooldown.**
- C. `errorCategory: "rate_limited"` so the model backs off.
- D. No `isRetryable` field at all.

### 9. A tool that's idempotent at the _upstream_ still needs an idempotency

key when

- A. The tool is read-only.
- B. **The wrapper might retry after a network blip, producing duplicate writes if the upstream sees two requests.**
- C. The tool is called once per session.
- D. Never.

### 10. Best practice for an unfamiliar `stop_reason` is to

- A. Continue the loop.
- B. **Fail loudly with a typed exception.**
- C. Log and ignore.
- D. Retry the call.

---

## Quiz Q7 — Multi-agent orchestration

### 1. The default topology for multi-agent systems is

- A. **Hub-and-spoke (coordinator + subagents).**
- B. Flat peer-to-peer.
- C. Hierarchical 4+ levels deep.
- D. Star with all-to-all peering.

### 2. From the coordinator's POV, a subagent is best modeled as

- A. A separate process to be SSH'd into.
- B. **A tool call that returns a structured result, with the same error envelope shape as any other tool.**
- C. A peer agent that shares the coordinator's `messages`.
- D. A background daemon polled until done.

### 3. The strongest reason to put the coordinator on a _more capable_ model

than the subagents is

- A. Coordinators write the final response.
- B. **Planning and synthesis errors compound; subagent tasks are narrow.**
- C. Coordinators have more tools.
- D. Subagents can't use Sonnet.

### 4. When dispatching 5 independent subagents, you should

- A. Run them serially.
- B. **Run them in parallel with a bounded concurrency cap.**
- C. Run them in parallel with no cap.
- D. Run the first one, then decide.

### 5. The MOST important property of a subagent's return value is

- A. Verbosity (a long transcript helps the coordinator).
- B. **Compactness and structure (small JSON-like payload the coordinator can merge).**
- C. Plain prose.
- D. Including the full chain of thought.

### 6. `fork_session` is equivalent in spirit to which OS / VCS concept?

- A. `mv` (rename).
- B. **`fork()` / `git branch` (copy-on-write).**
- C. `chmod`.
- D. `tar` (archive).

### 7. When you fork to explore a hypothesis and the fork succeeds, you should

- A. **Take the fork's _result_ back to the parent; discard the messages.**
- B. Cherry-pick the fork's messages into the parent.
- C. Replace the parent with the fork.
- D. Keep both and let the user pick.

### 8. Chained (static DAG) decomposition is preferable when

- A. Task shape varies wildly per input.
- B. **Task shape is predictable; you want determinism and easy debugging.**
- C. You want the model to plan creatively.
- D. The model is unreliable.

### 9. Subagent context isolation is best described as the

- A. Sandbox pattern.
- B. **Bulkhead pattern.**
- C. Proxy pattern.
- D. Singleton pattern.

### 10. The deadline a subagent runs under should be

- A. Reset to the default (e.g., 60s).
- B. **The parent's _remaining_ budget, propagated down.**
- C. Twice the parent's deadline for safety.
- D. Unbounded; the parent will time out anyway.

---

## Quiz Q8 — Hooks, workflows, sessions

### 1. The system prompt is to a hook what

- A. A law is to a recommendation.
- B. **A recommendation is to a law (the prompt is advisory; the hook is enforced).**
- C. They're equivalent.
- D. The hook is a fallback when the prompt fails.

### 2. To prevent the model from refunding > $500, the strongest mechanism is

- A. Bold-CAPS in the system prompt.
- B. A few-shot example showing a $500 cap.
- C. **A `PreToolUse` hook that clamps or blocks the call.**
- D. Sampling temperature = 0.

### 3. A reference monitor's three properties are

- A. Fast, distributed, configurable.
- B. **Always invoked, tamper-proof, verifiable.**
- C. Logged, audited, encrypted.
- D. Stateful, idempotent, ordered.

### 4. The right place to redact PII from a `get_customer` tool result is

- A. The system prompt ("please redact PII").
- B. The model's training.
- C. **A `PostToolUse` hook on `get_customer`.**
- D. The user interface.

### 5. A hook that clamps refund $1500 → $500 should also

- A. Silently substitute.
- B. **Surface the clamp via a `reason` so the model knows and doesn't hallucinate.**
- C. Raise an exception.
- D. Re-prompt the user.

### 6. Hooks belong in source-controlled config because

- A. The model needs to read them.
- B. **They are security policy; treat as infra-as-code with review workflow.**
- C. They're just helper scripts.
- D. Otherwise the host won't load them.

### 7. A "stale" resumed session means

- A. The conversation is long.
- B. **The world (data, tool versions, policy) may have changed since last touch; assumptions are at risk.**
- C. The user paid for the session.
- D. The model version was bumped during the session.

### 8. Version pinning on a session records which of the following?

- A. The user's IP address.
- B. **Model id + tools hash + system-prompt hash (so resume can detect drift).**
- C. The tokens consumed so far.
- D. The OS of the machine that started it.

### 9. The right action on resume of a stale session is

- A. Reject and force a new session.
- B. **Inject a "stale resume; re-verify" note; optionally re-fetch key data.**
- C. Continue silently.
- D. Re-run all previous tool calls.

### 10. Sessions should be stored as

- A. Mutable rows that can be edited to clean things up.
- B. **Immutable append-only logs, supporting fork and archival.**
- C. Plain text in the user's home directory.
- D. Compressed snapshots only; no message-level detail.

---

## Answer key & rationales

**Q6:** 1-B · 2-B (max_tokens is a budget issue, not a refusal) · 3-B
(retries are a harness concern; the model can't reliably count) · 4-C
(step + deadline; both are needed) · 5-D (permission_denied is a
policy fact; retry won't help) · 6-C · 7-B · 8-B (don't pile on during
cooldown) · 9-B (retries can dup writes; idempotency key is the only
safe guarantee) · 10-B (silent continue masks bugs).

**Q7:** 1-A · 2-B (same envelope = uniform error handling) · 3-B · 4-B
(bounded; uncapped concurrency is rate-limit suicide) · 5-B
(structured fan-in) · 6-B · 7-A (merge results, not messages) · 8-B ·
9-B · 10-B (propagate, don't reset).

**Q8:** 1-B · 2-C · 3-B (Anderson 1972) · 4-C · 5-B (surface so model
doesn't lie about what happened) · 6-B · 7-B · 8-B · 9-B · 10-B
(audit + reproducibility require immutability).

→ Module 04 lessons complete. Run the examples; tackle the exercises
and Copilot drills before moving on to Module 05.
