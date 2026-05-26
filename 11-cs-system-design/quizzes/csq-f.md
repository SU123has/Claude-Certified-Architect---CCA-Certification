# CSQ-F — Observability, Metrics & Security (Module 07)

## 1. You instrument your service with OpenTelemetry. The data model includes traces (requests), spans (steps within a trace), metrics (counters, gauges), and logs (events). Which signal is most useful for diagnosing "why did this request hang for 30 seconds?"

**A)** Metrics (e.g., latency histogram).  
**B)** Logs (e.g., "waiting for database").  
**C)** Traces + spans with timings (e.g., span for each service call, duration in ms).  
**D)** All equally.

**Answer:** C  
**Explanation:** Traces with span timings show *where* time was spent (DB query: 25s, RPC call: 5s). Metrics are coarse (total latency, p99). Logs are narrative but sparse. OTel traces are designed for latency diagnosis—they show dependencies and durations. This is why distributed tracing is essential for microservices.

---

## 2. Your model evaluation uses precision, recall, and F1 score. You're comparing two models. Model A has precision=0.95 and recall=0.60. Model B has precision=0.70 and recall=0.90. For a customer-facing recommendation engine, which is preferable?

**A)** Model A (higher precision; fewer false positives).  
**B)** Model B (higher recall; fewer false negatives).  
**C)** Compute F1 and pick the higher one.  
**D)** It depends on the use case (cost of false positives vs. false negatives).

**Answer:** D  
**Explanation:** Precision (true positives / all positives predicted) vs. recall (true positives / all actual positives) trade off. For recommendations, false positives (bad rec) annoy users; false negatives (missing good rec) are less costly. So Model A is better. For fraud, false negatives (missed fraud) are costly, so Model B. There's no universal answer; it's use-case-dependent.

---

## 3. You're running a McNemar's test to compare two classifiers. The test is specifically sensitive to which kind of difference?

**A)** Differences in overall accuracy.  
**B)** Differences in where the models *disagree*—one model's errors that the other doesn't make.  
**C)** Differences in precision only.  
**D)** Differences in dataset size.

**Answer:** B  
**Explanation:** McNemar's test is a *paired* statistical test—it assumes you evaluate both models on the same test set. It specifically compares disagreements: cases where model A is right but B is wrong, vs. cases where B is right but A is wrong. It's more sensitive to disagreement patterns than raw accuracy differences.

---

## 4. You're designing security using STRIDE threat modeling. A web app authenticates users with a password. Which threat category does "attacker intercepts password in transit" fall under?

**A)** Spoofing (attacker poses as legitimate user).  
**B)** Tampering (attacker modifies data in transit).  
**C)** Repudiation (attacker denies action).  
**D)** Information Disclosure (attacker reads private data).

**Answer:** D  
**Explanation:** STRIDE is: Spoofing (identity), Tampering (data integrity), Repudiation (denial), Information Disclosure (confidentiality), Denial of Service (availability), Elevation of Privilege (authorization). Password interception = reading private data = Information Disclosure. Mitigation: use TLS. Tampering would be modifying the password.

---

## 5. You measure request latency and observe that the 99th percentile (p99) is 1 second while the 99.9th percentile (p999) is 10 seconds. Why might this wide gap indicate an architectural problem?

**A)** Normal variation; databases have long-tail latencies.  
**B)** A small fraction of requests (0.1%) are hitting a slow path (e.g., cache miss, full table scan), suggesting the system isn't optimized for tail latency.  
**C)** Clock skew.  
**D)** It doesn't indicate a problem.

**Answer:** B  
**Explanation:** Tail latency (p999) reveals bottlenecks that affect few users but many requests. A 10x gap (p99=1s vs p999=10s) suggests 0.1% of traffic is hitting a slow path. Common causes: cold cache, full table scans, lock contention. This is why tail-latency optimization is critical for user experience (one slow request ruins user session).

---

## 6. Your microservice processes 100k requests/second. Using Little's Law (L = λ × W, where L=queue length, λ=arrival rate, W=avg time in system), estimate queue length. Assume avg response time (W) is 50ms, and arrival rate (λ) is 100k req/s.

**A)** L = 100,000 req/s × 0.050s = 5,000 requests.  
**B)** L = 100,000 / 0.050 = 2,000,000 requests.  
**C)** L = 100,000 × 50 = 5,000,000 requests.  
**D)** Little's Law doesn't apply to microservices.

**Answer:** A  
**Explanation:** Little's Law: L = λ × W. λ = 100k req/s, W = 50ms = 0.050s. L = 100k × 0.050 = 5k requests in queue. This means (on average) 5k requests are waiting at any time. If W increases (slower responses), queue grows; if λ increases (more traffic), queue grows. This is how you estimate queue depth for capacity planning.

---

## 7. You're monitoring a queue-based system (e.g., job queue). Queue length is 0 but latency is increasing. What's happening?

**A)** System is idle; no issue.  
**B)** Little's Law is wrong.  
**C)** Service time (W) is increasing per job (slower processing), even though queue is short.  
**D)** Arrival rate decreased.

**Answer:** C  
**Explanation:** If queue is empty (L=0) but latency is high, W is increasing. This happens when per-job processing slows (e.g., database becomes slow, compute-intensive task). Queue length isn't a good signal for latency in this regime. This is why monitoring both queue depth *and* latency is essential—they're decoupled under system stress.

---

## 8. A scenario: You're designing a payment processor. A vendor complains: "My balance is wrong; I was overcharged." You need to audit what happened. Which observability practice enables root-cause diagnosis?

**A)** Store transaction logs with: timestamp, txn_id, amount, before_balance, after_balance, status.  
**B)** Keep a transaction ledger that's append-only and cryptographically signed.  
**C)** Integrate OpenTelemetry traces with transaction IDs; trace each payment through processing.  
**D)** All of the above.

**Answer:** D (ideally) or A (minimum)  
**Explanation:** (A) provides basic auditability; (B) adds tamper-proof guarantees (regulatory compliance); (C) adds operational visibility. All three together enable diagnosis: see the transaction record (A), verify it hasn't been tampered (B), and trace the actual processing (C). For financial systems, this is non-negotiable.

---

## 9. Your team is implementing canary metrics to validate a new service before full rollout. Which metric is a poor choice for canary validation?

**A)** Error rate (should be similar to baseline).  
**B)** Latency percentiles (should be similar or better).  
**C)** Customer satisfaction score (should be similar or better).  
**D)** User count (usually increases; not a good baseline).

**Answer:** D  
**Explanation:** Good canary metrics are *comparative*: error rate and latency should be similar to (or better than) the previous version. User count increases naturally (more users arrive) and isn't indicative of canary health. Avoid metrics that trend over time independent of service quality; use change-sensitive metrics.

---

## 10. Your LLM API's error budget is based on SLI: "99% of requests complete and return a valid response within 2s." A request times out after 2s but is retried by the client and succeeds. How does this affect your SLI?

**A)** First request counts as a failure (missed SLI); retry counts as success (separate SLI measurement).  
**B)** Retry is a retry; original failure is logged but not counted.  
**C)** Only final outcome matters; if the user succeeded, SLI is met.  
**D)** You need to specify SLI policy for retries.

**Answer:** D (clarify policy) or A (conservative)  
**Explanation:** SLI is about *user outcomes*, not individual requests. Conservative approach (A): count timeouts as failures (SLI miss), even if retried. Better approach: define SLI policy upfront: does it measure individual requests or user-initiated requests (including retries)? Common practice: measure individual requests; retries are separate. Clarity prevents disputes.

---

