# CS8.2 — Event sourcing & session storage

**Maps to Module 04 lesson 4.6 (sessions).**

The session store you designed in Module 04 is, structurally, an
event-sourcing system with branching support. Knowing the formal
pattern makes the storage / replay / retention choices obvious.

## 1. Event sourcing in one paragraph

Greg Young popularized it (mid-2000s building on CQRS). The idea:

> **Don't store current state. Store the sequence of events that
> produced current state. Re-derive state by replaying events.**

A bank balance isn't a number; it's the sum of `deposit` and
`withdraw` events. The number is a cached projection of those events.

An agent session isn't a state; it's the ordered log of
`user_message`, `tool_use`, `tool_result`, `assistant_message`
events. Everything else (current context, audit trail, replay) is a
projection of that log.

## 2. Why event-sourced sessions are the right default

- **Replay.** Reconstruct exactly what the agent saw on turn 12.
  Critical for postmortems and evals.
- **Audit.** Immutable history. Compliance auditors love this.
- **Time travel.** Resume from any checkpoint, not just the latest.
- **Branching.** Fork = a new log starting from a point in the
  parent log.
- **Schema evolution.** Old events can be re-projected through new
  projection logic without rewriting history.

## 3. The append-only invariant

Once an event is written, it is never modified or deleted.
Corrections happen by writing a new event:

- Mistake: stored phone number was wrong.
- Wrong fix: edit the row.
- Right fix: append `customer_phone_corrected` event.

Reasons:

- **Auditability.** "Who changed what when" is automatic.
- **Concurrency.** Append-only is the easiest concurrent primitive.
- **Reproducibility.** Yesterday's report is yesterday's events;
  re-running tomorrow yields the same report.

Implication for session stores: **`messages` is append-only**;
compaction creates a _new_ message ("summary of previous N messages")
rather than deleting old ones.

## 4. Snapshots: an optimization, not the primary store

Replaying 10,000 events on every read is slow. Snapshots cache state
at a point in time:

```
snapshot at event #100 = projection(events[0..100])
read state at event #150 = apply(snapshot, events[100..150])
```

Snapshots are derived data; they can be regenerated from the log.
They never replace the log.

For sessions: a **compacted context** is essentially a snapshot of
the conversation. The raw turns remain in the immutable log; the
_active context_ is the snapshot + recent events.

## 5. Projections: many views of one log

The same log can power many "read models":

- **Current context** for the agent (compacted + recent).
- **Audit timeline** for compliance.
- **Cost report** by aggregating token counts.
- **Eval replay** by replaying turns through a new model.
- **User-facing transcript** by selecting visible messages.

Each projection is recomputable from the log. None can corrupt the
log.

## 6. Branching = fork in event-sourcing terms

A fork is "start a new stream that initially shares its prefix with
another stream." Implementations:

- **Copy-on-write** (deep-copy events at fork time). Simple; storage
  overhead grows linearly per fork.
- **Pointer + delta** (child references parent up to event N; only
  child's own events are stored after). Cheap; reads need to walk
  the chain.
- **Per-stream segments with shared blocks** (`git`'s approach).
  Best of both; more complex to implement.

For a curriculum: copy-on-write is fine. For production: pointer +
delta is the right default.

## 7. Retention & deletion

Append-only logs need a retention policy or they grow forever:

- **TTL by category.** Tool results: 30 days. User messages: 1 year.
  Audit events: per regulation (7 years for SOX).
- **Tombstone events for GDPR.** Append a `pii_deleted` event;
  projections honor it by redacting. The _fact_ that data once
  existed is part of the audit; the _data itself_ is gone.
- **Legal hold flag.** Suspends retention for a specific subject /
  case until the hold is lifted.
- **Archive vs delete.** "Archive" = move to cheaper / colder storage.
  "Delete" = irrecoverable. Both should be auditable events.

## 8. WORM storage for compliance

WORM = **Write Once, Read Many**. Hardware (compliance tape, S3
Object Lock with retention) ensures even a privileged admin cannot
modify or delete records before their retention expires.

Use WORM for:

- HIPAA-covered conversation logs.
- SOX-covered financial agent transactions.
- Litigation hold artifacts.

Don't WORM-store _everything_. Cost balloons. Separate the
compliance-critical events from the rest.

## 9. Idempotent appends

Sessions are written from a stateful loop that can crash and retry.
Each event must have a unique key so retries don't double-append:

```
event_id = uuid4()
session.append(event_id=event_id, payload=...)  # store dedups by event_id
```

This is the M03 idempotency-key pattern applied at the session-store
boundary.

## 10. Anti-patterns

- **In-place edits.** Always append a correction event instead.
- **Storing only the latest state.** You lose audit, replay, branching.
- **Mixing read model with log.** The log is sacred; projections are
  disposable. If you can't regenerate a projection from the log,
  your log is missing events.
- **No retention policy.** Storage cost compounds forever; GDPR
  obligations get violated.
- **Snapshots replacing the log.** Then it isn't event sourcing
  anymore.

## Further reading

- Greg Young, _CQRS Documents_ (2010)
- Martin Fowler, _Event Sourcing_ (martinfowler.com, 2005)
- Vaughn Vernon, _Implementing Domain-Driven Design_ — Ch. on event
  sourcing
- Pat Helland, _Immutability Changes Everything_ (CIDR 2015)
