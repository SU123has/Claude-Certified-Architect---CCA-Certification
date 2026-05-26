# Module 07 — Exercises

Five exercises plus a synthesis. Close the references and try
first.

---

## E7.1 — Eval design {#e71}

You're shipping prompt v2 of a customer-intent classifier (5
intents: `billing`, `tech`, `refund`, `account`, `other`). v1 has
been in production 3 months; you have logs of 8,000 conversations
with model labels but no ground truth.

Design the eval. List, in order: (a) the golden-set construction
strategy, (b) the scoring approach, (c) the statistical test for
v2-vs-v1, (d) the minimum sample size, (e) what you'd put on a
weekly dashboard.

### Reference

(a) **Golden set:** stratified random sample of 300-500 from
production logs (60 per intent), human-labeled by two raters.
Compute Cohen's kappa between raters; if < 0.7, fix the
guidelines. **Plus** a hand-curated adversarial slice of 50
known-hard cases (ambiguous, multi-intent, edge categories).

(b) **Scoring:** exact-match against human labels (deterministic;
no LLM-judge needed for classification).

(c) **Statistical test:** McNemar's test on paired binary
correct-vs-incorrect for v1 and v2 on the same examples.

(d) **Minimum sample size:** to detect a 3% absolute improvement
at 80% power, α=0.05, with paired binary outcomes, you need
~500-700 paired observations (rough rule). Below ~300 you can't
reliably distinguish 3% effects from noise.

(e) **Weekly dashboard:** overall accuracy (with confidence
interval), per-intent accuracy, kappa between current model and
the human-labeled golden, sampled production label distribution
drift, confusion-matrix delta vs last week.

---

## E7.2 — Trace instrumentation {#e72}

For the following agent function, list the spans you'd emit and
their parent-child structure, plus the attributes on each. Make
the trace useful for diagnosing "why was this request slow."

```python
def answer_question(question):
    intent = classify(question)           # llm
    if intent == "kb_search":
        docs = retriever.search(question, k=5)
        answer = synthesize(docs, question) # llm
    else:
        answer = direct_reply(question)     # llm
    return validate(answer), answer
```

### Reference

```
agent.request                  attrs: agent.version, intent (set after classify)
├── llm.call (classify)        attrs: model, input_tokens, output_tokens, cost_usd
├── retrieval.search           attrs: retriever, top_k, query_hash, latency_ms
│   └── (per-source fetches)   attrs: index_version, candidate_count
├── llm.call (synthesize)      attrs: model, input_tokens, output_tokens,
│                                      cache_read_tokens, cost_usd, stop_reason
└── validation.run             attrs: validator, passed, failures
```

Always record `error.category` if a step errors. The trace makes
"slow sometimes" debuggable in one read — you immediately see
whether retrieval, classification, or synthesis owns the tail.

---

## E7.3 — STRIDE a refund agent {#e73}

An agent has tools: `lookup_customer`, `search_orders`,
`issue_refund(amount)`, `email_customer(template, vars)`. Walk
STRIDE; for each letter, give the most realistic threat scenario
and the primary mitigation.

### Reference

| Letter                       | Scenario                                                            | Mitigation                                                            |
| ---------------------------- | ------------------------------------------------------------------- | --------------------------------------------------------------------- |
| **S** Spoofing               | Indirect injection makes agent treat upload as if from VIP customer | Session-derived `customer_id`; never trust LLM-emitted IDs            |
| **T** Tampering              | Email template variables injected through user input                | Templated `email_customer`; allow only declared vars                  |
| **R** Repudiation            | No record of who/why for a $4,000 refund                            | Audit log: per-tool span with rationale + reviewer if any             |
| **I** Information disclosure | Agent leaks other customer's order via cross-tenant lookup          | `lookup_customer` scoped by session tenant; never accept arbitrary ID |
| **D** Denial of service      | Adversarial doc forces 50-turn loop                                 | Per-session iteration + token + cost budget caps                      |
| **E** Elevation of privilege | Indirect injection causes `issue_refund(50000)`                     | Cap on direct `issue_refund` + queue large refunds to humans          |

