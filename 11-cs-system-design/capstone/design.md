# CS14 Capstone — Designing a Multi-Tenant LLM Platform

> **Scope.** A production platform that exposes Claude (and optionally other
> foundation models) to multiple internal teams or external customers
> ("tenants") through a single shared control plane. Tenants share compute
> economically but must NOT share data, traces, prompt caches, or blast
> radius. This document is both a study artifact for CS14 and the kind of
> design memo a senior engineer would author at a kick-off review.
>
> **How to use.** Read each section as both a _requirements_ doc and a _quiz_.
> Cover the bullets and the ASCII diagrams. The "Trade-off" callouts are
> exam-bait: they pair the obvious answer with the senior-engineer answer.

---

## 0. Goals, non-goals, and "definition of done"

| Aspect             | In scope                                                                    | Out of scope                             |
| ------------------ | --------------------------------------------------------------------------- | ---------------------------------------- |
| Tenants            | 10²–10⁴ tenants, each with own users, keys, quotas, and data                | A single-tenant SaaS (different problem) |
| Workloads          | Synchronous chat, agentic tool loops, async batch (`/v1/messages/batches`)  | Pre-training, fine-tuning model weights  |
| Models             | Claude Sonnet/Opus/Haiku, +1 fallback provider for failover                 | Hosting our own foundation model         |
| Reliability target | 99.9% control-plane availability, 99.5% successful first-attempt completion | 99.999% — different cost class           |
| Latency target     | p50 < 1 s for chat, p99 < 5 s; batch SLA 24 h                               | Sub-100ms (different product class)      |

**Done = a tenant can:** sign up → mint API keys → submit a request → see it
in their (and only their) traces → get charged for exactly the tokens they
spent → be cut off cleanly when they exceed their quota, with everyone else
unaffected.

> **Trade-off — Reliability vs cost.** Going from 99.9% → 99.99% control-plane
> typically multiplies infra cost ~3× (multi-region active-active, additional
> replicas, more aggressive failover testing). State the target up front so
> the rest of the design has a budget envelope.

---

## 1. Tenant isolation model

The strongest single design lever. Get this wrong and every other section
inherits the bug.

### 1.1 Three flavours of isolation

```
                  cost  ──────────────────────────►   isolation
                  per      shared everything                    pod-per-tenant
                  tenant   (single DB, single                   (dedicated DB,
                  ▼        Redis, single trace stream)          dedicated cache,
                                                                dedicated K8s ns)

Logical (row-level):    one DB, every row tagged `tenant_id`, RLS-enforced
Schema-per-tenant:      one DB, one schema per tenant
Pod-per-tenant:         dedicated infra slice per tenant
```

| Property                | Logical | Schema-per | Pod-per |
| ----------------------- | ------- | ---------- | ------- |
| Cost / tenant           | $       | $$         | $$$$    |
| Noisy-neighbour blast   | High    | Medium     | Low     |
| Compliance story (PHI…) | Weakest | OK         | Easiest |
| Migrations              | 1 op    | N ops      | N ops   |
| Onboarding latency      | Seconds | Minutes    | Hours   |

**Recommendation:** logical-by-default with `tenant_id` as the leftmost column
in **every** index, and a small `enterprise` tier on pods. Use Postgres
**row-level security** (RLS) so a missing `WHERE tenant_id = $1` in a query
fails closed at the database, not at code review.

### 1.2 Cross-tenant safety invariants

These must hold for every code path:

1. **Authoritative tenant binding.** `tenant_id` derives from the validated
   API key on entry; it is NEVER read from request body or headers the client
   controls.
2. **No leakage via cache.** Prompt cache keys, retrieval caches, and
   embedding caches are tenant-scoped (`tenant_id` in the key prefix).
3. **No leakage via traces.** OTel span attributes carry `tenant_id`; the
   query layer on the trace store enforces it.
4. **No leakage via shared prompts.** A "system prompt template" can be
   shared, but interpolated values are tenant-scoped.

> **CS adjacency — capability-based security.** This is the principle of
> least authority restated for multi-tenancy: the request token is a
> _capability_ that names exactly one tenant. The system should be unable to
> express "request from tenant A operating on tenant B's data" — not just
> reject it after the fact.

---

## 2. Identity, authn, authz

