# CS8.3 — Session affinity, checkpointing, recovery

**Maps to Module 04 lesson 4.6.**

Multi-instance agent platforms ("you scale the host across N nodes")
introduce two questions: which node handles which session, and what
happens when a node dies mid-conversation?

## 1. Session affinity

In a stateless service, any request can go to any node. Sessions
break statelessness: the agent's `messages` evolve, and you want
turn N+1 to see the state from turn N.

Three options:

1. **Sticky sessions ("session affinity") at the load balancer.**
   Hash by session id; route all requests for that session to the
   same node. Requires consistent hashing or a directory.
2. **Centralized session store.** Every node reads/writes the
   session to a shared store (Redis, Postgres, DynamoDB) on every
   turn. Any node can serve any turn.
3. **Distributed log per session.** Each session is an event log in
   a topic (Kafka, Pulsar); nodes consume / produce. Works at very
   large scale but is overkill for most.

For agents in production, **(2) centralized session store** is the
default. Anthropic's API itself is stateless across turns; your
session store is the only place state actually lives.

Pros of centralized:

- No stickiness needed — easier ops.
- Crash of one node loses no state.
- Audit/replay built in.

Cons:

- Latency: read + write per turn (sub-millisecond for Redis;
  millisecond for Postgres; acceptable).
- Becomes a critical dependency. SLO must be ≥ overall service SLO.

## 2. Checkpointing

If a session takes minutes-to-hours (long agent investigations), a
mid-session crash without checkpoints loses everything. Strategies:

- **Per-turn checkpoint.** Persist `messages` (and metadata) after
  every assistant turn. Standard for high-stakes; cheap because
  turns are small.
- **Periodic time-based.** Every N seconds, flush. Fine for chatty
  low-stakes sessions.
- **Pre-tool-call checkpoint.** Persist _before_ executing a tool
  with side effects. Pairs with idempotency keys to make recovery
  exactly-once-feeling.

Recommendation: **per-turn + pre-tool-call**. Cheap; survives every
common failure mode.

## 3. Recovery semantics

After a crash, you restart the loop with the persisted state. What
should happen?

- **In-flight tool call mid-execution.** The persisted state knows a
  `tool_use` block was emitted but no `tool_result` was appended.
  Reissue the tool with the _same_ idempotency key. Server dedups;
  agent appends result. Loop resumes.
- **In-flight model call.** No persisted result. Restart that turn —
  the model will produce something (probably the same plan;
  determinism at temp=0).
- **Crashed mid-hook.** Hook decision wasn't persisted. Re-run the
  hook. If hooks are pure, this is fine. (If your hook isn't pure,
  fix it.)

The general principle: **save before side effects; replay after
crash.** This is the database / WAL playbook applied to agents.

## 4. The "no-orphan-tool-call" invariant

A `tool_use` without a paired `tool_result` is an invalid state for
the Anthropic API. Recovery must preserve the pairing:

```
messages = [..., {assistant: tool_use block}, ...]   # invalid mid-state
recover():
    if last block is unpaired tool_use:
        result = re-execute tool with same idempotency key
        append tool_result
```

If you can't re-execute (irrecoverable failure), append a synthetic
error envelope as the `tool_result` and let the loop continue (or
abort and surface the error).

## 5. Pinning the model & tools

If the model version or tools schema changes between checkpoint and
resume:

- **Same model & tools.** Resume cleanly.
- **New model version.** Probably fine, but log the version change;
  semantic drift can happen.
- **New tool schema.** Old tool_use blocks may no longer validate.
  Strategies: (a) keep the old version available indefinitely for
  resume; (b) inject a "tools have changed since this session
  started" notice and let the agent adapt.
- **Different system prompt.** Same approach: keep the old version
  pinned with the session.

This is why the session snapshot pins `{model, tools_hash,
system_prompt_hash}`. The pin lets recovery detect drift and react.

## 6. Distributed locks?

If a session can be served by any node, what stops two nodes from
processing turn N+1 simultaneously (e.g., user double-clicks)?

- **Optimistic concurrency.** Store `version` on the session; CAS on
  update; second writer's commit fails; client retries.
- **Lease-based lock.** Acquire a short lease before processing;
  release after. Crashes free the lease via TTL.
- **Idempotency at the user-message boundary.** Each user submission
  has a client-generated key; server dedups.

Recommendation: **optimistic concurrency** + **idempotency on user
input**. Avoid full distributed locks unless absolutely necessary;
they bring liveness hazards.

## 7. Operational telemetry per session

Standard metrics:

- Session age, last-touched timestamp.
- Turn count, tool-call count, token count.
- Cost (input + output tokens × price).
- Hook decisions (allow / block / modify counts).
- Subagent invocations + their results.
- Errors by category.
- Latencies (model call, tool call).

These let you:

- Bill by session.
- Page on cost runaways.
- Quantile-track quality (replay random sessions through evals).
- Detect stuck sessions (last_touched older than expected).

## 8. Anti-patterns

- **Sticky load balancer + in-memory session.** One node restart →
  everyone in that node's sessions is dead. Centralize the store.
- **No checkpointing on long sessions.** A crash after hour 2 of a
  3-hour investigation is unrecoverable.
- **Recover by replaying without idempotency.** Duplicate writes.
- **Distributed locks with no TTL.** Crash leaves the lock held
  forever; nobody else can resume the session.
- **Letting the model see internal session ids, version pins, etc.**
  Infrastructure plumbing; the model has no business reasoning about
  it.

## 9. Connection to capstone

Capstone 2 (Customer Support Resolution Agent) requires this stack:

1. Centralized session store (in-memory for the exercise; document
   how you'd swap to Postgres).
2. Per-turn checkpointing (already implied by the M04 example).
3. Idempotency keys on tools with side effects (M03 invariant).
4. Snapshot pinning + staleness detection on resume (M04 example).
5. Hook-based policy enforcement (M04 example).

Each piece is independently exam-relevant; together they make a
defensible production architecture.

## Further reading

- Pat Helland, _Idempotence Is Not a Medical Condition_ (CIDR 2012)
- Brewer, _CAP twelve years later_ (2012)
- Marc Brooker, _Leader election in a distributed system_ (AWS Builder's Library)
- The Anthropic API stateless conversation contract — the architectural
  reason all of this lives in _your_ layer.
