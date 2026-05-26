# Case Study 4: Design a Multi-Tenant LLM Platform (Capstone, 45 min Interview)

*This case study walks through a realistic capstone interview: from clarifying questions to deep-dive on two critical components.*

## Clarifying Questions (5 min)

**Interviewer's Scenario:** "Design a multi-tenant LLM API platform. It's like an OpenAI competitor, but for enterprises."

**Your Clarifying Questions:**

1. **Scale & Usage:**
   - How many tenants? (assume 1000 orgs, 100k concurrent users peak)
   - What's the usage pattern? (think API calls/day per tenant)
   - Answer: 10B tokens/day total; 100:1 ratio (top tenant uses 100x median)

2. **Tenants & Isolation:**
   - Do tenants need strict data isolation? (assume: yes, HIPAA/SOC2 compliance)
   - Can they access shared model weights? (assume: yes, shared GPU pools, isolated queries)
   - Can they see each other's billing/usage? (assume: no, isolated dashboards)

3. **Feature Scope:**
   - What models? (Assume: Claude family only; future extensibility needed)
   - What APIs? (assume: REST, gRPC, and WebSocket for streaming)
   - Long-context support? (assume: 100k token context, some need 500k)

4. **Operational Constraints:**
   - Budget to operate? (assume: $X/month for infrastructure)
   - Single-region or multi-region? (assume: start single; multi-region as expansion)
   - SLA expectations? (assume: 99.5% uptime, p99 latency < 2s)

## Requirements Summary

| Category | Requirement |
|----------|-------------|
| **Scale** | 10B tokens/day; 100k concurrent users; 1000 tenants |
| **Isolation** | Strict data isolation; multi-tenancy at query level |
| **Cost Model** | Pay-per-token; volume discounts for high-volume tenants |
| **SLA** | 99.5% uptime; p99 latency < 2s; cost attribution accurate to 0.1% |
| **Features** | Streaming, long-context, fine-tuning, analytics dashboard |

## High-Level Architecture (Diagram)

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Global Load Balancer (GeoDNS + Anycast)                                 │
└─────────────────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
   Region 1 (US)     Region 2 (EU)       Region 3 (APAC)
   (Primary)         (Replica)           (Replica)
        │                   │                   │
        │       ┌───────────┴───────────┐       │
        └───────┤ Control Plane (shared) │───────┘
                ├─ API Gateways         │
                ├─ Auth Service         │
                ├─ Billing Service      │
                ├─ Monitoring           │
                └───────────────────────┘
                
        ┌──────────────────────────────────────────────┐
        │ Data Plane (per region)                      │
        ├──────────────────────────────────────────────┤
        │                                              │
        │  ┌─────────────────────────────────────┐    │
        │  │ Request Router                      │    │
        │  │ (tenant_id → queue → model pool)   │    │
        │  └──────────┬──────────────────────────┘    │
        │             │                               │
        │    ┌────────┴────────┬────────────┐         │
        │    ▼                 ▼            ▼         │
        │ ┌────────┐   ┌────────────┐  ┌──────────┐  │
        │ │ Queue  │   │ Scheduler  │  │ Fallback │  │
        │ │(WFQ)   │   │(Fair-share)│  │ (cheap  │  │
        │ │        │   │            │  │  model) │  │
        │ └────────┘   └────────────┘  └──────────┘  │
        │             │                               │
        │    ┌────────┴────────┬────────────┐         │
        │    ▼                 ▼            ▼         │
        │ ┌─────────┐   ┌──────────┐  ┌────────┐    │
        │ │ GPU     │   │ GPU      │  │KV Cache│    │
        │ │ Pool 1  │   │ Pool 2   │  │(Redis) │    │
        │ │(Opus)   │   │(Haiku)   │  │        │    │
        │ └─────────┘   └──────────┘  └────────┘    │
        │                                              │
        └──────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
   ┌─────────┐      ┌──────────┐       ┌──────────┐
   │PostgreSQL      │Vector DB │       │S3 Archive│
   │(hot data)      │(embeddings      │(logs,    │
   │- Configs       │for RAG)  │       │ >30d)    │
   │- Orgs          └──────────┘       └──────────┘
   │- Billing
   └─────────┘
