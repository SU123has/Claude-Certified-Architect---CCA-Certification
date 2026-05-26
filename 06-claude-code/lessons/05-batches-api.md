# Lesson 5.5 — Message Batches API: 50% savings, 24-hour window

**Sub-lessons folded in:** 5.9 (Message Batches API).

> **Scenario (predict before reading).** You have 50,000 customer
> support tickets to categorize. Latency requirement: "tomorrow
> morning is fine." Budget pressure: "halve it if you can." Which
> API surface do you use, and what changes about the failure-handling
> design vs your real-time agent? _Answer at the bottom._

---

## 1. Batch vs interactive — two API shapes

Anthropic's Messages API has **two flavors**:

| Flavor              | Latency                | Price            | Best for                           |
| ------------------- | ---------------------- | ---------------- | ---------------------------------- |
| **Standard (sync)** | Sub-second to seconds  | Full price       | Interactive agents, real-time chat |
| **Message Batches** | Up to **24 hours** SLA | **~50% cheaper** | Bulk, non-time-sensitive workloads |

The Batches API is the classic **batch vs stream** decision (CS10) at
the Anthropic-API level. Latency is traded for cost. **If a workload
can wait, the Batches API is the right answer.**

### The shape of a batch request

You submit a _batch_: a list of independent message requests, each
with an `external_id` you choose. The API returns a `batch_id`
immediately. You poll for status. When done, results are streamable
or downloadable.

```python
batch = client.messages.batches.create(requests=[
    {"custom_id": "ticket-001", "params": {...messages.create args...}},
    {"custom_id": "ticket-002", "params": {...}},
    ...
])

# Poll
while True:
    status = client.messages.batches.retrieve(batch.id).processing_status
    if status == "ended": break
    time.sleep(60)

# Download
for result in client.messages.batches.results(batch.id):
    handle(result.custom_id, result.result)
```

Key properties:

- **No tool use within a batch request, generally.** Each request
  is a standalone Messages call. (Check current docs for any
  evolution.) Batch is the right surface for _content
  transformation_, not for _agentic workflows_.
- **`custom_id`** ties each result back to your input. You manage
  the mapping.
- **Results may arrive out of order.**
- **Partial failures are normal.** Some requests in a 10k-batch may
  fail (rate-limit hiccups, transient errors). The batch reports
  per-request status.

---

## 2. When to use batches (and when not)

**Use batches when:**

