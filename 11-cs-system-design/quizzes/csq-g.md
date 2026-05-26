# CSQ-G — Multi-Tenant Platforms & Capstone (Module 09 + CS14)

## 1. You're building a multi-tenant LLM platform. Tenant A makes 10k requests/day, Tenant B makes 100 requests/day. You use fair-share scheduling to allocate compute resources. What does fair-share scheduling guarantee?

**A)** Each tenant gets equal resources (50% CPU each).  
**B)** Resources are allocated proportionally to demand (Tenant A gets more).  
**C)** Each tenant gets a minimum guarantee (e.g., 10% CPU); excess is shared proportionally.  
**D)** Requests are queued and processed in FIFO order (first-come, first-served).

**Answer:** C  
**Explanation:** Weighted Fair Queueing (WFQ) or proportional-share scheduling ensures minimum guarantees (SLO) and fair sharing of excess capacity. Tenant A (high volume) gets priority for excess, but Tenant B still gets its minimum. This prevents one tenant from starving another—common pattern in multi-tenant systems (Kubernetes, cloud platforms).

---

## 2. Your multi-tenant platform stores data for 1000 tenants in a single shared database. A tenant's query accidentally scans all rows (missing a WHERE clause). How do you prevent this from impacting other tenants?

**A)** Use row-level security (RLS): every query is automatically filtered to that tenant's rows.  
**B)** Schema isolation: each tenant has their own schema (table set).  
**C)** Network isolation: each tenant's traffic is rate-limited.  
**D)** Query isolation: add WHERE tenant_id = X to every query (application-level).

**Answer:** A or B (A is less isolating but more efficient; B is more isolating but more expensive)  
**Explanation:** RLS (A) adds an automatic WHERE to every query—the full scan hits only that tenant's rows. Schema isolation (B) ensures a bug in one schema doesn't leak to others. Network rate-limiting (C) is insufficient (one slow query impacts others). (D) is manual/error-prone. Best practice: combine A + network isolation (rate limit per tenant).

---

## 3. Your platform charges tenants per-token-processed. Tenant A claims they were overcharged. You want to audit token usage. Which approach provides accurate cost attribution?

**A)** Log tokens in application code; aggregate at month-end.  
**B)** Instrument the LLM client library to log tokens (request_tokens, response_tokens) with request_id; trace through billing system.  
**C)** Trust Claude's API usage metrics directly; invoice based on those.  
**D)** Sample 10% of requests for token counting; extrapolate.

**Answer:** B  
**Explanation:** Cost attribution requires end-to-end tracing: request_id → tokens used → billed. Logging in app code (A) is error-prone. Trusting Claude's metrics (C) works but lacks tenant context. Sampling (D) loses precision. (B) instruments at the boundary (LLM client) and correlates with billing—this is how SaaS platforms do cost attribution (AWS, GCP).

---

## 4. You're designing tenant isolation for a multi-region LLM platform. Tenant A's data lives in region US-EAST; Tenant B's in EUROPE. If a US-EAST outage occurs, should Tenant B's requests be impacted?

**A)** Yes; they share infrastructure.  
**B)** No; Tenant B is in a different region and should be unaffected.  
**C)** Maybe; if there's a shared control plane or shared external dependency.  
**D)** Only if load balancing fails.

**Answer:** C  
**Explanation:** Region isolation is *data-plane isolation* (Tenant A and B's data are separate). But control plane (API servers, auth, billing), shared dependencies (model weights in S3), and shared monitoring can still couple failures. Truly isolated multi-region requires: separate infra per region, separate control planes, or shared control plane with graceful degradation. This is why AWS regions are largely independent.

---

## 5. Your multi-tenant API gateway rate-limits requests: each tenant gets 1000 req/s. The gateway receives a burst of 500k requests in 1 second (from an attacker or misbehaving client). What happens?

**A)** All 500k requests are queued; later ones are rejected after the bucket empties.  
**B)** Requests are accepted up to the 1000 req/s limit; excess are rejected immediately (status 429).  
**C)** The gateway sheds load; some requests (proportionally) are randomly rejected.  
**D)** Requests are delayed until the bucket refills.