### 2.1 Layered auth

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  Customer    │──▶ │  API key     │──▶ │  Tenant +    │──▶ │  ABAC policy │
│  request     │     │  validation  │     │  Subject     │     │  evaluation  │
│  (PAT/OAuth) │     │  (hash-cmp)  │     │  resolution  │     │  (OPA-style) │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
```

- **API keys** are stored as **HMAC-SHA-256(key, server_pepper)**; the raw key
  is shown to the user exactly once and never logged. Compare in constant
  time. Rotate on a 90-day schedule with overlap.
- **OAuth / OIDC** for human users behind the dashboard; PATs (personal
  access tokens) for CLI/CI usage.
- **RBAC** for coarse roles (`tenant_admin`, `engineer`, `auditor`).
- **ABAC** for the interesting decisions ("can subject `S` invoke model
  `claude-opus-4-5` with tool `delete_repo`?"). Implement via a small policy
  engine (Rego/Cedar/in-house) so the policy is **data**, not code.

### 2.2 Threat model — STRIDE

| STRIDE class          | Concrete threat                                               | Control                                                                                |
| --------------------- | ------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| **S** Spoofing        | Stolen API key                                                | Short-lived tokens; per-key allow-listed IP ranges; anomaly detection on usage pattern |
| **T** Tampering       | Client mutates `tenant_id`                                    | `tenant_id` derived only from validated key                                            |
| **R** Repudiation     | Tenant denies running an expensive batch                      | Audit log (append-only, signed); WORM bucket                                           |
| **I** Info disclosure | Cache hit returns tenant B's response to tenant A             | Tenant-prefixed cache keys; integration test that asserts this                         |
| **D** DoS             | Single tenant burns the rate limit, others starved            | Per-tenant + global token bucket; WFQ scheduling (§3)                                  |
| **E** Elev. privilege | Bug in code path lets a low-priv user call an admin-only tool | Policy is enforced at the **tool dispatch** layer, not the prompt                      |

> **Trade-off — RBAC vs ABAC.** RBAC is simpler to reason about; ABAC scales
> to the long-tail of policies. Ship RBAC v1 with a clear migration path to
> ABAC for any non-trivial deployment. _Tells_: "can vendor `V` access only
> the `support` model on Mondays?" is unambiguously ABAC.

---

## 3. Rate limiting, quotas, fair scheduling

### 3.1 Two questions, two algorithms

| Question                                                           | Algorithm                                                                   |
| ------------------------------------------------------------------ | --------------------------------------------------------------------------- |
| "Has this tenant exceeded their _long-term_ spend?"                | **Token bucket** — refill at `quota_per_minute`, burst up to `bucket_size`. |
| "How do I share the next free slot fairly across waiting tenants?" | **Weighted Fair Queueing (WFQ)** with virtual finish times.                 |

A token bucket alone is enough to **reject** over-quota; it does **not** tell
you who to serve next when the global capacity is the bottleneck. That's
WFQ's job.

```
   tenant A (weight 3) ─┐
   tenant B (weight 1) ─┼─►  WFQ scheduler  ─►  worker pool (N=64)
   tenant C (weight 1) ─┘                       (calls Anthropic API)
```

### 3.2 Headers and contracts

Always return:

```
X-RateLimit-Limit:     60000
X-RateLimit-Remaining: 41372
X-RateLimit-Reset:     2025-...Z
Retry-After:           7    # on 429
```

Clients implement **exponential backoff with full jitter** (CS6.1) keyed off
`Retry-After`. The platform's own outbound calls to the upstream Anthropic
API use the **identical** algorithm — your platform is itself a tenant of
Anthropic.

### 3.3 Quotas vs limits

| Term   | Time horizon                 | Enforcement style                                          |
| ------ | ---------------------------- | ---------------------------------------------------------- |
| Limit  | Per second / minute          | Token bucket, returns 429                                  |
| Quota  | Per month, per tenant        | Asynchronous reconciliation, may block at the next request |
| Budget | Per project, per environment | Soft alert at 80%, hard cut at 100%, manual override path  |

> **CS adjacency — Little's Law.** `L = λ × W`. If you target an average
> latency `W = 2 s` and expect arrival rate `λ = 80 req/s`, you need
> _at least_ `L = 160` concurrent in-flight requests to keep up. The
> worker-pool size and the WFQ queue depth fall out of this calculation,
> not out of intuition.

---

## 4. Request lifecycle and the data plane

A single chat request:

```
client ─► edge (TLS, WAF) ─► gateway ─► tenant resolver ─► policy gate ─►
   ──► PII pre-scan ─► injection pre-scan ─► prompt cache lookup ─►
   ──► provider router (Claude primary, fallback) ─► provider call ─►
   ──► post-validators (schema, citation closure) ─► response cache write ─►
   ──► usage metering ─► OTel span close ─► response
