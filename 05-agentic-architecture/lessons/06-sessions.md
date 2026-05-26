# Lesson 4.6 — Sessions: `--resume`, `fork_session`, Named Sessions, Staleness

> **Time:** ~25 min · **Covers:** sub-lesson 4.12.
>
> A session is the _durable state_ of an agent conversation. Get
> session management right and long-running investigations become
> trivially reproducible. Get it wrong and every retry is a fresh
> $20 of tokens.

---

## 1. What a session IS

A session = a persisted record of:

- The `messages` list (full conversation).
- The system prompt and tool roster used.
- The model/parameter snapshot.
- Metadata: session id, parent session id (if forked), creation time,
  last-touched time, owner.

It is _not_:

- A "memory" the model has innately. The model is stateless; the
  session carries state on its behalf.
- A guarantee of reproducibility — sampling is non-deterministic unless
  you also pin temperature=0 + the seed (when available).

---

## 2. Operations on sessions

### 2.1 `--resume <id>` — continue where you left off

Load the persisted `messages`, present them to the model as the
ongoing conversation, accept the next user input. Common uses:

- A multi-day debugging session.
- "Pick up the report we started yesterday."
- A failed step gets retried after fixing the upstream.

### 2.2 `fork_session` — branch off a copy

Already covered in [Lesson 4.4 §2](./04-parallelism-and-decomposition.md).
The session manager assigns a new id, sets `parent_id`, and snapshots
state. Tree of sessions, not a list.

### 2.3 Named sessions

Instead of cryptic IDs (`sess_8c3a…`), tag sessions with human-readable
names: `"weekly-report-w42"`, `"customer-1234-investigation"`. Powerful
for:

- Daily/weekly recurring workflows where you want yesterday's session
  next to today's.
- Multi-user systems where each user has a few named sessions.

Implementation: a `(name, owner) → id` mapping that lives alongside
the session store.

### 2.4 Listing / searching

`agent sessions list --owner alice --since "1 week ago"` — basic
session navigator. For audit and operations.

### 2.5 Deletion / archival

After a retention period, archive old sessions (cheap cold storage)
and purge from hot storage. Schema:

```jsonc
{
  "id": "sess_8c3a",
  "status": "active" | "archived" | "deleted",
  "last_touched": "2026-02-01T12:00:00Z",
  ...
}
```

---

## 3. Staleness — the silent failure mode

A session that's been idle for hours/days has a problem: **the world
moved on**. Specifically:

- Tool versions / schemas changed.
- The user's data changed (new orders, refunds processed elsewhere).
- The model version was updated (rare but it happens).
- The system prompt or hooks were updated.

If you `--resume` blindly, the model carries assumptions from the
_old_ world into the _new_ world. Bad calls follow.

### 3.1 Staleness heuristics

Define a freshness budget per workflow:

| Workflow type          | Stale after           |
| ---------------------- | --------------------- |
| Real-time chat         | 1-4 hours             |
| Day-long investigation | 24-48 hours           |
| Project-spanning agent | days-weeks            |
| Compliance review      | until artifact closed |

On resume:

- If `now - last_touched > budget` → flag as stale. Inject a
  refreshed system context at the top of the next turn: "_Resumed
  after 3 days. Tool versions, data, and policy may have changed.
  Re-verify before acting._"
- Optionally re-fetch a few key data items as the first "refresh
  step."

### 3.2 Schema/version pinning

A robust session stores:

```jsonc
{
  "snapshot": {
    "model": "claude-sonnet-4-5-20251015",
    "tools_hash": "sha256:...",
    "hooks_hash": "sha256:...",
    "system_prompt_hash": "sha256:...",
  },
}
```

On resume, compare current versions to snapshot. Mismatch → warn and
require either an explicit "continue anyway" flag or a migration.

> **CS adjacency — event sourcing.** A session is the _log_ of events
> (messages, tool calls, tool results). Replaying the log against a
> _consistent_ environment is event sourcing. Replaying against a
> changed environment is data corruption. Version pinning bridges the
> gap.

---

## 4. Session affinity in multi-host deployments

If your agent runs in a cluster:

- A session is owned by one node (the one with the in-memory state).
- Subsequent requests for that session should land on the same node →
  **sticky load balancing** by session id.
- When a node dies, the session must be recoverable from durable
  storage → **periodic checkpointing** of `messages` to disk/DB.

Tradeoffs:

- **Stateful node + checkpoints:** fast (in-memory between writes),
  durable on node loss, requires sticky routing.
- **Stateless node + DB-per-request:** simpler ops, higher latency
  per request (full session round-trip), trivially scalable.

For most teams: start stateless; introduce stickiness only when
latency or DB cost demands it.

---

## 5. The session store contract

Whatever your backend (SQLite for solo dev, Postgres for production,
Redis for ephemeral chat), the contract is small:

