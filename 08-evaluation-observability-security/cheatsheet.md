# Module 07 — Cheatsheet

One page. Memorize the **bold** bits.

---

## Evaluation

**Vibes-based is not an eval.** Build a versioned golden set, score,
archive, gate on stats.

| Phase                    | Tool                                                 |
| ------------------------ | ---------------------------------------------------- |
| Score (closed-form)      | Exact match / regex / numeric / set-F1               |
| Score (open-ended)       | **LLM-as-judge with calibration** (κ ≥ 0.6 vs human) |
| Compare two versions     | **McNemar's test** (paired binary)                   |
| Inter-rater reliability  | **Cohen's kappa**                                    |
| Minimum-size for 3% lift | ~500-700 paired examples                             |

**Kappa scale:** < 0.2 slight · 0.2-0.4 fair · 0.4-0.6 moderate ·
0.6-0.8 substantial · 0.8-1.0 almost perfect.

**McNemar:** $\chi^2 = (b-c)^2 / (b+c)$. Significant when χ² > 3.84.
Small samples (b+c<25): use continuity correction $(|b-c|-1)^2/(b+c)$.

**Judge traps:** self-preference (use different model) · position bias
(randomize order, score both) · vague rubric (use structured tool
output with enum verdict + ordinal rubric scores).

**Golden-set rules:** version-controlled · stratified · grown from
production escapes · never leaked to training · keep frozen subset
for trend.

---

## Observability

**Traces are the lead pillar for agents.** Spans form a tree.

```
trace_id ← request
span_id ← operation
parent_span_id ← causal parent
```

**Instrument:**

| Span               | Attributes (non-exhaustive)                                                                                                                       |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `agent.request`    | agent.version, user_id_hash, session_id                                                                                                           |
| `agent.iteration`  | iteration.number, iteration.reason                                                                                                                |
| `llm.call`         | model, model_version, temp, input_tokens, output_tokens, **cache_read_tokens, cache_write_tokens**, cost_usd, stop_reason, latency_ms, request_id |
| `tool.invocation`  | tool.name, tool.outcome, **error.category**, input_hash                                                                                           |
| `retrieval.search` | retriever, top_k, index_version, query_hash                                                                                                       |
| `validation.run`   | validator, passed, failures                                                                                                                       |
| `human.review`     | reviewer_id_hash, verdict, latency_minutes                                                                                                        |

**Sampling:** tail-based, biased toward interesting (errors,
escalations, cost outliers, >p95 latency). 100% of those + ~1% random
of the rest. Always record Anthropic's `request_id` on `llm.call`.

**Logs:** structured JSON with `trace_id`. No free-text.

---

## Security

**OWASP-LLM Top 10 — memorize:** LLM01 Prompt Injection · LLM02
Insecure Output · LLM03 Data Poisoning · LLM04 Model DoS · LLM05
Supply Chain · LLM06 Sensitive Info Disclosure · LLM07 Insecure
Plugin · LLM08 Excessive Agency · LLM09 Overreliance · LLM10 Model
Theft. The big ones for agents: **01, 02, 06, 07, 08.**

**Injection types:**

- **Direct** — attacker types in chat.
- **Indirect** — attacker hides in retrieved data (the big one).
- **Exfiltration** — agent tricked into fetching attacker URL with
  secret in query.

**Defense in depth (no single layer suffices):**

```
input filter → untrusted-data fence → capability-scoped tools
→ output filter → human review for high-stakes
```

**Capability security is the wall.** Tools the agent doesn't have,
the agent cannot execute. Tier tools by amount; route large actions
through human approval queues.

**STRIDE for agents:**

| S Spoofing | Trust LLM-emitted IDs |
| T Tampering | Allow free-form template var injection |
| R Repudiation | No audit log on actions |
| I Information disclosure | Echo PII / leak system prompt |
| D Denial of service | Unbounded iteration / token budget |
| E Elevation of privilege | Indirect-injected refund call |

**Secrets:** never in prompts · never in tool outputs · never in
logs · scoped per-agent · rotated.

**MCP:** one server per capability domain · least-privilege OS
permissions · per-session tool allowlist · audit at the MCP
boundary.

---

## Cost & Latency

$$
\text{Cost} = \text{tokens-per-call} \times \text{calls-per-task} \times \text{price-per-token}
$$

**Top free wins** (do these first):

1. **Prompt cache** stable prefix. Cache reads ~10% of input
   price. Wins biggest on tool-heavy agents.
2. **Parallel tool calls** when independent. Collapses tool stage
   to max-of-latencies.
3. **Streaming.** Same total time, dramatically better perceived
   latency.

**Indicative pricing** (always confirm at anthropic.com):

| Model      | $/MTok in | $/MTok out |
| ---------- | --------- | ---------- |
| Opus 4     | 15        | 75         |
| Sonnet 4.5 | 3         | 15         |
| Haiku 4    | 0.80      | 4          |

**Model routing — Haiku-as-subagent:** measure per-step. Use Haiku
where its accuracy is ≥ ~95% of Sonnet/Opus. Keep best model on the
synthesizer.

**Batch API:** ~50% off, ≤24h SLA. Use for evals, backlogs,
nightly summarization. Never for user-facing.

**Little's Law:**

$$
L = \lambda W
$$

Target utilization < 0.7. Required concurrency:
$L / 0.7$ rounded up.

**Mandatory budgets per session:** token · cost · iteration · wall-
clock. Without these, worst case is unbounded.

**Every optimization eval-gated.** Re-run golden set; require no
significant accuracy regression (McNemar p > 0.05) before ship.

---

## CS adjacencies (CS13)

OTel data model · inter-rater reliability + statistical hypothesis
testing · STRIDE + capability-based security · queueing theory
(M/M/1, Little's Law, tail-at-scale).

---

## Numbers worth memorizing

- McNemar threshold: **χ² > 3.84** for p < 0.05.
- Continuity correction below **b+c < 25**.
- Kappa target for usable LLM judge: **≥ 0.6**.
- Sample size for detecting 3% lift: **~500-700 paired**.
- Prompt cache read: **~10%** of input price.
- Batch API: **~50%** off.
- Haiku → Sonnet → Opus: ~**4× → 5×** price steps.
- Tail-sampling random baseline: **~1%**.
- Target utilization for capacity planning: **< 0.7**.
