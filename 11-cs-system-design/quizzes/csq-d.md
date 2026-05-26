# CSQ-D — Configuration, Observability & Deployment Patterns (Module 05)

## 1. Your service reads configuration from three sources: environment variables, a config file, and defaults in code. You want a consistent precedence. What's the industry standard (12-Factor aligned)?

**A)** Defaults < config file < env vars (env vars override).  
**B)** Defaults < env vars < config file (file is most specific).  
**C)** All sources are equally weighted; read randomly.  
**D)** Only use config files; ignore env vars.

**Answer:** A  
**Explanation:** 12-Factor App principle: *"Environment variables should override defaults and config files."* This enables deployment-time config (Kubernetes, Docker, systemd) without file edits. Precedence: code default < file < env ensures flexibility and safety (env vars are harder to accidentally commit).

---

## 2. Your CI pipeline builds a Docker image. You'd like to validate configurations (Helm charts, docker-compose) before deploy. Which approach enables "config-as-code linting"?

**A)** Manually inspect configs before deploy.  
**B)** Use a YAML linter (e.g., yamllint) in CI to enforce schema + style.  
**C)** Deploy to staging, run smoke tests, promote to production.  
**D)** Only deploy well-known configs; reject anything custom.

**Answer:** B  
**Explanation:** Linting-as-policy catches config mistakes (typos, missing required fields, invalid resource requests) *before* deploy, not after. This is *policy-as-code* applied to configs. Combined with a schema (JSON Schema for Helm values), it's a form of "conventions over config" — the system guides correct configs.

---

## 3. Your DX (developer experience) team wants to reduce friction. Currently, developers must edit 3 files to add a new feature flag. Which pattern reduces this?

**A)** Conventions over config: define a standard directory; developers create `feature_flags/my_flag.yaml`; a build step auto-registers it.  
**B)** Centralize all flags in one file (one-stop shop).  
**C)** Use a feature flag SaaS; developers toggle via a web UI.  
**D)** Don't use feature flags; use branch-by-abstraction.

**Answer:** A  
**Explanation:** Conventions reduce decisions. By standardizing *where* and *how* flags are defined, tooling can auto-discover them (build step scans directory, generates registry). This is DX: fewer manual steps, less cognitive load. Compare to (B) which scales poorly, and (C) which adds latency/dependency.

---

## 4. Your team uses GitHub Actions for CI. You want to share a build cache across PR branches to speed up compile. Which approach is most effective?

**A)** Each branch has its own cache; no sharing.  
**B)** Use a monolithic cache key; all branches share one cache (risk of stale/wrong artifacts).  
**C)** Use scoped cache keys: `cache-linux-${{ runner.os }}-build-${{ hashFiles('**/Cargo.lock') }}`; allow restore from any branch.  
**D)** Rely on docker layer caching; rebuild locally.

**Answer:** C  
**Explanation:** GitHub Actions caching with smart cache keys (including dependency hashes) enables cross-branch reuse safely. Stale artifacts are detected (hash mismatch = new cache miss). This is faster than (A) and safer than (B). This pattern is used in real CI (e.g., Rust builds in gh-actions/setup-rust).

---

## 5. Your pipeline is a DAG (directed acyclic graph): Unit Tests → Integration Tests → Deploy. Integration Tests take 30 minutes. Can you parallelize to reduce total time?

**A)** No; Integration Tests depend on Unit Tests passing.  
**B)** Yes; run Unit Tests and Integration Tests in parallel if there are independent shards.  
**C)** Yes; run all stages in parallel; fail fast if any stage fails.  
**D)** No; DAG order is rigid.

**Answer:** B (partial) or C (pragmatic)  
**Explanation:** DAGs enforce data dependencies but allow parallel execution of independent nodes. Unit Tests and Integration Tests are independent *shards* (Unit Tests for module A, Integration Tests for module B can run in parallel). Tools like Bazel, Earthly, and GitHub's `strategy.matrix` exploit this. (C) is pragmatic: run all; fast-fail prevents wasted time.