Mnemonic: **STRIDE = "Spoof, Tamper, Repudiate, Info-leak,
Deny, Elevate."**

---

## E7.4 — Cost cuts under a budget {#e74}

You spend $30k/mo on Opus across a research agent that runs ~10k
sessions/mo. Average session: 30 LLM calls totaling 60k input
tokens + 8k output tokens. p95 latency 22s. The CEO wants
cost halved within a sprint. Sketch your plan, gated by eval.

### Reference

Plan, in priority order:

1. **Prompt cache the system prompt + tool defs + few-shot
   examples.** If those are ~6k tokens stable per session, and
   the average session has 30 calls, you're already paying for
   them 30× — caching them collapses ~5-6k tokens × 29 calls to
   cache reads at 10%. Expected cost cut: ~25%.
2. **Route classification + extraction sub-steps to Haiku** —
   measure per-step accuracy first. If Haiku is ≥95% of Opus on
   those sub-steps, switching them is dominant. Expected cost
   cut: ~30-40% on those calls. With ~40% of calls eligible,
   ~15-20% total cost reduction.
3. **Keep Opus only for synthesis** (the final answer step) —
   that's where errors are most visible to users.
4. **Eval gate.** Run the golden set under (new) routing; require
   no statistically significant regression (McNemar p > 0.05)
   and no per-slice regression > 2%.
5. **Latency win bonus:** Haiku is also faster, so latency
   improves in parallel. Parallelize independent retrievals.
6. **Re-measure weekly.** Cost optimizations rot as the agent
   evolves.

Together, expected cumulative cost cut: 50-65%; latency cut:
30-50%.

---

## E7.5 — LLM-judge calibration {#e75}

You set up an LLM-as-judge for "did the agent's answer cite the
right sources?" After running it on a 100-example human-labeled
set, kappa is 0.42 (moderate). What are the three most likely
problems, and what's the fix for each?

### Reference

1. **Rubric is too vague.** "Did it cite the right sources" leaves
   the judge to interpret "right." Fix: replace with a structured
   schema — "for each cited source, output (cited, supports_claim,
   verbatim_match_passes)". Specificity raises kappa.
2. **Self-preference / same model.** Judge is the same model that
   produced the answer. Fix: judge with a different model
   (different family if available); or use multi-judge majority.
3. **Position bias.** Pairwise judgments biased by order. Fix:
   randomize order, run both orderings, report agreement rate.

Bonus: if the human labelers themselves disagree at κ < 0.7, the
_rubric_ is the problem, not the judge. Fix the rubric first.

---

## E7.6 — Synthesis: production-readiness checklist {#e76}

For the research-assistant capstone, write the production-
readiness checklist covering all four lessons. Group by:

- Evaluation
- Observability
- Security
- Cost & latency

What's a minimum to ship? What's the "should have within 90 days"?

### Reference (minimum ship)

**Evaluation**

- Stratified golden set ≥300 examples, version-controlled.
- Per-slice metrics + McNemar against last-shipped version.
- LLM-judge calibrated (κ ≥ 0.6).
- Drift dashboard from sampled production traces.

**Observability**

- OTel-style traces for every request.
- Token usage + cache reads/writes + cost per call recorded.
- Tail-based sampling for errors/escalations/cost outliers (≥95% capture).
- Structured JSON logs with trace_id correlation.

**Security**

- Capability registry; no broad tool grants.
- Untrusted-data fencing for all user-uploaded content.
- Secret redaction on all logs.
- High-stakes actions queued for human approval.
- STRIDE review document for the deployed tool set.

**Cost & latency**

- Prompt caching on stable prefixes.
- Per-session budget caps (tokens / cost / iterations / wall-clock).
- Model routing measured (Haiku for sub-steps where ≥95% of Opus).
- Streaming + parallel-safe tool calls.

→ Capstone-7 territory.