```python
class SessionStore(Protocol):
    def create(self, system: str, tools: list, owner: str) -> Session: ...
    def get(self, session_id: str) -> Session: ...
    def append(self, session_id: str, messages: list) -> None: ...
    def fork(self, session_id: str) -> Session: ...
    def list(self, owner: str, since: datetime | None = None) -> list[Session]: ...
    def archive(self, session_id: str) -> None: ...
```

This is your **persistence port** in hexagonal architecture. The
agent loop depends on `SessionStore`; SQLite/Postgres/Redis are
adapters.

---

## 6. Checkpointing strategy

Three policies:

- **Per-turn checkpoint.** After each model call + tool execution
  round, persist. Simplest; highest durability; ~2x write load.
- **Periodic checkpoint** (every N seconds or every K turns). Less
  write load; risk of losing recent turns on crash.
- **End-of-session checkpoint** only. Lowest write load; loses
  everything on crash.

For agents that take destructive actions or that you bill users for,
**per-turn checkpointing** is the right default. The write cost is
trivial compared to model token cost.

---

## 7. Auditability & legal holds

Sessions are increasingly _evidence_:

- Customer-support agents: "did your AI promise me X on date Y?" → pull
  the session.
- Compliance audits: "show me every action this agent took on
  account Z."
- Incident review: "the agent did the wrong thing; reconstruct what
  it saw."

Implications:

- Sessions are _immutable append-only_ once written; never edit.
- Retention: minimum your industry requires (HIPAA: 6 years; SOC2:
  varies; finance: often 7+ years).
- Legal hold: a flag that prevents archival/deletion during litigation.
- Redaction-on-export: PII can be scrubbed for external sharing, but
  the original must be preserved internally with restricted access.

> **CS adjacency — WORM storage.** "Write once, read many." Sessions
> belong on WORM-like storage with retention policies. S3 Object Lock,
> Azure Immutable Blob.

---

## 8. The "session = first-class API object" mindset

Treat sessions as the unit of:

- **Pricing.** "This session cost $X." Easy to surface to users.
- **SLO.** "p95 session latency < Y." End-to-end, not per-call.
- **Eval.** "What's our accuracy on the 'refund' workflow?" — replay
  past sessions through the current agent + tools and compare results.

Storing sessions in a structured store enables all three. Without
that, you have a chat client, not a platform.

---

## 9. Worked example: a customer support session

Day 1: user opens ticket. Agent creates `sess_001`, runs through 5
turns, escalates to a human.

Day 3: human responds; user comes back. Agent `--resume sess_001`:

- Detects 2-day gap → fetches fresh customer data via tool.
- Notices system prompt was updated yesterday → notes "policy v2.1"
  is now active.
- Replies based on fresh state.

Day 5: a second user with similar issue arrives. Manager wants the
agent to "approach it like ticket 001" — fork: `fork_session sess_001
--new-user user_b`. Strip user_a's PII via export-redaction hook;
keep the strategy/conversation pattern; substitute user_b's data.

That's the operational power.

---

## 10. Anti-patterns

- **No staleness check on resume.** Agents drift into nonsense
  silently.
- **Mutable sessions** (editing past messages to "clean them up").
  Destroys audit and reproducibility.
- **Sessions only in process memory.** One crash = total loss.
- **Session IDs in URLs without auth.** Anyone with the URL can
  resume. Treat them like access tokens.
- **No version pinning.** Resume after a model rev → behavior
  changes silently → silent regression.
- **One giant session forever.** Token cost grows linearly; quality
  degrades past the model's effective context window. Spawn new
  sessions for new tasks; link via metadata.

---

## 11. Mini-exercise

For each, identify the session decision:
[`../exercises/README.md`](../exercises/README.md#e46).

1. A user resumes a 3-week-old session. What do you do at resume?
2. A coordinator wants to "try a different strategy" mid-session
   without losing the current one.
3. A daily report agent needs yesterday's report context to write
   today's.
4. Your agent crashed mid-tool-call; the user retries.
5. A regulator asks for every action the agent took on account X
   in March.

---

## 12. Copilot drill

> _"Design the session storage schema (SQL DDL) for a multi-tenant
> agent platform. Include: tables for sessions, messages, forks,
> tool-call audit, version pinning, retention policy, and legal
> holds. Then describe the indexes and access patterns."_

---

## 13. Take **[Quiz Q8](../quiz.md#quiz-q8--hooks-workflows-sessions)**.

## 14. Key takeaways

- A session = persisted conversation + snapshot of model/tools/hooks.
- Core ops: **resume, fork, name, list, archive**.
- **Staleness** is the silent killer; check freshness on resume;
  version-pin tools/hooks/system prompt.
- Sessions are **immutable append-only**; required for audit and
  reproducibility.
- Checkpoint per-turn for high-stakes agents; less often otherwise.
- Sessions are first-class: price, SLO, and eval at session
  granularity.

That's Module 04's lessons complete. Take Q6, Q7, Q8 if you haven't
already; then explore the examples and the CS6/CS7/CS8 companion.
