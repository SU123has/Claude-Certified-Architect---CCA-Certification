# Lesson 1.6 — The Message Batches API

> **Objective:** Know when to use Anthropic's **Message Batches API** instead
> of the synchronous Messages API, what its operational contract looks like,
> and the cost/latency trade-offs the exam tests.

> **Time:** ~25 min reading + 10 min drill.
> **Covers:** Q1 (foundations). Pairs with [Lesson 1.5](./05-messages-api-contract.md)
> (sync API) and [Lesson 1.2 §6](./02-tokens-context-cost.md#6-hidden-cost-prompt-caching)
> (caching).

---

## 🔑 Opening scenario

> _Your pipeline must extract structured fields from 250,000 invoices once a
> night. The current implementation fires 250k synchronous `messages.create`
> calls in parallel; you burn money on rate-limit retries and your p99
> latency is 47 s because of head-of-line blocking. What's the right tool?_

---

## 1. Sync API vs Batches API

The Messages API has **two** transports for the same underlying model:

| Aspect         | **Sync** (`messages.create`)        | **Batches** (`messages.batches.create`)  |
| -------------- | ----------------------------------- | ---------------------------------------- |
| Use case       | Interactive, user-facing            | Offline bulk processing                  |
| Latency        | Sub-second to seconds per request   | **Up to 24 h** SLA per batch             |
| Pricing        | Standard input / output token rates | **~50 % discount** on both               |
| Rate limits    | RPM + TPM ceilings, easy to hit     | Decoupled queue; soft limits much higher |
| Failure mode   | Per-request `429` / `5xx`           | Per-request `result.error` inside batch  |
| Max items      | 1 per call                          | **Up to 10,000 requests per batch**      |
| Streaming      | Yes (`stream=True`)                 | No (results polled / downloaded)         |
| Prompt caching | Yes (Lesson 1.2 §6)                 | Yes — cache hits across batch items      |

**Rule:** _If a human is waiting → sync. If a cron is waiting → batches._

---

## 2. The lifecycle

A batch is a long-running job with four observable states:

```
                       ┌──────────────┐
   POST /v1/batches ──▶│  in_progress │──┐
                       └──────────────┘  │
                              │           │  (any item failure here
                              ▼           │   is recorded inline,
                       ┌──────────────┐   │   not fatal to batch)
                       │ canceling /  │   │
                       │   ended      │◀──┘
                       └──────────────┘
                              │
                  ┌───────────┼───────────┐
                  ▼           ▼           ▼
              completed   canceled    expired (24 h)
                  │
                  ▼
          results_url   (download JSONL: one line per request)
```

Operationally:

1. **Construct** — assemble a JSONL of up to 10,000 entries; each is the
   same shape as a sync `messages.create` body, plus a `custom_id` for
   client-side correlation.
2. **Submit** — `client.messages.batches.create(requests=[...])` returns a
   `batch_id` and `processing_status="in_progress"`.
3. **Poll** — `batches.retrieve(batch_id)` until status is `ended`. The
   counters (`request_counts.succeeded / errored / canceled / expired`)
   tell you the per-item outcome before you download.
4. **Download** — pull the `results_url` (signed, ~29-day TTL) and stream
   newline-delimited JSON. Each line has `custom_id` + `result.type`
   (`succeeded` | `errored` | `canceled` | `expired`) + `result.message`
   or `result.error`.

> **Exam rule of thumb —** Treat the batch like a UNIX job: submit → poll →
> read results. _Never_ assume in-order delivery; always join on `custom_id`.

---

## 3. When to choose Batches

Use the Batches API when **all four** of the following are true:

- **No human in the loop** — a cron, ETL, nightly job, or scheduled report.
- **You can tolerate ≥ minutes of latency**, up to the 24-hour SLA.
- **Throughput dominates over latency** — you need 100k+ requests, not 100.
- **You can shard / restart cleanly** — items are independent; partial
  failure is recoverable by re-running the failed `custom_id`s.

Concrete fits:

- Nightly invoice / contract extraction.
- Periodic content classification (millions of social posts).
- Re-scoring an evaluation set when a prompt changes.
- Backfilling embeddings or summaries on historical archives.
- Generating synthetic training / eval data.

**Anti-fits** (use sync instead):

- Chat / copilot UI.
- Tool-use loops — batches don't support intra-request `tool_use` rounds;
  use sync for agentic loops (see [Module 04 L4.1](../../05-agentic-architecture/lessons/01-agentic-loop-lifecycle.md)).
- Sub-second latency requirements.

---

## 4. Cost & rate-limit math

The headline numbers (verify against the current pricing page):

- **~50 % discount** on both input and output tokens vs the sync API.
- **Prompt caching stacks** — cached prefixes still hit the cache, so on a
  batch with a 50-page shared system prompt you pay roughly:
  `0.5 × (cache_read_rate × shared_tokens + base_rate × per_item_tokens)`.
- **Rate-limit headroom is much larger** — batches don't consume your
  standard RPM/TPM budget. This is often the bigger win than the price cut.

Worked example: 250k invoices × 1.5k input tokens × 0.5k output tokens, with
a shared 10k-token system prompt under cache_control.

| Mode                | Approx token cost                                |
| ------------------- | ------------------------------------------------ |
| Sync, no cache      | 250k × (1.5k input + 0.5k output)                |
| Sync, with cache    | 250k × ((10k × 0.1×) + 1.5k input + 0.5k output) |
| **Batches + cache** | **0.5 × Sync-with-cache total**                  |

The batches discount is multiplicative with caching, not additive. _Both
levers compound._

---

## 5. Reliability patterns

### 5.1 Idempotent `custom_id`s

Use a deterministic ID — e.g., `sha256(payload)[:16]` or `f"invoice_{row_id}"`.
On retry of a failed item, the same ID makes deduplication trivial downstream.

### 5.2 Partial-failure handling

Inside the results JSONL, expect a mix:

```python
for line in results:
    rec = json.loads(line)
    if rec["result"]["type"] == "succeeded":
        persist(rec["custom_id"], rec["result"]["message"])
    elif rec["result"]["type"] == "errored":
        if rec["result"]["error"]["type"] in {"overloaded_error", "api_error"}:
            requeue.append(rec["custom_id"])     # retry next batch
        else:
            dead_letter.append(rec["custom_id"]) # validation / size error
```

Treat the results download exactly like a Kafka consumer: ack the
successes, dead-letter the unrecoverable, requeue the transient.

### 5.3 Backpressure & sharding

Anthropic caps in-flight batches per organisation. For very large jobs:

- Shard by `custom_id` prefix into N batches; submit serially or with a
  small worker pool.
- Snapshot the cursor (which `custom_id`s have been submitted) — a job
  killed mid-submission must be resumable.

### 5.4 Expiry

A batch that doesn't complete in 24 h transitions to `expired`. Anything
unprocessed is billed at zero. **Don't** treat `expired` as success — it
means _we didn't get to your work in time_. Plan capacity assuming an
expired-rate budget (usually <1 %, but spikes happen).

---

## 6. CS/SWE adjacency

> **Queue theory & Little's Law.** A batch is a classic **bounded-work
> queue**. Little's Law (`L = λ · W`) says throughput × latency = work in
> flight. Batches let Anthropic schedule against a _long_ W (24 h) for a
> _very high_ λ — that's where the 50 % discount comes from. Your sync
> requests, in contrast, demand tiny W and pay full price for the privilege.

> **Throughput vs latency.** Same fundamental trade-off as TCP Nagle vs no-
> delay, GPU batch vs single-sample inference, Kafka batched-produce vs
> per-record send. _Batch when you can amortise; stream when you can't wait._

> **Idempotency keys.** The `custom_id` is the same pattern Stripe uses for
> charges and Kafka uses for exactly-once semantics: a client-chosen,
> deterministic key turns "at-least-once delivery" into safe re-runs.

> **Dead-lettering.** Per-item `errored` records are the LLM equivalent of a
> DLQ — separate the transient (retry) from the poison-pill (inspect).

---

## 7. Operational checklist

Before you ship a batch pipeline:

- [ ] Items are independent (no cross-item state).
- [ ] `custom_id`s are deterministic and unique.
- [ ] Shared prefix is wrapped in `cache_control` (≥ 1k tokens).
- [ ] Polling uses exponential backoff (start 30 s, cap 5 min).
- [ ] Results download is streamed (don't load all of a 10k-row JSONL into
      RAM if records are large).
- [ ] Dead-letter and retry queues exist before first run.
- [ ] Expiry alerting wired (`status == expired` → page someone).
- [ ] Cost dashboard separates batch vs sync spend.

---

## 8. Exam pattern recognition

| Scenario excerpt                                          | Pick    |
| --------------------------------------------------------- | ------- |
| "User asks a question, gets answer in 2 s."               | Sync    |
| "Cron job at 02:00 processes yesterday's signups."        | Batches |
| "Agent calls tools in a loop until task done."            | Sync    |
| "Re-score 500k logged conversations after rubric change." | Batches |
| "Streaming chat UI."                                      | Sync    |
| "Backfill embeddings for 12 M historical documents."      | Batches |

> **Distractor to avoid:** "Batches API = parallel sync calls."
> No — Batches is a **separate transport** with its own queue, pricing,
> SLA, and rate-limit pool. Parallel sync calls still consume your RPM/TPM
> budget at full price.

---

## 9. Key takeaways

1. **Sync is for users; Batches is for systems.** Decide by _who is waiting_.
2. **~50 % discount + cache stacking** makes batches cost-decisive for any
   bulk workload above ~10k items.
3. **`custom_id` is the contract.** Deterministic, idempotent, the join key
   for every retry, audit, and dead-letter step downstream.
4. **24-hour SLA, not 24-hour guarantee.** Plan for an `expired` slice.
5. **Stack with caching** for layered savings: cache amortises the shared
   prefix, batches amortises the per-item discount.

Next → [Module 02 — Prompt Engineering as Architecture](../../03-prompt-engineering/)