```

## Tenant Isolation Deep-Dive

### 1. Authentication & Authorization

```
┌─ OAuth2/OIDC Server
│  ├─ Tenant sign-up: org registers, receives client_id + client_secret
│  ├─ API Key issuance: tenant can generate API keys (long-lived tokens)
│  └─ Scopes: read:messages, write:prompts, read:billing
│
└─ Request Validation
   ├─ Extract tenant_id from JWT (aud claim) or API key
   └─ Enforce: request can only access tenant_id's resources
```

**Implementation:**
```python
# API Gateway middleware
def validate_tenant(request):
    token = request.headers.get('Authorization')
    payload = jwt.decode(token, key)
    tenant_id = payload['aud']  # audience = tenant
    request.tenant_id = tenant_id
    # All downstream code uses request.tenant_id
```

### 2. Data Isolation

**Database Level:**
```sql
-- Row-Level Security (PostgreSQL)
ALTER TABLE api_calls ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON api_calls
  USING (tenant_id = current_user_id);
-- Every query: WHERE tenant_id = authenticated_tenant_id

-- Separate indexes per tenant
CREATE INDEX idx_calls_tenant ON api_calls(tenant_id, created_at DESC);
```

**Application Level:**
```python
# Every query includes tenant_id filter (defense in depth)
def get_user_prompts(user_id, tenant_id):
    return db.query(Prompt).filter(
        Prompt.user_id == user_id,
        Prompt.tenant_id == tenant_id  # explicit filter
    )
```

**Vector DB (Pinecone/Weaviate):**
- Use namespace per tenant: `namespace=f"tenant_{tenant_id}"`
- Vector index is partitioned; queries are scoped to namespace

### 3. Compute Isolation

**Problem:** Tenant A's slow query monopolizes a GPU, hurting Tenant B.

**Solution: Weighted Fair Queueing (WFQ)**

```
Scheduling Algorithm:
- Queue model: (tenant_id, priority, request)
- Priority: subscription tier (premium = higher priority)
- Scheduler: round-robin, weighted by subscription
  - Premium tenant: gets 70% of GPU time
  - Standard tenant: gets 30%
  - Queued fair: if GPU saturated, premium jumps queue

Implementation (pseudocode):
def schedule_requests(queue):
    weights = {tenant_id: tier_weight(subscription[tenant_id])}
    scheduled = []
    while queue and resources_available():
        # Pick tenant weighted by subscription
        tenant = weighted_choice(weights)
        req = queue.pop_for_tenant(tenant)
        scheduled.append(req)
    return scheduled
```

**Per-Tenant Guarantees:**
- Minimum guaranteed throughput: 5% of cluster (prevents starvation)
- Burst allowance: up to 50% during off-peak
- Timeout: requests queued > 30s are rejected with 429

### 4. Cost Tracking & Attribution

**Token Counting:**
```
1. Request comes in: (tenant_id, prompt)
2. Count tokens: count_tokens(prompt) using reference tokenizer
3. Tokenizer version: store as part of billing record (auditable)
4. Call model: get response
5. Count response tokens: count_tokens(response)
6. Log: (tenant_id, model, input_tokens, output_tokens, timestamp)
```

**Billing Record Schema:**
```sql
CREATE TABLE billing_events (
  event_id UUID PRIMARY KEY,
  tenant_id UUID,
  timestamp TIMESTAMP,
  model VARCHAR,
  input_tokens INT,
  output_tokens INT,
  cost_cents INT,
  request_id UUID UNIQUE, -- idempotency key
  status ENUM ('pending', 'confirmed', 'failed'),
  created_at TIMESTAMP,
  updated_at TIMESTAMP
);

