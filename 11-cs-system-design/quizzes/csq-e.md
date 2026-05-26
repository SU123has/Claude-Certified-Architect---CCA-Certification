# CSQ-E — Caching, Error Propagation & Evaluation (Module 06)

## 1. Your cache uses an LRU (Least Recently Used) eviction policy. A spike of one-time queries (e.g., bot traffic) floods the cache. Recent "important" queries get evicted. Why is this bad, and which policy might help?

**A)** Not bad; LRU is always optimal. No alternative is better.  
**B)** LRU doesn't account for *access frequency*; an LFU (Least Frequently Used) policy might keep frequently-accessed items longer.  
**C)** LRU doesn't account for *item size*; use ARC (Adaptive Replacement Cache).  
**D)** LRU is fine; the issue is insufficient cache size.

**Answer:** B  
**Explanation:** LRU evicts by recency (ignores frequency). A one-time scan of 1M records evicts frequently-accessed queries. LFU keeps high-frequency items. ARC (B) adapts between LRU and LFU, balancing recency and frequency. Working set theory: caches should retain items that are frequently accessed; LFU is better than LRU for scan-heavy workloads.

---

## 2. Your service has a hard error (e.g., permission denied) and a soft error (e.g., network timeout). Should you propagate both errors the same way to calling code?

**A)** Yes; all errors are errors.  
**B)** No; hard errors indicate bugs or misuse (return Result/Option); soft errors are transient (return Result with retryable info).  
**C)** No; soft errors should panic; hard errors should return.  
**D)** It depends on the language.

**Answer:** B  
**Explanation:** Rust's error propagation model distinguishes `Result` (recoverable, including transient failures) from `panic!` (unrecoverable, often indicates bug). Hard errors (401, 403) should return `Result::Err(PermissionDenied)`; soft errors (500, timeout) should return `Result::Err(Transient)` with retry guidance. This guides retry logic and alerting.

---

## 3. Your search engine uses BM25 (TF-IDF variant) to rank documents by keyword relevance. A user searches for "gpu optimization" and gets a result ranking 10th. You also build a dense embedding index and re-rank with cosine similarity. The embedding model ranks it 1st. Which approach should you trust?

**A)** BM25 (keyword-based) is more interpretable; ignore embeddings.  
**B)** Embeddings (semantic) are better; switch entirely.  
**C)** Hybrid: use BM25 for initial retrieval (fast), embeddings for re-ranking (accurate).  
**D)** Whichever ranks the true best result highest (requires evaluation).

**Answer:** C or D  
**Explanation:** Hybrid ranking combines strengths: BM25 is fast (inverted index) and handles exact keywords; embeddings handle semantic similarity (synonyms, paraphrases). The answer depends on your evaluation (precision/recall on ground truth). This is why RAG systems use hybrid retrieval—neither is universally better.

---

## 4. Your service has an SLO: "99.9% of requests complete within 500ms." Your error budget is 0.1% (43 minutes/month). This month, you burned 30 minutes on a database outage. You have 13 minutes left. Should you deploy new code?

**A)** Yes; deploy; if it causes an incident, you've burned the error budget.  
**B)** No; freeze deploys until next month.  
**C)** Deploy if you're confident it doesn't increase error rate or latency; otherwise, wait.  
**D)** Error budgets are meaningless.

**Answer:** C  
**Explanation:** SLO/SLI/SLA framework: SLO (objective) sets the target; SLI (indicator) measures it; error budget (0.1%) is the failure allowance. Once consumed, deploys should be conservative (low-risk, battle-tested, with rollback). This is SRE practice—error budgets guide risk decisions. Option C balances innovation (deploys can happen) with stability (only safe ones).

---

## 5. You're debugging slow queries. Your database has a write-ahead log (WAL) which records every change before it's applied. A query is slow, but the WAL shows the change was logged instantly. What's the bottleneck?

**A)** The WAL is inefficient.  
**B)** The slow part is *after* logging: applying the change to the actual data structure, flushing to disk, or waiting for replication.  
**C)** The query itself is slow (reading, not writing).  
**D)** It's a network latency issue.

