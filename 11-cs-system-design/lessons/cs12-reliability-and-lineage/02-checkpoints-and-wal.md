# CS12.2 — Checkpoints, WAL, sagas

> _"The fundamental rule of crash recovery: if we don't know
> what happened, we must assume the worst."_ — Mohan et al.,
> _ARIES_ (1992).

Long-running stateful work — database transactions, file system
operations, multi-step workflows, LLM agent sessions — all face
the same problem: **machines crash mid-work**. The discipline of
_how_ you record progress so you can resume safely is older than
SQL, and it applies directly to agent recovery (M06.3).

## The problem

A 4-step workflow:

```
1. charge_customer  → external API call
2. update_inventory → database write
3. send_email       → external API call
4. mark_order_complete → database write
```

You crash between steps 2 and 3. On restart, what do you do?

- Re-run from step 1? You **double-charge** the customer.
- Skip everything? You leave an order with inventory consumed but
  no confirmation.
- Skip to step 3? But you don't _know_ you crashed at step 2
  unless you wrote down "I started step 2" and "I completed step
  2."

This is the fundamental problem of crash recovery: **you must
durably record what you've done before the next thing can be
safely attempted.**

## Write-ahead logging (WAL)

The trick: **before** doing operation X, write "I am about to
do X" to durable storage; **after** completing X, write "I
completed X."

```
1. log "begin step 2: update_inventory"
2. fsync the log
3. do step 2
4. log "completed step 2"
5. fsync the log
```

On restart:

- Read the log.
- For each "begin" without a matching "completed": either roll
  forward (re-run if idempotent) or roll back (compensating
  action).
- For each "completed": skip.

This is **write-ahead logging** — the bedrock of every relational
database since System R (IBM, 1979). The same principle drives:

- Filesystem journals (ext4, NTFS, ZFS).
- Distributed consensus logs (Raft, Paxos).
- Event-sourced systems (Kafka, EventStore).
- Agent recovery manifests (M06.3).

**The invariant: the log is fsynced before any "real" side effect
that the log refers to.** Get the order wrong and recovery is
impossible.

## Atomic file writes

The simplest WAL trick, used everywhere including this module's
example code:

```python
def atomic_write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)   # atomic on POSIX & Windows
```

Why this works: `os.replace` is atomic at the filesystem level —
either the new file is there or the old file is there, never a
half-written file. **No process can ever see a partial state.**

Three things going on:

1. Write to a temp file (so the canonical path stays intact).
2. `fsync` (so the data actually hits the disk, not just the OS
   buffer).
3. Atomic `rename` (so the visible swap is a single transaction).

Skip any one of these and you have a window during which a crash
corrupts state. This is in M06's `ManifestStore.save`.

## Checkpoints

A **checkpoint** is a "you can safely resume from here" marker.
It's the same idea as a WAL entry, but operates at a higher
level of granularity:

- A relational DB takes a checkpoint when it knows everything
  before some log position has been flushed to the actual data
  files. On crash recovery, replay starts from the last
  checkpoint, not from the beginning of time.
- A stream processor checkpoints input offsets (Kafka consumer
  groups, Flink checkpoint barriers).
- An ML training run checkpoints model weights every N steps so
  a multi-week run survives an outage.
- An agent checkpoints "decisions made so far" to its scratchpad.

The trade-off: **checkpoint too often** and you pay write cost
constantly; **too rarely** and you lose work on crash. The sweet
spot is "frequent enough that the lost-work window is acceptable;
infrequent enough that throughput isn't dominated by checkpointing."

## Idempotency

A step is **idempotent** if running it twice has the same effect
as running it once. Recovery becomes trivial: on any crash,
just re-run unfinished steps.

- `UPSERT user WHERE id=X SET email=Y` — idempotent.
- `INSERT user(email=Y)` without uniqueness — **not** idempotent;
  produces duplicates.
- `POST /charge` with an **idempotency key** — idempotent if the
  service honors the key.
- `POST /charge` without a key — **not** idempotent; double-
  charges.

**The single biggest reliability lever you have is making your
side-effecting operations idempotent.** Every external API call
that can be made idempotent (Stripe, Anthropic, AWS — all support
idempotency keys) should be. The agent design implication: when
you tool-call `issue_refund`, pass a deterministic idempotency
key derived from `(session_id, step_id)`.

## Sagas: when you can't be idempotent

Some operations are _irreversible by re-running_ — sending an
email is the canonical case. You can't "un-send" and you can't
"send the same email again without consequence" (the user gets
two).

For these, you use a **saga**: a sequence of steps, each with a
**compensating action** that semantically undoes it (without
literally reversing the operation):

| Forward step          | Compensating action     |
| --------------------- | ----------------------- |
| `charge_customer`     | `refund_customer`       |
| `book_flight`         | `cancel_flight_booking` |
| `send_welcome_email`  | `send_apology_email`    |
| `update_inventory`    | `restore_inventory`     |
| `mark_order_complete` | `mark_order_pending`    |

On failure, the saga walks **backward** through the completed
steps, running compensating actions, then surfaces the failure.
This is how distributed transactions are done in microservices —
without 2-phase-commit's blocking semantics.

For agents, sagas are the answer to "what if the agent crashes
mid-multi-tool workflow." Each tool call is either idempotent or
has a compensator; the manifest records both directions.

## Recovery contract for an agent workflow

The disciplined manifest from M06 enforces:

1. **Each step is either idempotent or has a compensating action.**
2. **The manifest is fsynced before any side effect that depends
   on it.**
3. **Each step's output is hashed and recorded.** Re-running a
   completed step is a no-op (skip on hash match).
4. **In-progress steps are reset to pending on resume.** They get
   re-run from scratch (relying on idempotency).
5. **Failed steps are surfaced explicitly.** They do not silently
   re-run.

This is the same recovery contract as a database transaction
manager, applied to an LLM workflow. It's also exactly what the
M06 example tests verify.

## What to memorize

- WAL: log the intent before the action; log completion after.
- Atomic file write: write tmp → fsync → rename.
- Checkpoint = "safe resume point"; trade frequency vs throughput.
- Idempotency is the single biggest reliability lever; use idempotency keys on every external API.
- Sagas: for non-idempotent ops, define compensating actions.
- Agent recovery is a special case of WAL + sagas with the manifest as the durable log.

## Reading

- Mohan et al., _ARIES: A Transaction Recovery Method Supporting Fine-Granularity Locking and Partial Rollbacks Using Write-Ahead Logging_ (1992) — the foundational paper.
- Garcia-Molina & Salem, _Sagas_ (1987).
- _Designing Data-Intensive Applications_, Kleppmann, ch. 7-9.
- AWS Well-Architected Framework — _Idempotency in distributed systems_.
