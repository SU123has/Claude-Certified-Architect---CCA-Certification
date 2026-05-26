# Lesson 7.2 — Observability: traces, spans, token & cost telemetry

> **Scenario (predict before reading).** Your agent is "slow
> sometimes." Sometimes p50 is 2s, sometimes 30s. The user-visible
> metric is "average latency" — it looks fine. Engineering blames
> the model; ops blames retrieval; the model team blames tool
> calls. Nobody can prove who's right because the system emits one
> log line per request: `"completed in 14821ms"`. What do you
> build, and what does it tell you on day one? _Answer at the
> bottom._

---

## 1. Observability vs monitoring

These get conflated. They're different:

- **Monitoring** answers _known questions_: "Is the error rate
  above 1%?" Dashboards, alerts, SLO burn rates.
- **Observability** answers _unknown questions_: "Why was
  request abc123 slow yesterday afternoon between 14:32 and
  14:36?" Traces, structured logs, exemplars.

You need both. A monitoring-only stack lets you know **that**
something is broken; an observability stack lets you find out
**why**. For an LLM agent — where the failure modes are largely
emergent — observability matters more than it does for a typical
CRUD service.

## 2. The three pillars (and why they're not equal)

Classical "three pillars of observability":

| Pillar      | What it is                                      | Strength               |
| ----------- | ----------------------------------------------- | ---------------------- |
| **Metrics** | Pre-aggregated numeric counters, gauges, timers | Cheap, dashboard-ready |
| **Logs**    | Time-stamped text or structured events          | Searchable, narrative  |
| **Traces**  | Causal graph of an operation across components  | Diagnostic gold        |

For agent systems, **traces are the lead pillar** — because
agents are inherently a tree of operations (model call → tool call
→ tool call → model call → ...) and you can't reason about the
whole tree from metrics or logs alone.

## 3. OpenTelemetry data model

OpenTelemetry (OTel) is the industry-standard observability spec.
You should be able to draw this on the back of a napkin:

- **Trace** — one end-to-end request. Identified by `trace_id`.
- **Span** — one operation within a trace. Has `span_id`,
  `parent_span_id`, `name`, `start_time`, `end_time`, `status`,
  `attributes` (key/value), `events` (timestamped logs),
  `links` (cross-trace references).
- **Context** — the propagation envelope that carries
  `trace_id` + `span_id` across process / RPC boundaries (often
  in HTTP headers as `traceparent`).
- **Baggage** — application-level key/value metadata that
  propagates with the context. Use for things like `tenant_id`,
  `feature_flag`, `eval_run_id` you want available everywhere.
- **Resource** — process/service-level attributes (service name,
  instance, region).

A trace forms a directed tree of spans. The root span has no
parent; children point to their parent via `parent_span_id`.

```mermaid
graph TD
    A[POST /chat<br/>2840ms] --> B[messages.create #1<br/>1430ms]
    B --> C[tool: search_kb<br/>820ms]
    C --> D[vector_db query<br/>740ms]
    B --> E[tool: lookup_customer<br/>110ms]
    A --> F[messages.create #2<br/>980ms]
    F --> G[output validation<br/>180ms]
```

That's an agent trace. Looking at it, you can see immediately:
the vector DB is 90% of the first tool call, and the second model
call is responsible for a third of total latency.

## 4. What to instrument in an agent system

The non-obvious-but-essential list:

| Span name                    | Attributes                                                                                                                                                         |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `agent.request`              | `agent.version`, `user_id_hash`, `session_id`                                                                                                                      |
| `agent.iteration` (per loop) | `iteration.number`, `iteration.reason` (continue/stop)                                                                                                             |
| `llm.call`                   | `model`, `model_version`, `temperature`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `stop_reason`, `tool_calls_count`, `cost_usd` |
| `tool.invocation`            | `tool.name`, `tool.input_hash`, `tool.outcome` (ok/err/timeout), `error.category`                                                                                  |
| `retrieval.search`           | `retriever`, `top_k`, `index_version`, `query_hash`                                                                                                                |
| `validation.run`             | `validator`, `passed`, `failures` (list)                                                                                                                           |
| `human.review`               | `reviewer_id_hash`, `verdict`, `latency_minutes`                                                                                                                   |

Most teams miss `cache_read_tokens` and `cache_write_tokens`
(M07.4 will dig into this) and `error.category` (M06.2). Without
the latter, "tool errors" is a single number and you can't tell
flaky-from-broken.

