# CSQ-C — Resilience, Distribution & Event-Driven Patterns (Module 04)

## 1. Your service calls a flaky backend. You implement exponential backoff with jitter: `wait = min(max_wait, base * 2^attempt + random(0, jitter))`. Why is the `random()` term essential?

**A)** It makes debugging harder; not essential.  
**B)** It prevents *thundering herd*—synchronized retries from many clients that re-overwhelm the backend.  
**C)** It ensures fairness; clients with worse luck get priority.  
**D)** It's a security feature; attackers can't predict retry timing.

**Answer:** B  
**Explanation:** Without jitter, 1000 clients all wait exactly 1s, then all retry at once (e.g., 1s, 2s, 4s). This causes a *thundering herd* and re-crashes the backend. Jitter spreads retries randomly, allowing the backend to recover gracefully. See AWS architecture blog on retry strategies.

---

## 2. Your service implements a circuit breaker. After 5 consecutive failures, it enters OPEN state (rejects requests immediately without calling the backend). After 30 seconds, it transitions to HALF_OPEN (sends a test request). Why the delay?

**A)** To give the backend time to recover.  
**B)** To let circuit breaker metrics cool down.  
**C)** It's arbitrary; any delay works.  
**D)** To allow operators to manually fix the issue.

**Answer:** A  
**Explanation:** The HALF_OPEN→CLOSED or HALF_OPEN→OPEN transition is crucial. A 30-second delay gives the backend time to recover from overload, restart, or resolve the incident. Retrying immediately after the circuit opens creates a *livelock*. Configurable delay (often 15-60s) is tunable per SLO.

---

## 3. Your payment system uses idempotency keys to prevent double-charging. A key is stored as `(key_hash, result)` in Redis. What happens if Redis expires the entry after 24 hours, then a client retries with the same key?

**A)** The second payment goes through; you've double-charged.  
**B)** Redis returns a cache miss; the server creates a new transaction entry.  
**C)** Either (A) or (B), depending on timing.  
**D)** Redis never expires; you're wrong.

**Answer:** A or C (both are risks)  
**Explanation:** Idempotency key retention must match retry window (how long a client might retry). If the window is > 24 hours, expiration is too aggressive. Best practice: store keys in durable storage (database) with explicit cleanup, or ensure retention covers the maximum retry window (often weeks for important ops).

---

## 4. Your team designs a distributed saga for a hotel booking: Step 1 = reserve room, Step 2 = charge card, Step 3 = send confirmation. Step 2 fails (card declined). What should happen?

**A)** Leave the room reserved; fail the saga.  
**B)** Compensate: cancel the room reservation (reverse Step 1), fail the saga.  
**C)** Retry Step 2 indefinitely until it succeeds.  
**D)** Succeed the saga; charge the customer later.

**Answer:** B  
**Explanation:** Sagas use *compensating transactions* to maintain consistency without distributed transactions. Card declined = payment failed = undo the room reservation. This is the saga pattern: each step is independently committed; failures trigger rollback logic. Contrast with XA (blocking locks) or eventual consistency (risky).

---

## 5. Your batch job exports 1M records to a data warehouse. It uses fan-out/fan-in: spawn 100 workers, each exports 10k records. One worker crashes mid-export. How do you avoid re-exporting the successful records?

**A)** Restart all 100 workers from the start.  
**B)** Assign each worker a deterministic shard (e.g., record ID % 100); restart only the failed worker's shard.  
**C)** Save progress after each batch; resume from last checkpoint.  
**D)** Accept re-export; dedup at the destination.

**Answer:** B  
**Explanation:** Deterministic sharding (work = f(input_id)) enables idempotent restarts. Worker 42 always processes records where ID % 100 == 42. If it crashes, you restart only that shard; other workers' output is already in the warehouse. This is faster and simpler than checkpointing.

---

## 6. Your event-driven system processes user signups via Kafka. Two services consume the `user.created` event: one sends a welcome email, one updates a cache. What happens if the email service crashes and falls behind?

**A)** The cache service waits (fan-in synchronization).  
**B)** Each service operates independently at its own pace (fan-out semantics).  
**C)** Kafka blocks producers; the entire pipeline backs up.  
**D)** Lost events.

**Answer:** B  
**Explanation:** Fan-out/fan-in with Kafka is *loosely coupled*. Services consume at their own offset. If email crashes, it falls behind on its partition offset; cache service is unaffected. This decoupling is a key benefit of event streaming over direct RPC.

---

## 7. You're implementing an actor model runtime. Actor A sends a message to Actor B, waits for a reply. Actor B crashes before replying. What's the best behavior?

**A)** A hangs forever waiting for the reply.  
**B)** A times out and receives a `DeadLetter` exception after T seconds.  
**C)** The runtime automatically restarts B and redelivers the message.  
**D)** A's message is lost.

**Answer:** B  
**Explanation:** Actor systems (Akka, Erlang) use *supervision hierarchies* and timeouts. If B crashes, A should timeout (not hang) and handle the failure explicitly. Automatic restart is optional (depends on supervision strategy). The key: async messaging + timeouts prevent indefinite hangs.

---

## 8. Your system applies policy-as-code: rate limit rules are stored in a YAML file and loaded at startup. A rate limit is now too strict; it's rejecting legitimate requests. Without restarting, how do you push the fix?

**A)** Edit the YAML file and hope hot-reload works.  
**B)** Store policies in a versioned store (e.g., Git); services watch for changes and reload configs (no restart).  
**C)** Restart the service with new YAML.  
**D)** Use an external policy engine (e.g., OPA/Rego) that services query at request time.

**Answer:** B or D (both enable zero-downtime updates)  
**Explanation:** Policy-as-code is most powerful when decoupled from deploy. Watching a config store (Git + webhook) or querying a live policy engine (OPA) enables policy changes without restarts. This is 12-Factor (config as env var/file) + SRE (rapid incident response).

---

## 9. A scenario: You're designing a multi-region LLM API. Requests write to the local region, then are asynchronously replicated to other regions. A user submits a prompt in region US-EAST and immediately switches to region US-WEST (different ISP). The prompt hasn't replicated yet. What should happen?

**A)** The prompt is missing in US-WEST; return an error.  
**B)** Use session affinity (sticky routing) to coerce the client back to US-EAST.  
**C)** Implement read-your-writes consistency with a cross-region lookup; if not found locally, query the origin region.  
**D)** Always replicate synchronously (defeats the purpose of replication).

**Answer:** C  
**Explanation:** This is the *read-your-writes* consistency guarantee. Session affinity (B) helps but isn't bulletproof (VPN, ISP changes, load balancer rebalancing). Cross-region lookup is more robust: try local region first, fallback to origin region if needed. See Dynamo paper on vector clocks for read-your-writes semantics.

---

## 10. Your event sourcing system stores every state mutation as an immutable event. A bug is discovered: events from March were computed incorrectly. To fix, you'd replay from March onwards to regenerate state. What's a challenge?

**A)** Replaying is slow; takes hours.  
**B)** Downstream systems (caches, indexes) may be stale after replay.  
**C)** Events are immutable; you can't delete buggy events.  
**D)** All of the above.

**Answer:** D  
**Explanation:** Event sourcing is powerful for auditability but requires *careful handling of bugs*. Replay is slow (no batching). Downstream systems must be invalidated. Immutability means you add a *compensation event* (inverse) rather than delete. This is why event sourcing is best paired with strong testing and feature flags.

---

