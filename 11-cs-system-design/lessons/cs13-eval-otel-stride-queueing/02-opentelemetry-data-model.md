# CS13.2 — OpenTelemetry data model in depth

> Companion to M07-L7.2. Tracing is the central pillar for agent
> observability. You need to understand the data model precisely
> because the exam will ask "what attribute goes where" and
> "how do you propagate context across processes."

This lesson goes one level deeper than M07-L7.2: into context
propagation, the W3C standards that make distributed tracing
work, and the operational concerns (sampling, exemplars,
resource attribution) that separate toy traces from a working
system.

---

## 1. The three pillars (in tension)

| Pillar  | Best at                                  | Worst at                              |
| ------- | ---------------------------------------- | ------------------------------------- |
| Logs    | Free-text events; low cardinality keys   | Reconstructing causality; aggregation |
| Metrics | High-throughput time-series; alerts      | Per-request investigation             |
| Traces  | **Causal reconstruction of one request** | Aggregate trends                      |

For LLM agents, **traces win.** Logs and metrics are
indispensable adjuncts, but a trace lets you ask "why was _this
specific_ request slow / expensive / wrong" — the most common
question.

---

## 2. The OTel data model (precise)

### Trace

A trace is a **directed acyclic graph of spans**, all sharing a
single `trace_id` (128-bit). The graph has exactly one root.

### Span

A span represents a single operation (an LLM call, a tool
invocation, a DB query). It has:

- `name`: short, low-cardinality. `llm.call`, NOT
  `llm.call.sonnet.with_temperature_0.7`.
- `span_id`: 64-bit. Unique within the trace.
- `trace_id`: 128-bit. Shared by all spans in the trace.
- `parent_span_id`: 64-bit or null (root).
- `start_time`, `end_time`: nanoseconds (UNIX epoch).
- `status`: `ok` / `error` / `unset`.
- `attributes`: dict of key → primitive (string, int, bool, double).
  **Stable schema; budget cardinality.**
- `events`: list of timestamped log-like records on the span.
- `links`: references to _other_ spans in _other_ traces (used
  for batched work).
- `kind`: `internal` / `client` / `server` / `producer` /
  `consumer`. Hint to UIs.

### Attribute conventions

The single biggest improvement to your traces: **use the
[OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) keys** where they exist. They are
not exhaustive for LLM workloads (yet), but use them where
applicable:

- `http.request.method`, `http.response.status_code`
- `db.system`, `db.statement` (truncated!)
- `server.address`, `client.address`
- `error.type` (use Python class name)
- `code.function`, `code.namespace`

For LLM-specific attributes there are emerging conventions
(`gen_ai.system = "anthropic"`, `gen_ai.request.model`,
`gen_ai.usage.input_tokens`, etc.). Use them — your tools will
catch up.

### Events vs attributes

- **Attributes** describe the span (cardinality-stable).
- **Events** are _things that happened during the span_. Use
  events for retries, tool calls within a single span, first-token
  latency, cache hits.

```python
with tracer.start_span("llm.call") as s:
    s.set_attribute("model", "claude-sonnet-4-5")
    t0 = time.time()
    response = client.messages.create(...)
    s.event("first_token", elapsed_ms=int((time.time()-t0)*1000))
    s.set_attribute("input_tokens", response.usage.input_tokens)
```

---

## 3. Context propagation

A trace usually crosses processes. The Anthropic API is a remote
service, but maybe more importantly, your _MCP servers, tool
runners, and downstream microservices_ are all separate
processes. Context propagation is how `trace_id` and
`parent_span_id` cross those boundaries.

### W3C TraceContext

The standard says: every HTTP request carries two headers:

- `traceparent: 00-{trace_id}-{parent_span_id}-{flags}`
  Example: `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01`
- `tracestate: vendor1=opaque,vendor2=opaque`

That's the entire interop protocol. Any tracing system that
respects it can pick up the trace where another left off.

### Baggage

Distinct from TraceContext. `baggage` carries key/value pairs
across processes that _aren't_ part of the span itself — e.g.,
`user_tier=enterprise` so all downstream spans can see it. The
OTel SDK propagates baggage via the `baggage` HTTP header.