**Answer:** B  
**Explanation:** Token bucket rate limiting: refill at 1000 tokens/second. A burst of 500k exceeds the bucket; requests beyond the bucket size are rejected (429 Too Many Requests). This is how API gateways (Kong, Envoy) implement rate limiting. Options C (random shedding) is used for congestion control, but not standard rate limiting.

---

## 6. A scenario: Your platform's multi-region setup has replicas in US-EAST and EUROPE. A tenant in EUROPE modifies their configuration. This change must reach US-EAST within 5 seconds (SLA). Currently, replication takes 30 seconds. How do you improve?

**A)** Add more replicas (doesn't help; replication bottleneck is not bandwidth).  
**B)** Use quorum writes: write to local region, wait for N replicas to acknowledge before returning (ensures consistency, faster).  
**C)** Implement a configuration cache in each region with expiration; invalidate on-change via event notification.  
**D)** Accept that 5s is infeasible; loosen SLA.

**Answer:** C  
**Explanation:** Quorum writes (B) introduce latency and are complex. Cache (C) is pragmatic: configuration is usually read-heavy. Invalidate on change via event (Kafka, webhook) ensures rapid propagation without waiting for replication. This is *eventually consistent* but accepts a small window where replicas diverge (acceptable for config).

---

## 7. Your platform auto-scales: as load increases, you add compute instances. A tenant's large batch job causes utilization to spike to 90%. Should you auto-scale?

**A)** Yes; maintain headroom (target 70% utilization).  
**B)** No; the spike is transient; wait for it to settle.  
**C)** Scale if the spike lasts >5 minutes; transient spikes are noise.  
**D)** It depends on the tenant's SLA and cost model.

**Answer:** C or D  
**Explanation:** Auto-scaling policies need hysteresis (delay) to avoid flapping (scale up, spike ends, scale down, spike returns). Options C adds a time window (reasonable). Option D is more nuanced: a high-SLA tenant should scale aggressively (maintain latency); a cost-sensitive tenant might tolerate spikes. Best practice: set scale thresholds and cooldown periods per tier.

---

## 8. Your platform enforces strict tenant isolation: an attacker can't access another tenant's data. But one tenant's slow query can still impact another's latency (via shared database connection pool). How do you isolate compute/latency?

**A)** Enforce connection pool limits per tenant.  
**B)** Use separate databases per tenant (expensive).  
**C)** Implement query timeouts; slow queries are killed after 30s.  
**D)** All of the above.

**Answer:** D (all three are complementary)  
**Explanation:** Isolation requires multiple layers: (A) limits contention, (C) prevents indefinite slowness, (B) is strongest but costliest. Best practice: shared database (cost efficiency) + per-tenant connection pools + query timeouts. This is the "noisy neighbor" problem in multi-tenant systems.

---

## 9. You're designing billing for a multi-tenant platform. Tenant A uses 100 GPU-hours/month; Tenant B uses 1 GPU-hour/month. How should per-unit costs be assigned?

**A)** Equal cost per hour; both pay the same.  
**B)** Proportional cost; Tenant A pays 100x more.  
**C)** Tiered pricing; Tenant A gets volume discount.  
**D)** Cost + markup; divide total costs by usage + margin.

**Answer:** B or C  
**Explanation:** (B) is fair/transparent—you pay for what you use. (C) encourages volume (retention, upsell). Option D (cost + markup) is standard business; markup % can vary by tier. Most SaaS uses (C): tiered pricing balances fairness and incentives. The key: be transparent about the model upfront.

---

## 10. Your LLM platform's capstone design includes: model serving (GPU instances), vector search (embeddings), and caching (Redis). A single instance fails. Which component is most likely to cause cascading failure?

**A)** GPU instance failure (models are unavailable).  
**B)** Redis failure (cache is cold; database is overwhelmed by reads).  
**C)** Vector search failure (search queries fail).  
**D)** All equally impactful.

**Answer:** B  
**Explanation:** Cache misses cause *thundering herd*: all requests hit the database simultaneously. This cascades to all dependent services. GPU failure is isolated (those requests fail, but others proceed). Vector search failure (C) fails only search requests. Cache is a critical dependency; it must be resilient (replication, failover) or design must survive cache loss.

---