- Workload is **non-interactive** (user not waiting).
- Items are **independent** (no shared state between requests).
- Item count is **large** (>~100; batches shine at thousands).
- Each item is **bounded** in tokens (you know roughly what's coming).
- The work can **tolerate 24h** latency in the worst case.

**Do not use batches when:**

- A user is waiting for a response. Interactive ⇒ sync API.
- Items are **dependent** (item 2's prompt depends on item 1's
  output — that's a workflow, not a batch).
- Requests need **tool use** in a loop. Use the agentic loop (M04)
  on the sync API.
- Per-item latency matters (e.g., real-time moderation).
- Items are **so few** that the orchestration overhead exceeds the
  savings (a batch of 5 isn't worth the polling complexity).

### The "embarrassingly parallel" test

Batches are the right answer for **embarrassingly parallel** workloads
— N independent computations with no inter-dependency. Examples:

- Tag 50k tickets with intent categories.
- Generate alt-text for 10k images (vision-enabled batches).
- Extract structured data from 100k legal docs.
- Score 20k essays against a rubric.
- Translate 5k product descriptions.
- Evaluate 1k model outputs against an eval set (Module 07!).

Counter-examples (NOT batch-friendly):

- "Triage and respond to the top 3 support tickets right now."
  (Interactive; latency-sensitive.)
- "Refactor this repo." (Stateful workflow with tool use.)
- "Negotiate a contract with the agent on the other side." (Loop +
  state.)

---

## 3. The 50% savings — what it pays for, what it costs you

Why 50% off? Because Anthropic gets to _schedule_ the work. Your job
joins a queue and runs when capacity is cheap. You give up:

- **Latency predictability** (could be 5 min, could be 23 hours).
- **The interactive loop** (no tool use in a loop, generally).
- **Streaming** (you get results in bulk).

You keep:

- The _same_ model.
- The _same_ output quality.
- All structured-output features (JSON, JSON Schema, etc.).
- All M02 prompt-engineering best practices.

CS lens: this is **time-shifting** load to flatten demand spikes.
Same idea as AWS Spot Instances, Google Preemptible VMs, Snowflake's
serverless billing model, electric utility off-peak pricing. The
provider has cheaper capacity when demand is low; they pass some of
that savings to customers who can wait.

---

## 4. Designing a batch pipeline

A reliable batch pipeline has these stages:

```
1. Plan     — count items, estimate tokens, decide batch size(s)
2. Submit   — chunk into batches; record (batch_id, custom_id range, submission_time)
3. Poll     — backoff polling; record state transitions
4. Reconcile — match results by custom_id; surface per-request failures
5. Retry    — re-submit failed/timed-out items (smaller batches, often)
6. Sink     — write results to durable storage; emit metrics
```

### Stage details

**Plan.** Don't submit one giant batch. Chunk into batches of
~10k items each (or whatever the per-batch limit is at your tier).
Multiple smaller batches give you:

- Faster first results (some finish quickly).
- Failure isolation (one batch's bad request doesn't sink the
  others).
- Easier retry granularity.

**Submit.** Persist `(batch_id, custom_id_min, custom_id_max,
submitted_at)` _before_ the API call. That way, if your process
crashes, you can recover and find your batches.

**Poll.** Exponential backoff (M04 L4.2). Start at 30s, cap at 5min.
24h SLA = ~288 polls at 5min cadence = trivial cost. Don't poll at
1s.

**Reconcile.** Each result has `custom_id`. Match to your input.
Some requests will have errors; classify by category (retryable vs
not, same taxonomy as M03 L3.2).

**Retry.** Failed items go into a smaller "retry batch." This is the
batch-pipeline equivalent of a dead-letter queue. Don't retry
forever — N=3 max, with each retry batch smaller and at a more
conservative model setting if useful.

**Sink.** Results go to durable storage (S3, Postgres, etc.) with
audit metadata (`batch_id`, `submitted_at`, `completed_at`, token
usage, cost). This is your event sourcing log (CS8).

---

## 5. Cost & queue-depth math (Little's Law applied)

Little's Law: `L = λW` where:

- `L` = average number of items in the system,
- `λ` = arrival rate,
- `W` = average time spent in the system.

For a batch pipeline:

- `λ` = items submitted per hour.
- `W` = time-in-system ≤ 24h (Batches SLA).
- `L` = items "in flight" at steady state ≤ `λ × 24h`.

If you submit 100k items/day, you have up to 100k items in flight
at any moment. Your **reconcile sink storage** has to handle that. Your
**retry queue** capacity also has to handle that. **The polling
cost** is trivial; the _consequences of slow reconciliation_ are not.

### Operational rules of thumb

- **Submission rate ≤ provider's daily quota.** Check tier limits.
- **Storage for results buffer ≥ 24h × λ × avg_result_size.**
- **Idempotency key per `custom_id`.** Don't double-process on
  redo.
- **Per-day cost = items × avg_input_tokens × batch_input_price +
  items × avg_output_tokens × batch_output_price.** Track per-day;
  alert on 2× baseline.

---

## 6. Failure modes specific to batches

| Failure                        | Detection                               | Response                                     |
| ------------------------------ | --------------------------------------- | -------------------------------------------- |
| Batch never reaches `ended`    | Polling timeout > 26h                   | Mark batch failed; re-submit                 |
| Per-request rate-limit         | Result has error `rate_limited`         | Re-submit that item in a smaller retry batch |
| Per-request validation failure | Result has error `invalid_request`      | Don't retry; surface to caller / human       |
| Quota exceeded at submit       | Submit returns 429                      | Backoff & re-submit (chunk smaller)          |
| Crash between submit and poll  | Lost `batch_id`                         | Restart from persisted `(batch_id…)` log     |
| Out-of-order results           | Always                                  | Normal; that's why `custom_id` exists        |
| Partial result corruption      | JSON parse failure on individual result | Per-item retry; do not abort the whole batch |

The mental model: **batches are an async distributed-task system**.
All the patterns you learned for distributed task queues (Sidekiq,
Celery, AWS Batch, GCP Dataflow) apply.

---

## 7. Eval pipelines as the killer batch use case

A staple use of batches: **eval runs**. You have:

- 1,000 eval prompts.
- 5 candidate models / prompt variants.
- 5 × 1000 = 5,000 inference calls.

Sync API: 5,000 sequential or rate-limited parallel calls; minutes
to hours of latency; full price.

Batches API: submit 5 batches of 1,000; come back later;
**50% off**. Eval-bench nightly run becomes affordable. This is
covered more deeply in M07.

---

## 8. Scenario answer

50,000 tickets, "tomorrow morning is fine," budget pressure:

- **Use the Batches API.** Independent items, non-interactive,
  large N, 24h fits.
- Chunk into ~5 batches of 10k each (for failure isolation).
- Persist `(batch_id, custom_id_range)` before each submit.
- Poll with 1-5 min backoff.
- Reconcile by `custom_id`; route per-item failures to a small retry
  batch.
- Sink results to a categorized output store with audit metadata.

Real-time agent vs batch design changes:

- No agentic loop (each item is standalone).
- No tool use (per-item prompt produces direct output).
- Per-item determinism (`temperature=0`) for reproducibility.
- Eval the _prompt_ once on a sample of 100 items before running on
  50k (cheaper failure mode).
- Cost tracked per-batch; alert if 2× baseline.

---

## Mini-exercise

→ [E5.5 — Batch or sync?](../exercises/README.md#e55)

## Copilot drill

> _"Design a `nightly-tagger.py` pipeline that submits all new
> support tickets (~5k/night) to the Batches API. Include: chunking
> strategy, durable submit log, polling with backoff, reconcile by
> custom_id, retry policy for per-item failures, sink to a Postgres
> table with idempotency on `custom_id`, OTel metrics (items
> submitted, items completed, items failed, p50/p95/p99 batch
> latency, $ spent), and a daily cost alert. Output Python with
> docstrings; assume `client.messages.batches` from the Anthropic
> SDK."_

## Key takeaways

- **Batches API** trades latency (up to 24h) for **~50% cost
  savings** on the same model.
- Use it for **embarrassingly parallel, non-interactive,
  large-N** workloads (tagging, extraction, eval). Don't use it for
  agentic workflows or latency-sensitive paths.
- A reliable batch pipeline has 6 stages: **plan, submit, poll,
  reconcile, retry, sink** — each with durability and audit
  requirements.
- Apply Little's Law to size storage and retries. `λ × 24h` is
  your worst-case in-flight count.
- **Eval pipelines** (M07) are the canonical batch use case at
  scale — you'll come back to this.
- Batches make a non-trivial chunk of the M05 exam surface; expect
  scenario questions about when to use them and how to design the
  failure handling.