## 5. Token & cost telemetry

Every `llm.call` span must record:

- `input_tokens`, `output_tokens`, `cache_read_tokens`,
  `cache_write_tokens` (from `Usage` on the response).
- `cost_usd` computed from a versioned price table.
- `latency_ms`.

These flow up into per-trace aggregates (`trace.total_cost_usd`,
`trace.total_tokens`), enabling questions like:

- "Cost per session by feature."
- "p99 cost for support tickets that get escalated."
- "Tokens per turn distribution; outliers."
- "Cache hit-rate week-over-week."

If you don't record this, you can't optimize it. The first time
you do it, you'll be surprised by the long tail: a small fraction
of sessions consume the majority of the spend.

## 6. Sampling: head-based vs tail-based

You can't trace 100% of requests at scale; it costs too much in
storage and processing.

- **Head-based sampling** — decide at the root whether to record
  the trace (e.g., 1% random + 100% of slow requests). Simple,
  cheap, but you may miss the interesting case.
- **Tail-based sampling** — buffer the whole trace and decide
  after it completes (e.g., keep all error traces, all >p95
  latency, 1% random of the rest). Catches the interesting
  cases, more expensive infrastructure.

For agents, **tail-based with bias toward interesting traces is
the right default**: every escalation, every validation failure,
every cost outlier should be captured; the routine majority can
be ≤1% sampled.

Combine with **exemplars**: each metric bucket retains a few
pointer trace IDs so you can drill from "p99 latency spiked" to
"here's a trace that contributed."

## 7. Correlation IDs and the LLM provider boundary

When you call Anthropic, the response carries a `request_id`
(in headers). **Always record this on the `llm.call` span**, so
when you need to dig into a specific call with Anthropic's
support team, you can quote the ID. Similarly, propagate your own
`trace_id` into the model prompt's metadata (or as a system-prompt
note) so model-side logs can be cross-referenced.

This is one-line-of-code instrumentation that saves you days
during an incident.

## 8. Structured logs are not optional

Free-text logs (`"completed in 14821ms"`) are dead-on-arrival in
any system that emits >1000 log lines/day. Every log line should
be a JSON record with:

- `trace_id`, `span_id` (from the active context).
- `timestamp` (UTC, ISO-8601).
- `level`, `service`, `event`.
- Domain-specific keyed fields.

Then logs are queryable, joinable to traces, and survive the next
person on-call. If your prod codebase has `print(...)` or
`logger.info(f"...")` with interpolated values, you'll feel that
pain at 2 AM.

---

> **Mini-exercise (do before reading on).** [exercises/README.md](../exercises/README.md#e72) — instrument a tiny agent loop with OTel-style spans.

> **Copilot drill.** Paste a single agent function (model call →
> tool call → model call) and ask Copilot: _"add OpenTelemetry
> spans following the convention `agent.iteration`, `llm.call`,
> `tool.invocation`. Record `model`, `input_tokens`,
> `output_tokens`, `tool.name`, `tool.outcome`, `error.category`.
> Propagate context. Show me both the span structure and a sample
> trace I can paste into a doc."_

> **Scenario answer.** Day-one build: OTel-style trace per request
> with one span per model call, one per tool invocation,
> attributes for token usage and tool outcome. Re-run a "slow
> sometimes" sample and you'll see immediately which span owns the
> latency. Likely culprit: a specific tool (e.g., vector DB)
> whose p99 is 30s while its p50 is 50ms. The metric "average
> latency" hid this because the slow cases were rare. Now you can
> fix the tool (timeouts, caching, replica) instead of arguing
> about it.

## Key takeaways

- Monitoring ≠ observability. Agents need traces, not just
  dashboards.
- Spans form a tree; OTel is the standard data model
  (trace_id / span_id / parent_span_id / attributes / events).
- Instrument `agent.request`, `agent.iteration`, `llm.call`,
  `tool.invocation`, `retrieval.search`, `validation.run`,
  `human.review`.
- Always record token usage, cache reads/writes, cost, and
  `error.category`.
- Tail-based sampling biased toward interesting traces (errors,
  escalations, cost outliers) — not uniform random.
- Cross-reference Anthropic `request_id` and your own `trace_id`.
- Structured JSON logs joined on trace_id are how you investigate
  at 2 AM.