```

Key choices:

- **Edge** terminates TLS, runs WAF, enforces IP allow-listing.
- **Gateway** is stateless and horizontally scaled; cookie-less.
- **Policy gate** is the _single_ enforcement layer; both PII and injection
  scanners produce structured findings that are appended to the audit log
  even on success.
- **Provider router** speaks one normalised internal schema and adapts at
  the edge to vendor-specific shapes. This is what makes failover to a
  second model vendor viable.

### 4.1 Failure modes and where they're contained

| Failure                             | Containment                                             |
| ----------------------------------- | ------------------------------------------------------- |
| Upstream model 5xx                  | Retry w/ backoff (CS6.1) → fall back to secondary model |
| Upstream model timeout              | Circuit breaker (CS6.2) opens; queue requests if SLA OK |
| Bad client retries (no idempotency) | Idempotency keys (CS6.3); dedupe at gateway             |
| Tool side effect already happened   | Saga + compensating action (CS6.4)                      |
| Policy gate fails open              | **Forbidden** — gate is mandatory; failed gate = 503    |

---

## 5. Observability — the four golden signals, tenant-aware

For every span, emit (at minimum) the four golden signals **partitioned by
`tenant_id`**:

| Signal     | Metric                                         | SLI tied to it                         |
| ---------- | ---------------------------------------------- | -------------------------------------- |
| Latency    | p50/p95/p99 of request duration                | "99% of chat requests < 5 s"           |
| Traffic    | RPS, tokens/s in & out                         | (capacity planning)                    |
| Errors     | 4xx by class, 5xx by upstream, gate-block rate | "≤ 0.5% non-recoverable errors"        |
| Saturation | Worker-pool utilisation, queue depth, GPU util | "Worker pool < 80% for 95% of the day" |

**OTel mapping.** Three signal types, one trace ID end-to-end:

- **Traces:** every hop carries `tenant_id`, `request_id`, `model`,
  `cache_hit`, `gate_decisions[]`, `tool_calls[]`. Sampled with **tail-based
  sampling** (keep 100% of errors and slow tails, 1% of fast successes).
- **Metrics:** Prometheus / OTel metrics, low-cardinality dimensions only
  (NEVER tenant_id as a metric label for 10k+ tenants — that's a cardinality
  bomb; use exemplars instead).
- **Logs:** structured JSON, redacted by the PII masker before write,
  tenant_id always present, response bodies sampled.

> **CS adjacency — cardinality.** A tempting mistake is to label every Prom
> metric with `tenant_id`. With 10k tenants × 5 models × 4 status classes ×
> 6 endpoints, that's 1.2M time series for one metric. The correct shape is
> low-cardinality metrics with **exemplars** linking to traces; the trace
> store handles the high-cardinality query.

---

## 6. Cost attribution and chargeback

Every request is metered:

```json
{
  "request_id": "req_...",
  "tenant_id": "tnt_...",
  "ts": "...",
  "model": "claude-sonnet-4-5",
  "input_tokens": 1234,
  "output_tokens": 567,
  "cache_read_tokens": 800,
  "cache_write_tokens": 0,
  "cost_input_usd": 0.00309,
  "cost_output_usd": 0.00425,
  "cost_total_usd": 0.00734
}
```

- Push every record to an append-only **usage ledger** (S3/Kinesis →
  warehouse). This is the **source of truth** for chargeback; the operational
  DB carries only the last 30 days for fast UI.
- Reconcile daily against the upstream provider's reported usage. Any drift
  > 0.5% is a P2 alert.
- Allocate **shared cost** (gateway CPU, observability stack) via a usage
  proxy — e.g. weight by tokens consumed.

> **Trade-off — pre-charge vs post-charge.** Pre-charging (deduct before the
> call) is safer against runaway tenants but requires conservative estimates
> and can starve legit large calls. Post-charging is precise but means the
> "exceeded quota" decision is always one request late. The standard answer
> is **pre-reserve, post-reconcile**: reserve a token budget at admission,
> settle the actual on completion.

---

## 7. Eval & guardrails

Two layers, both inside the platform, not the tenant:

1. **Platform-wide guardrails.**
   - PII scanner (see Capstone C2 `pii.py`) — masks before the LLM ever sees.
   - Injection detector (see Capstone C1 `injection.py`) — blocks high-severity
     before the LLM call.
   - Output filter — rejects citations that can't be traced back to inputs
     (see Capstone C5 `citations.py`).
2. **Tenant-owned evals.**
   - Golden sets uploaded by the tenant.
   - Nightly Batches API run; results delivered as a dashboard tile.
   - Cohen's κ between LLM-as-judge and human labels surfaced per tenant
     so they can see when their judge prompt has drifted.

> **Exam rule of thumb.** _"Hardening lives in the platform, calibration
> lives with the tenant."_ The platform owns "you cannot leak SSNs"; the
> tenant owns "this prompt is good for invoice extraction."

---

## 8. Multi-region, failover, and data residency

```
┌──────── region us-east ────────┐    ┌──────── region eu-west ────────┐
│  edge → gateway → workers       │    │  edge → gateway → workers       │
│  ├─ control plane (read+write)  │    │  ├─ control plane (read replica)│
│  ├─ usage ledger (write)        │    │  ├─ usage ledger (write)        │
│  └─ tenant data (write)         │    │  └─ tenant data (write)         │
└─────────────────────────────────┘    └─────────────────────────────────┘
                       ▲                          ▲
                       └──── async replication ───┘
              (control plane: us-east primary)
              (tenant data: home-region pinned)
