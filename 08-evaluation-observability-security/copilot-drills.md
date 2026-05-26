# Module 07 — Copilot drills

Eight drills covering evaluation, observability, security, and
cost. Run each against Claude _and_ Copilot. Where the answers
diverge, your knowledge is shaky.

---

### D7-1 · Eval harness design

> _"I'm building a customer-intent classifier with 6 intents.
> Design the full eval harness: (a) golden-set construction
> (size, stratification, labeling protocol), (b) scoring strategy,
> (c) statistical test for shipping v2 over v1, (d) minimum sample
> size for detecting a 3% improvement at α=0.05 / power 0.8,
> (e) weekly drift-monitoring dashboard, (f) protocol for adding
> production escapes to the golden set."_

---

### D7-2 · LLM-judge calibration

> _"I have an LLM-as-judge that scores answer faithfulness 1-5.
> Initial kappa vs humans is 0.45. Walk through the diagnostic
> tree: which of (rubric vagueness / self-preference / position
> bias / human-labeler disagreement) is most likely, the test for
> each, and the fix. Include the final calibrated judge prompt
> and the cross-validation procedure that proves it stuck."_

---

### D7-3 · OTel trace instrumentation

> _"Here's an agent function (paste). Add OpenTelemetry-style
> spans following the convention `agent.request`, `agent.iteration`,
> `llm.call`, `tool.invocation`, `retrieval.search`,
> `validation.run`. Record `model`, `input_tokens`,
> `output_tokens`, `cache_read_tokens`, `cost_usd`, `stop_reason`,
> `tool.outcome`, `error.category`. Propagate trace context.
> Show me both the instrumented code and a sample trace I can
> paste into a runbook."_

---

### D7-4 · Tail-based sampling design

> _"I run 100k agent sessions/day and can store traces for ~5%.
> Design a tail-based sampling policy that captures: 100% of
> errors, 100% of human escalations, 100% of >$1 sessions,
> 100% of >p95 latency, plus a 0.5% random baseline. Express as
> pseudo-code returning keep/drop + reason. Include the
> dashboard exemplar wiring."_

---

### D7-5 · Prompt-injection defense

> _"Here's my support agent's system prompt and tool list (paste).
> Identify the OWASP-LLM threats that apply, prioritized by
> severity × likelihood. For each, the attack scenario, the
> defense layer that blocks it (input filter / fence / capability
> / output filter / human review), and a concrete code change.
> End with the STRIDE table for the tool set."_

---

### D7-6 · Secret hygiene audit

> _"My agent reads files, calls APIs, and logs everything to
> CloudWatch. Walk me through the audit: (a) where could secrets
> end up that shouldn't (prompts, tool outputs, logs, dashboards,
> error messages)? (b) for each, the detection (scanner, schema,
> filter), and the remediation (redaction, scoping, rotation).
> Write the redaction regex set."_

---

### D7-7 · Cost cut without accuracy loss

> _"My usage breakdown: 10k sessions/mo, avg session 25 LLM calls,
> 60k input + 8k output tokens, all on Opus. Bill: $30k/mo.
> Latency p95 22s. Cut cost 50%, latency 30%, no accuracy
> regression. Identify the 3 highest-leverage optimizations in
> priority order, with expected impact (citing the math), and
> the eval gate for each."_

---

### D7-8 · Capacity planning

> _"My agent has λ = 12 rps mean, 25 rps peak. Service time
> distribution: p50 = 1.2s, p95 = 4.5s, p99 = 12s. Apply
> Little's Law: what concurrency limit do I need to keep
> utilization < 0.7 at peak? Then: how do I detect we've crossed
> the instability boundary in production? What's the alert?
> What's the graceful-degradation action?"_

Run these against Claude _and_ against Copilot. Where the answers
differ, that's where your knowledge is shaky.