---

## 6. Your backend service must be highly observable. You instrument logs, metrics, and traces. A user reports a 10-second latency spike. Which signal is most useful to diagnose?

**A)** Logs: grep for "ERROR" or "WARN".  
**B)** Metrics: graph of API latency over time (shows when spike occurred).  
**C)** Traces: sample a trace from the spike window; see which step (DB query, RPC call) was slow.  
**D)** All equally.

**Answer:** C  
**Explanation:** Metrics tell *what* (API latency spike), logs tell *why* (if errors), traces tell *where* (which service/step). For latency diagnosis, distributed traces (with span timings) pinpoint the bottleneck. Logs and metrics are coarser-grained. This is why tail-latency investigation is hard without traces.

---

## 7. Your service processes user requests in batches and in streams (real-time). Batch: every hour, export 1M records; Stream: ingest events, compute aggregates. Which is easier to test reproducibly?

**A)** Stream; real-time is simpler.  
**B)** Batch; deterministic inputs and outputs (fixed dataset, fixed time window).  
**C)** Both are equally testable.  
**D)** Neither; only e2e tests are reliable.

**Answer:** B  
**Explanation:** Batch processing is *temporally deterministic*: given a fixed dataset and a fixed time window, the output is reproducible. Streams are *temporally non-deterministic*: timing depends on network jitter, clock skew, and event order. This is why batch is easier to unit-test (no flakiness) and why stream tests often use `FakeClock` or deterministic scheduling.

---

## 8. You want to measure tail latency (p99, p999) of your API. Why is measuring via client-side metrics (histogram of request times) sometimes misleading?

**A)** Client clock is inaccurate.  
**B)** Network latency isn't captured (only server processing time is).  
**C)** Failed requests are excluded (they skew the distribution).  
**D)** All of the above.

**Answer:** D  
**Explanation:** Client metrics miss network jitter, retries, and errors. Server-side metrics (from a Prometheus scrape inside the service) are more accurate. Even better: distributed traces with spans for each layer. Tail latency diagnosis requires *all* signals: client (end-to-end), server (processing), and traces (where time was spent).

---

## 9. A scenario: Your team deploys a new backend service (v2) alongside the old (v1). Traffic is split: 90% to v1, 10% to v2. After 1 hour, you notice v2's error rate is 50% while v1's is 0.1%. Should you immediately roll back?

**A)** Yes; v2 is clearly broken.  
**B)** Yes, but sample errors first to understand the issue.  
**C)** Yes, but check if errors are in a small user segment (e.g., specific tenant) that can be excluded.  
**D)** No; wait for the 10% to stabilize.

**Answer:** B or C  
**Explanation:** Canary deployments (graduated rollout) are meant to detect issues early. A 50% error rate is a red flag. Before full rollback, triage: are errors in a specific feature/tenant (can reduce v2 traffic further)? Is it a transient startup issue (wait a bit)? Are errors being over-counted (sampling bias)? This is incident response: gather signals, triage, decide.

---

## 10. Your monitoring system alerts on `cpu > 80%`. This fires frequently due to legitimate load spikes during business hours. How do you reduce false positives?

**A)** Raise the threshold to 90%; ignore lower spikes.  
**B)** Use a multi-threshold alert: cpu > 80% *for 5 minutes* AND error_rate > 1%.  
**C)** Disable the alert; monitor manually.  
**D)** Increase cluster size to keep cpu < 80%.

**Answer:** B  
**Explanation:** Alert tuning is art + science. Single-signal alerts (cpu > 80%) are noisy. Composite alerts (cpu + latency + errors over time window) reduce false positives. This is *SLO-aligned alerting*: alert when the service risks missing SLA, not just when a single metric is high. See Google SRE book on alert design.

---