**Answer:** B or C  
**Explanation:** WAL guarantees *durability* (written to disk); it doesn't guarantee *speed of applying changes*. Slow queries after WAL logging point to the execution phase (index updates, B-tree rebalancing) or replication lag (if waiting for replicas). If the query (SELECT) is slow, WAL isn't the culprit; it's query execution (missing index, bad plan).

---

## 6. Your monitoring system samples 1 out of every 1000 requests for detailed tracing (to save cost). A customer reports a bug that only affects 1 in 10k requests. What's the problem?

**A)** Your sampling rate is too high (1/1000); reduce to 1/10k.  
**B)** With 1/1000 sampling, you'd miss the bug on average; you need adaptive sampling (sample rare errors at higher rates).  
**C)** Increase traffic; sample more requests.  
**D)** Sampling is always risky; trace everything.

**Answer:** B  
**Explanation:** Uniform sampling (1/1000) misses rare errors. Adaptive sampling over-samples rare events (errors, high latency, specific users). This is why Datadog and Jaeger support sampling strategies: trace error requests at 100%, normal requests at 1%. See OpenTelemetry sampling docs.

---

## 7. A scenario: Your recommendation model is evaluated offline on a test set. It achieves 85% precision and 92% recall. In production, users are reporting that recommendations are worse than before. What might be wrong?

**A)** The metrics are misleading; your model is actually bad.  
**B)** Distribution shift: the test set doesn't match production user behavior (e.g., test set is outdated, production users have changed).  
**C)** You're using the wrong metrics (precision/recall); try AUC or NDCG.  
**D)** Users are always unhappy; ignore feedback.

**Answer:** B  
**Explanation:** Offline evaluation can't catch distribution shift. If the test set was collected 6 months ago and user interests have changed, the model will be stale. This is why production ML requires monitoring (online evaluation): compare model predictions to user clicks. Feedback loop.

---

## 8. Your query cache stores results as `(query_hash, result, timestamp)`. A cache hit returns a result older than 1 hour. Should you serve it?

**A)** Yes; cache is warm, serve immediately.  
**B)** No; always recompute (cache is stale).  
**C)** It depends on SLA: if staleness < SLA tolerance, serve; otherwise recompute.  
**D)** Serve with a stale-while-revalidate header; fetch fresh in background.

**Answer:** C or D  
**Explanation:** Cache freshness is a trade-off. Option C is pragmatic: if the query tolerates 1-hour staleness (e.g., reporting), serve cached. If not (e.g., real-time dashboard), recompute. Option D (stale-while-revalidate) is the best: serve stale, fetch fresh in background (user perceives speed, data is fresher next time).

---

## 9. Your system needs to propagate a configuration change across all servers (1000 nodes). You want to verify the change was applied. Which approach provides lineage (traceability)?

**A)** Assume all nodes applied the change; don't verify.  
**B)** Log each node's apply event (timestamp, version, checksum); aggregate logs to confirm all applied.  
**C)** Query each node's config state; compare to expected.  
**D)** Manual spot-check; assume the rest are correct.

**Answer:** B  
**Explanation:** Lineage (audit trail) records *what happened* and *when*. Logging apply events (version, timestamp, checksum) creates an immutable record. Aggregating these logs (e.g., via ELK or Splunk) shows deployment progress and failures. This enables debugging (which nodes failed? when?) and compliance.

---

## 10. Your LLM application caches prompt + completion pairs for identical user queries. A user asks "what's 2+2?" and gets a cached result. They then ask "what's 2+2?" in a different conversation. Should you serve from cache?

**A)** Yes; it's the same query.  
**B)** No; cache only within a conversation.  
**C)** Serve from cache but log it for metrics (cache hit rate).  
**D)** It depends on whether the user expects consistency across conversations.

**Answer:** A or C (pragmatic)  
**Explanation:** Cross-conversation caching saves compute (cost), but users may not expect it (they see a cached response, not a fresh generation). Option C is balanced: serve from cache (efficiency), but log/observe cache behavior. For LLMs, cross-conversation caching is common (via prompt caching APIs). Transparency (mentioning cache) builds trust.

---

