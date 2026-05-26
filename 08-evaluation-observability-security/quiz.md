# Module 07 — Quiz Q13

20 questions spanning evaluation, observability, security, and
cost/latency. Cross-cutting domain. Aim for ≥16/20.

---

### 1. The minimum viable eval is

- A. A handful of cases tried by eye.
- B. **A versioned golden dataset run on every change with
  archived results.**
- C. Production telemetry alone.
- D. An A/B test in production.

### 2. The right scorer for an open-ended generative output is

- A. Always exact-match.
- B. Always LLM-as-judge.
- C. **Deterministic checks where possible; LLM-judge (with
  calibration) only when not.**
- D. BLEU score.

### 3. Cohen's kappa corrects raw agreement for

- A. Sample size.
- B. **Agreement expected by chance.**
- C. Inter-class imbalance.
- D. Rater fatigue.

### 4. McNemar's test is the right statistic when

- A. Two independent groups are compared on a continuous outcome.
- B. **Two versions are compared on the same examples with paired
  binary outcomes.**
- C. Multiple raters classify items.
- D. Ranking quality is measured.

### 5. A 4% improvement on 50 paired examples

- A. Justifies shipping.
- B. **Is well within noise; collect more data or accept null.**
- C. Should be confirmed by a t-test.
- D. Means kappa is high.

### 6. Two LLM judges agree 70% of the time on a balanced 2-class

task. Approximate kappa is

- A. 0.70.
- B. **≈ 0.40 (moderate).**
- C. 0.90.
- D. Negative.

### 7. The lead pillar of observability for agent systems is

- A. Metrics.
- B. Logs.
- C. **Traces.**
- D. Alerts.

### 8. A `parent_span_id` field in OpenTelemetry exists to

- A. Indicate request priority.
- B. Identify the calling user.
- C. **Reconstruct the causal tree of operations.**
- D. Persist across restarts.

### 9. Tail-based sampling differs from head-based by

- A. Sampling later in the request lifecycle.
- B. Using less storage.
- C. **Deciding to keep a trace after it completes, biased toward
  interesting traces (errors, slow, expensive).**
- D. Sampling only the tail of long requests.

### 10. The most important attributes to add to an `llm.call` span are

- A. user_id, tenant_id, region.
- B. **model, input_tokens, output_tokens, cache_read_tokens,
  cost_usd, stop_reason.**
- C. correlation_id and timestamp only.
- D. Request body and response body.

### 11. The dominant prompt-injection attack vector for agents is

- A. Direct user injection in the chat.
- B. **Indirect injection through data the agent retrieves
  (documents, web pages, search results).**
- C. Compromised model weights.
- D. Stolen API keys.

### 12. The wall — not a layer — against high-stakes injection is

- A. Better system prompts.
- B. Output filtering.
- C. **Capability-scoped tools (the agent cannot do what it isn't
  given a tool for).**
- D. Sentiment detection.

### 13. The STRIDE letter mapping to "indirect injection causes

issue_refund(50000)" is

- A. T (tampering).
- B. I (information disclosure).
- C. **E (elevation of privilege).**
- D. R (repudiation).

### 14. Secrets in tool outputs

- A. Are fine if the LLM doesn't echo them.
- B. **Should be redacted by the tool itself before injection.**
- C. Should be replaced by the LLM after retrieval.
- D. Are necessary for the LLM to call APIs.

### 15. The highest-value single cost lever for a tool-heavy agent

with a stable system prompt is

- A. Switch from Opus to Sonnet for everything.
- B. **Prompt caching on the stable prefix.**
- C. Reduce output_tokens.
- D. Use the Batch API.

### 16. Anthropic's Batch API is appropriate for

- A. Real-time chat.
- B. Customer-facing agents.
- C. **Bulk processing with ≤24h SLA (evals, backlogs, nightly
  summarization).**
- D. Code completion.

### 17. Haiku-as-subagent works when

- A. The full task can be done by Haiku.
- B. **Per-step measurement shows Haiku's accuracy ≥ ~95% of the
  higher-tier model on that specific sub-step.**
- C. Cost is the only constraint.
- D. Latency is the only constraint.

### 18. Little's Law says

- A. Tail latency = mean latency × 10.
- B. **L = λW: average in-flight = arrival rate × average
  latency.**
- C. Throughput = 1 / latency.
- D. Concurrency scales linearly with cores.

### 19. λ = 8 rps, W = 1.5 s, concurrency_limit = 10. The system is

- A. Stable with 25% headroom.
- B. **Unstable (L = 12 > 10) and will queue without bound.**
- C. Stable but slow.
- D. Cannot be determined.

### 20. The right way to verify a cost optimization is

- A. Watch the bill the next month.
- B. Trust the percentage Anthropic reports.
- C. **Re-run the golden set; require no statistically significant
  accuracy regression before shipping.**
- D. Survey customers.

---

## Answer key & rationales

1-B · 2-C · 3-B · 4-B · 5-B · 6-B · 7-C · 8-C · 9-C · 10-B
11-B · 12-C · 13-E · 14-B · 15-B · 16-C · 17-B · 18-B · 19-B · 20-C

Recurring exam shapes tested:

- **Golden + statistics + slicing**, not vibes (Q1-Q6, Q20).
- **Traces > metrics > logs for agents** (Q7-Q10).
- **Indirect injection + capability security** is the security
  meta-pattern (Q11-Q14).
- **Prompt caching + model routing** are the dominant cost levers
  (Q15-Q17).
- **Little's Law for capacity planning** (Q18-Q19).
