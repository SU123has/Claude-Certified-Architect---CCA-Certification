# CS12.3 — Sampling theory, data lineage, provenance

> _"In God we trust; all others must bring data — provenance
> included."_ — adapted from W. Edwards Deming.

Two concepts that are the same algebra under the hood: **how do
you pick the right subset of data** (sampling), and **how do you
prove what generated this data** (lineage).

Both matter directly for M06's human-review and provenance
patterns; both have decades of theory you can lean on.

## Part 1 — Sampling

The basic problem: you have a population of $N$ items, you have
budget for $n \ll N$. You need a procedure for picking $n$ items
such that your inferences from the sample generalize to the
population.

### Simple random sampling

Each item has equal probability $n/N$ of being picked.

**Pros.** Unbiased estimates. Easy to implement. Confidence
intervals are textbook.

**Cons.** **Inefficient when the variance is concentrated in a
small subgroup.** If 1% of your items are "interesting" and 99%
are routine, simple random sampling spends 99% of its budget on
routine items.

### Stratified sampling

Partition the population into **strata** (mutually exclusive,
collectively exhaustive). Sample each stratum at a rate
proportional to its _importance_, not its _size_.

For $K$ strata of sizes $N_1, ..., N_K$ and sampling rates
$f_1, ..., f_K$, the estimated total is:

$$
\hat{T} = \sum_{k=1}^{K} \frac{1}{f_k} \sum_{i \in S_k} y_i
$$

Where $S_k$ is the sampled set in stratum $k$.

**Variance is minimized** when sampling rate is proportional to
$\sigma_k$ (within-stratum standard deviation). This is
**Neyman allocation**: spend more budget where the data is more
variable.

**For agent QA:**

- High-variance strata (novel vendors, low-confidence outputs,
  high-value docs) → high sample rate.
- Low-variance strata (routine docs from established vendors) →
  low sample rate, but **not zero**.

The "not zero" matters: you need a small **control sample** of
the routine stratum to detect _drift_ — the day when "routine"
stops being routine. M06.4's `control_fraction` is this.

### Reservoir sampling

You're streaming through $N$ items but don't know $N$ in advance.
You want a uniformly random sample of size $n$.

**Algorithm R** (Vitter, 1985):

```
fill reservoir with first n items
for i in n+1 .. N:
    j = uniform_random(1, i)
    if j ≤ n:
        reservoir[j] = item_i
```

After processing all $N$ items, the reservoir holds a uniformly
random sample of size $n$ — and you only ever held $n$ items in
memory.

This is the basis of distributed sampling and is implemented in
most stream-processing frameworks. For agent logs: stream all
events through a reservoir to keep a sample for offline review.

### The bias trap

You can't "sample" after filtering and call it random. If you
review only items the agent _escalated_, you're learning the
behavior on escalations, not on the population. The cases where
you most need data — the silent successes that should have been
escalated — are systematically absent.

The fix: **sample from the population, then stratify by outcome;
not the reverse.**

## Part 2 — Data lineage and provenance

**Lineage** is the answer to "where did this value come from?"
**Provenance** is the answer to "what process produced this value
in this state?" In practice the terms overlap; lineage tends to
be the structural ancestry, provenance the _full audit trail_
including who/what/when/why.

### Why it matters

A finance team uses the agent's output. A regulator asks: "Why
did your system tell the customer X?" Acceptable answer: "Here
is the source paragraph, the prompt that processed it, the model
version, the timestamp, the post-validation log, and the human
reviewer's sign-off."

Without provenance, you cannot:

- Reproduce a result.
- Defend an audit.
- Diagnose a regression (is the model worse, or did the upstream
  data change?).
- Honor a "right to be forgotten" request (you need to know which
  downstream artifacts contain a deleted source).

### The lineage graph

Every output is a node in a directed acyclic graph (DAG) whose
ancestors are its inputs.

```
source_docs ──► retrieved_chunks ──► extracted_claims ──► validated_answer
                       │
                       └──► per_source_extractions
prompt_version ────────────────────────────────────────►   │
model_version ─────────────────────────────────────────►   │
                                                            ▼
                                                      final_response
```

A well-instrumented agent system writes this DAG to durable
storage. Then "where did this number come from?" is a graph
traversal — not a forensic investigation.

### Open standards

- **W3C PROV** — generic provenance data model: Entity, Activity,
  Agent. Verbose but interoperable.
- **OpenLineage** — open-source lineage spec popular in data
  engineering (dbt, Airflow, Spark).
- **Sigstore / SLSA** — supply-chain provenance for software
  artifacts. Same idea applied to code.

You don't have to adopt these. You do have to record the
equivalent.

### What to record per LLM call

| Field                         | Why                                   |
| ----------------------------- | ------------------------------------- |
| `model`                       | Reproducibility; A/B comparison       |
| `model_version`               | Same                                  |
| `temperature`, `top_p`        | Same                                  |
| `prompt_hash`                 | Detect prompt drift; compare versions |
| `tool_definitions_hash`       | Same                                  |
| `input_hash`                  | Detect input distribution shift       |
| `request_id` / `response_id`  | Cross-reference with provider logs    |
| `usage` (input/output tokens) | Cost attribution; capacity planning   |
| `latency_ms`                  | Performance regression detection      |
| `stop_reason`                 | Detect truncation                     |
| `tool_calls`                  | Full tool invocation graph            |
| `validation_results`          | Per-claim provenance status (M06.5)   |
| `human_reviewer`              | Audit trail; reviewer-effect analysis |
| `user_id` (hashed)            | PII-safe attribution                  |
| `session_id`                  | Join across multi-turn                |
| `timestamp`                   | Obvious; UTC, with timezone           |

Storing this is cheap. Not storing it costs you the next
incident.

### Claim-level lineage

The M06.5 provenance validator outputs _claim-level_ lineage:
every assertion in the final answer is tagged with the source
paragraphs that produced it, the model version that synthesized
it, and the validation status.

This is the _exam-relevant_ form of lineage: it's not just "where
did this row come from" but "where did this _factual statement_
come from." That granularity is what enables:

- Closed-world citations (the model may not cite unknown sources).
- Verbatim-quote validation (every claim has a verifiable
  fingerprint into a source).
- The three-status rendering (well_established / contested /
  model_inference).

Build the storage layer to record this and you've made future
audits trivial.

## What to memorize

- Simple random sampling is unbiased but inefficient under variance concentration.
- Stratified sampling with Neyman allocation minimizes variance.
- Reservoir sampling gives a uniformly random sample from a stream.
- "Sample-then-filter" preserves randomness; "filter-then-sample" destroys it.
- Lineage = DAG of inputs → outputs; provenance = full audit trail.
- Per-LLM-call: record model+version+prompts+inputs+outputs+validation+reviewer.
- Claim-level lineage is what makes M06.5's provenance rendering work.

## Reading

- Cochran, _Sampling Techniques_ (1977) — the textbook.
- Vitter, _Random Sampling with a Reservoir_ (1985).
- W3C PROV-DM — _PROV Data Model_ (2013).
- _Data Lineage_, Cui & Widom (2001).
- Buneman & Tan, _Data Provenance: What next?_ (2018).