```

- **Tenant data** is **pinned to its home region** for residency (EU tenants'
  data never leaves EU). The tenant's home region is part of the tenant
  record and resolved at gateway.
- **Control plane** is multi-region read-replica with a single writer per
  resource type; failover is manual but rehearsed.
- **Provider** failover (Claude primary → secondary model) is automatic and
  per-request via the circuit breaker. **Behaviour drift** between providers
  is acceptable in failover; tenants are told explicitly via a response
  header (`X-Provider-Fallback: true`).

---

## 9. The "Day 2" appendix — what you'll wish you had

Things that don't fit on the back of a napkin but bite hard if missing:

1. **A red-team harness** that runs OWASP-LLM-Top-10 prompts on every
   release. Failures gate the deploy.
2. **A canary-by-tenant** mechanism — roll a model upgrade or a guardrail
   policy to 1% of tenants first, then 10%, then everyone. Watch κ, latency,
   gate-block rate, and chargeback drift.
3. **A "kill switch" per tenant** that drops all of their requests
   instantly. You will need this when their key leaks.
4. **Documented capacity model** — at what RPS does each subsystem fall over?
   Run the load test, write the number down. (Little's Law gets you the
   first approximation; the load test gets you reality.)
5. **A migration story for `tenant_id` re-keying.** When (not if) you have
   to merge two tenants or split one, what's the runbook?

---

## 10. Self-check — did the design actually meet the goals?

Map each "done" criterion from §0 to a specific section:

| Criterion                               | Where it lives in this doc         |
| --------------------------------------- | ---------------------------------- |
| Sign up & mint keys                     | §2.1                               |
| Only see own traces                     | §1.2 inv. 3, §5 OTel               |
| Charged for exact tokens                | §6                                 |
| Quota cut-off without collateral damage | §3 (WFQ), §1.2 (logical isolation) |
| 99.9% control plane                     | §8 multi-region, §4.1 containment  |

Walk this table in a kick-off review. Any row without a clear pointer is
either an unmet requirement or a missing section.

---

## Further reading

- _Designing Data-Intensive Applications_ — Kleppmann (esp. multi-tenancy,
  isolation, idempotency).
- _Site Reliability Engineering_ — Beyer et al. (golden signals, SLOs).
- AWS Well-Architected Framework, **SaaS Lens**.
- Anthropic, _Prompt caching_ and _Message Batches API_ docs (the platform
  surfaces these to tenants).
- OWASP **LLM Top 10** (the platform's guardrails are calibrated against
  this list).

---

## How to study this doc

1. Read once end-to-end (≈ 20 min).
2. Cover the right column of every table; recover it from memory.
3. Re-draw the §4 lifecycle diagram from memory on paper.
4. Answer CSQ-G (see `quizzes/csq-g.md`). Re-read any section where you
   missed > 1 question.
5. Then try **case-studies/04-design-multi-tenant-llm-platform.md** as a
   timed 45-minute interview-style walkthrough.
