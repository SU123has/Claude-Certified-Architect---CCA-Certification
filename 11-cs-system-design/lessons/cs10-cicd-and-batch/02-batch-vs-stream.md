# CS10.2 — Batch vs stream

> _"All your difficulties come from the fact that you don't know
> what you're computing."_

Two processing styles dominate large-scale systems:

- **Batch**: process a _bounded_ dataset to completion.
- **Stream**: process an _unbounded_ dataset continuously.

These are the two roots of every modern data architecture
(Lambda, Kappa, etc.). The Anthropic Messages API is sync (~stream-
shaped, one request at a time); the Batches API is batch. Which
you pick changes everything about your system.

## Batch

Properties:

- Input is **bounded** (a file, a day, a partition).
- Time-to-result = job duration. **Throughput-optimized.**
- Reprocessing is trivial: rerun the job.
- Easy reasoning: outputs are a deterministic function of inputs.
- Failure handling: retry the job (idempotent).
- Resource use is **bursty**: full capacity for job duration, zero
  otherwise.

Tools: MapReduce (Hadoop), Spark batch, Beam batch, **Anthropic
Batches API**, BigQuery jobs, nightly cron.

Use when:

- Workload is bulk and embarrassingly parallel.
- Latency requirement is hours or days.
- You want maximum unit-economics: ~50% cost savings on Batches,
  spot-instance economics on Spark.

## Stream

Properties:

- Input is **unbounded** (a Kafka topic, a click feed, an LLM API).
- Time-to-result = per-event latency. **Latency-optimized.**
- Reprocessing requires replay infrastructure or windowing tricks.
- State management is hard: how much history do you keep?
- Failure handling: at-least-once vs at-most-once vs exactly-once
  delivery semantics. **(Read Kreps's "Log" paper at least once.)**
- Resource use is **steady**: provisioned for peak.

Tools: Kafka Streams, Flink, Beam streaming, Storm (RIP), **the
sync Anthropic API in a request handler**.

Use when:

- Events arrive continuously and need timely action.
- Latency requirement is sub-second to seconds.
- State is small or windowed.

## Lambda architecture

Nathan Marz, c. 2011. The original "both at once":

- **Speed layer** (stream) for fresh-but-approximate results.
- **Batch layer** (batch) for complete-but-stale results.
- **Serving layer** unifies them.

Pros: get sub-second latency _and_ eventual correctness.

Cons: **two codebases** for the same logic. Drift is inevitable.
Operational cost is real. Most teams under-invest in the batch
layer, over-rely on the speed layer, and end up with both bugs.

## Kappa architecture

Jay Kreps, c. 2014. The "just stream":

- One streaming pipeline.
- Reprocessing = replay from the log with a fresh consumer.
- Same code path for "now" and "yesterday."

Pros: single codebase, no drift.

Cons: needs a durable, replayable log (Kafka, Pulsar, etc.).
Bounded historical retention. Stream-only ergonomics for ad-hoc
queries are weaker.

For new systems, **Kappa wins** unless you have a concrete reason
to go Lambda.

## Where Claude fits

| Workload                            | Style  | Why                                    |
| ----------------------------------- | ------ | -------------------------------------- |
| Chatbot, interactive assistant      | Stream | Per-request latency rules.             |
| Code completion in IDE              | Stream | Sub-second latency.                    |
| Per-PR review                       | Stream | Per-PR latency matters.                |
| Nightly ticket tagging              | Batch  | Bulk, latency-tolerant.                |
| Eval over N prompts × M variants    | Batch  | Independent, bulk; 50% off.            |
| Document extraction (50k docs)      | Batch  | Independent, large N, no user waiting. |
| Daily user-summary digest           | Batch  | Per-user independent; nightly cadence. |
| Live agent during incident response | Stream | Latency, interactivity.                |

Every "AI feature" you'll ever build sorts into one of these two
columns. **Pick the column before you write code.**

## Hybrid patterns

The realistic answer in production is hybrid:

- **Hot path** (stream): user-facing requests, sync API, prompt
  caching, narrow tools.
- **Cold path** (batch): backfills, evals, audits, nightly
  reprocessing — Batches API.
- **Shared infrastructure**: the same tool definitions, the same
  schemas, the same prompts. **Diverge only where you must.**

This is the engineering version of "build the same prompt twice,
ship it through two transports." The cost difference is real (50%).
The latency difference is real (24h vs seconds). The _quality_
should be the same.

## A bestiary of failure modes

- **Stream pipeline used for batch work.** Pay full sync price for
  embarrassingly parallel work. Burn money.
- **Batch pipeline used for interactive work.** User waits hours.
  Burn trust.
- **No replay capability.** Bug in classifier → can't reprocess
  yesterday's data. Burn weeks.
- **Drift between speed and batch layers in Lambda.** Two answers
  for the same question. Burn credibility.
- **Latency budget exceeded silently.** Stream lag grows; nobody
  notices; user-facing latency degrades. Tail-latency lesson
  (CS10.3).

## Key takeaways

- **Bounded → batch. Unbounded → stream.** Pick before coding.
- Lambda = both (drift cost). Kappa = stream-only (replay cost).
- Anthropic: **sync API = stream, Batches API = batch**.
- Realistic systems are hybrid; share schemas/prompts, diverge on
  transport.
- The most common AI-product mistake is using the wrong column
  (sync for bulk, batches for interactive).