### Practical: how to bind

```python
# Outbound HTTP from your agent process
def call_tool_server(url, payload, span):
    headers = {
        "traceparent": tracer.serialize_context(span),
        "baggage": "session_id=abc",
    }
    return httpx.post(url, json=payload, headers=headers)

# Inbound at the tool server
def handler(request):
    ctx = tracer.deserialize_context(request.headers.get("traceparent"))
    with tracer.start_span("tool.invocation", context=ctx) as s:
        ...
```

When your agent calls Anthropic, you do **not** propagate context
into Anthropic — but you should record the Anthropic
`response.id` (the `request_id`) on the `llm.call` span. That's
your bridge if you need to file a support ticket.

---

## 4. Sampling: head vs tail vs ratio

| Strategy                 | Decision when               | Stores                     | Caveat                                  |
| ------------------------ | --------------------------- | -------------------------- | --------------------------------------- |
| Head-based ratio         | At root span creation       | All spans of sampled       | Cheap; misses rare interesting traces   |
| **Tail-based**           | After full trace observed   | All spans of "interesting" | Requires buffering; needs **collector** |
| Ratio + always-on errors | At root + override on error | More than ratio            | OK for low-throughput systems           |

For an LLM-agent production system, tail-based is right because:

- Sessions are long (seconds to minutes).
- The interesting ones are rare (errors, escalations, $1+ sessions, tail latency).
- You want 100% capture of those, ~1% of routine.

Tail-based requires the **OpenTelemetry Collector** (or
equivalent) — a process buffers spans, waits for the trace to
finish, then decides whether to keep it. Build the policy
explicitly and version it like code.

### Exemplars

A metric with an exemplar attaches a `trace_id` to a sampled
datapoint. So when you see a p99 latency spike in Grafana, you
can click through to the specific trace. This is how you bridge
metrics (aggregates) back to traces (single requests). Set up
exemplars; they're the single highest-value observability
investment.

---

## 5. Resource and instrumentation scope

Every span belongs to a **resource** — the entity producing the
telemetry. Conventions:

```
service.name = "research-agent"
service.version = "2.3.1"
service.namespace = "research"
deployment.environment = "production"
host.name = "agent-pod-42"
```

Resource attributes apply to _all_ spans from this process. Set
them once, at SDK init. Don't re-set them per span.

**Cardinality budget.** Attributes that take a user_id, tenant_id,
or request-specific value are _span attributes_, not resource
attributes. Putting them in resource explodes the metric series
cardinality at the backend (Prometheus, Cloudwatch, etc.) and
will get expensive fast.

---

## 6. Operational gotchas

1. **Span names are low-cardinality keys** in most backends —
   don't put dynamic values in them.
2. **`db.statement` attributes** must be redacted/truncated to
   prevent PII and secret leakage.
3. **Trace ID is a _tool_ for humans.** Surface it in error
   pages: "If you contact support, include trace_id: X" so the
   support engineer can pivot straight to it.
4. **Always-on sampling for errors.** No matter your ratio, an
   error span should never be dropped.
5. **Latency = (end - start)**. Don't try to be clever — let the
   span record honestly. CPU vs wall clock confusions live here.
6. **Clock skew across services.** OTel timestamps come from each
   process; for child-spans-on-different-machines, the parent's
   end_time can be _before_ the child's start_time. Visualize
   tools handle this; don't compute durations across processes.

---

## Key takeaways

1. **OTel = trace_id (request) → spans (operations) with
   parent_span_id (causality).**
2. **W3C TraceContext** is the wire format (header
   `traceparent`); use the SDK to inject/extract.
3. **Tail-based sampling** is right for agents; biased toward
   interesting traces.
4. **Exemplars** bridge metrics back to traces — wire them up.
5. **Cardinality discipline** in attributes: high-cardinality
   values go in span attrs, not resource or span name.
6. **Always record Anthropic's `request_id`** on `llm.call`
   spans.

→ Pairs directly with M07-L7.2's instrumentation list.