CREATE INDEX idx_billing_tenant_month ON billing_events(tenant_id, DATE_TRUNC('month', timestamp));
```

**Deduplication (idempotency keys):**
- If network fails after token count but before response: retry
- Use `request_id` as idempotency key; check if already billed
- If yes: return cached result; don't double-charge

### 5. Network & Storage Isolation

**Network:**
- Tenants' requests handled by separate connection pools
- Per-tenant rate limits: 1000 req/sec (enforced by API Gateway)
- DoS protection: if one tenant exceeds, queue them but don't block others

**Storage:**
- S3 buckets per tenant (or prefix-based: `s3://logs/tenant_{id}/`)
- PostgreSQL: row-level security + encrypted columns for sensitive data

---

## Rate Limiting Deep-Dive

### Problem

You have 100k peak concurrent users across 1000 tenants. One tenant (spammy) sends 50k requests/sec. If unbounded, they monopolize the cluster.

### Solution: Token Bucket + WFQ

**Per-Tenant Token Bucket:**
```
Tier           Quota          Burst
─────────────────────────────────────
Premium (100+) 10k req/sec    50k tokens
Standard       1k req/sec     5k tokens
Free           100 req/sec    500 tokens

Token Bucket Algorithm:
- Start: bucket = tier_bucket_size
- Per sec: refill bucket += tier_quota
- Per request: if bucket > 0: allow, bucket -= 1; else: reject (429)
```

**Burst Handling:**
```
Scenario: Standard tenant wants to send 5k requests at once
1. Bucket size: 5k tokens
2. Refill rate: 1k tokens/sec
3. First batch: 5k tokens consumed immediately (allowed)
4. Next batch (arrives 1 sec later): +1k refilled, total = 1k (some allowed)
5. Backpressure: client must wait or retry later

Retry Logic (client-side):
if response.status == 429:
    wait_time = parse_retry_after_header(response)  # server-sent
    retry_with_exponential_backoff(wait_time)
```

**Implementation (Redis):**
```lua
-- Redis Lua script (atomic rate limit check)
local bucket_key = "rate_limit:" .. tenant_id
local limit = get_tier_limit(tenant_id)
local tokens = redis.call('GET', bucket_key) or limit

if tokens > 0 then
    redis.call('DECR', bucket_key)
    redis.call('EXPIRE', bucket_key, 1)
    return 1  -- allow
else
    return 0  -- reject (429)
end
```

### Observability

**Metrics to Track:**
- `rate_limit_rejections_per_sec` (broken down by tenant)
- `queue_depth_per_tenant` (latency indicator)
- `token_usage_percentile` (are we fairly distributing quota?)

**Alert if:**
- Any tenant exceeds quota > 10% (indicate abuse or misconfiguration)
- Queue depth > 1000 (requests backing up; scale up GPU pool)
- P99 latency > 3s (SLA breach; investigate)

---

## Observability & Monitoring

**Instrumentation:**
```python
# Distributed tracing (OpenTelemetry)
tracer = get_tracer(__name__)
with tracer.start_as_current_span("process_request") as span:
    span.set_attribute("tenant_id", tenant_id)
    span.set_attribute("model", model)
    # Process request...
    span.set_attribute("input_tokens", input_tokens)
    span.set_attribute("output_tokens", output_tokens)
```

**Key Signals:**
1. **Traces:** request flow, latency breakdown (auth: 10ms, queue: 100ms, model: 1.8s)
2. **Metrics:** error_rate_per_tenant, queue_depth, token_throughput_per_gpu
3. **Logs:** errors, rate limit rejections, cost anomalies (spike in a tenant's usage)

---

## What You'd Cut (If 30 min instead of 45)

**Scope Reduction Plan:**
- **Skip:** Multi-region replication (focus on single region first)
- **Skip:** Fine-tuning & custom models (use only base Claude models)
- **Skip:** Advanced analytics (basic usage dashboard only)
- **Simplify:** Use managed VectorDB (Pinecone) vs self-hosted Weaviate
- **Simplify:** OAuth2; just use API keys (simpler for enterprise)

**What Remains Critical:**
- Tenant isolation (data + compute)
- Fair queuing (prevents one tenant from crashing others)
- Cost attribution (billing accuracy)
- Rate limiting (protects infrastructure)

---

