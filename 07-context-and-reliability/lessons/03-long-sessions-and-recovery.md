# Lesson 6.3 — Long sessions, scratchpads, `/compact`, and crash recovery

**Sub-lessons folded in:** 6.5 (context degradation in long sessions,
scratchpads, `/compact`), 6.6 (crash recovery manifests).

> **Scenario (predict before reading).** You're using Claude Code on
> a 4-hour refactor. Around hour 2, you notice the agent has started
> contradicting earlier decisions: it re-introduces a pattern it
> rejected an hour ago. Around hour 3, it claims a function is
> tested when you watched it skip the test. What's happening, and
> what's the right _operational_ discipline to prevent this on a
> multi-hour job? _Answer at the bottom._

---

## 1. Why long sessions degrade

Three independent failure modes, all empirically observed:

1. **Window pressure.** As the conversation grows, oldest content
   gets summarized or evicted. The summary is lossy (L6.1).
   Decisions made early — "we decided NOT to use pattern X" — get
   compressed into "we discussed pattern X" and the negation flips.
2. **Recency bias.** Later turns dominate. A pattern you rejected
   2 hours ago is less salient than something raised in the last 5
   turns, even if the rejection was a hard constraint.
3. **Drift from instructions.** The system prompt is at the very
   beginning. As the conversation fills the window, instructions
   compete with mid-conversation discussion for attention. Some
   instructions effectively _fade_.

The combined effect: quality degrades along a curve that's hard to
see until you trip over it. **The fix is operational, not magical.**

## 2. The scratchpad: durable memory outside the window

The reliable pattern for multi-hour work is to maintain a
**scratchpad** — a markdown file the agent writes to (and reads
from) every few turns. The scratchpad is **outside the context
window**; it's loaded on demand.

```
project/
  .scratch/
    decisions.md     # immutable log of decisions made
    todos.md         # tasks remaining; agent edits as it works
    facts.md         # case facts (L6.1) for this work session
    out-of-scope.md  # things we explicitly decided NOT to do
```

Conventions:

- **Decisions are append-only.** Each entry: date, the decision,
  one-line rationale, who decided (user / agent).
- **TODOs are mutable.** Mark `[x]` when done; keep history.
- **Out-of-scope is the most under-used file.** When the user
  says "we're NOT going to refactor the auth module", that
  decision is high-value information that _will_ get lost in
  summarization. Write it down.

The agent's instructions include: "Before proposing changes, read
`.scratch/decisions.md` and `.scratch/out-of-scope.md`. Append to
`.scratch/decisions.md` whenever a non-trivial decision is made."

This is the LLM equivalent of an **engineering logbook** — and it
solves the same problem (memory beyond your skull).

## 3. The `/compact` command and what it gives up

Claude Code's `/compact` command summarizes the conversation
in-place, freeing tokens. Important properties:

- It is **lossy**. Same risks as L6.1 summarization.
- It is **user-invoked**. The agent doesn't decide when.
- It happens **explicitly**. The conversation now visibly contains
  a `[compacted]` section.

When to use `/compact`:

- You're running low on window (>70% utilization) and the next
  step is high-context.
- You've finished a major sub-task and the discussion of _how_ it
  was done is no longer relevant — only the result matters.

When **not** to use `/compact`:

- During an active investigation; you need the details.
- When the next step depends on specifics from earlier turns.
- As a routine habit. Pay the tokens; keep the fidelity.

**Pair `/compact` with the scratchpad.** Before compacting, ask
the agent: "Write the key decisions and remaining TODOs to
`.scratch/decisions.md` and `.scratch/todos.md`." Now compaction
is safe — the durable record exists outside the window.

## 4. Crash recovery: the manifest pattern

Long-running agents crash. A network blip, a token-limit, an
API outage, a laptop sleep — any of these can interrupt a
multi-step workflow. Without recovery, you start over.

The pattern: a **manifest file** that records every completed step
with enough detail to resume from step `N+1`.

```yaml
# .scratch/manifest.yaml
session_id: 2026-05-26-refactor-billing
created: 2026-05-26T09:14:00Z
goal: "Migrate billing module from Stripe v1 to v2 API"
steps:
  - id: 1
    name: "Analyze current Stripe v1 usage"
    status: completed
    started: 2026-05-26T09:14:11Z
    completed: 2026-05-26T09:18:42Z
    artifacts: [".scratch/stripe-v1-call-sites.md"]
    output_hash: "sha256:7a3f..."
  - id: 2
    name: "Inventory v1→v2 breaking changes"
    status: completed
    started: 2026-05-26T09:19:01Z
    completed: 2026-05-26T09:25:18Z
    artifacts: [".scratch/v1-v2-diff.md"]
    output_hash: "sha256:9c12..."
  - id: 3
    name: "Update billing/charges.py"
    status: in_progress
    started: 2026-05-26T09:25:30Z
    checkpoint: "Replaced create_charge(); paused mid-refund_charge()"
```

On crash, the resume protocol is:

1. Load the manifest.
2. Find the first non-`completed` step.
3. Read its `checkpoint` (if any) and any artifacts.
4. **Resume from the checkpoint state**, not from step 1.

Key invariants:

- **Manifest writes are atomic.** Write to `manifest.yaml.tmp`,
  then `rename`. Never partially-written manifests.
- **Each step is idempotent or compensable.** A step that's
  partially done must be safely re-runnable, or have a
  documented compensating action (CS6.4 — sagas).
- **Artifacts are content-addressed.** `output_hash` lets the
  resume protocol detect "this step's output already exists; skip
  it" without re-running.

This is **write-ahead logging** for LLM workflows (CS12.2). Same
shape, same guarantees.

## 5. Putting it together: a long-session discipline

For any session expected to exceed ~1 hour:

1. **Initialize a scratchpad** (`decisions.md`, `todos.md`,
   `facts.md`, `out-of-scope.md`).
2. **Initialize a manifest** if the work is plan-shaped (M05 L5.3).
3. **Every ~10 turns**: have the agent re-read `decisions.md` and
   `out-of-scope.md` to refresh.
4. **Every completed step**: append to `manifest.yaml`, update
   `todos.md`.
5. **At natural breakpoints**: consider `/compact` _after_
   updating the scratchpad.
6. **On crash**: resume from manifest, not from scratch.

The discipline costs ~10% extra tokens. It saves entire sessions.

## 6. Anti-patterns

| Anti-pattern                                            | Why it fails                                                       |
| ------------------------------------------------------- | ------------------------------------------------------------------ |
| "Just keep going until the window fills"                | Quality degrades silently; you don't notice until output is wrong. |
| Using `/compact` as a routine every N turns             | You compress _active_ context, losing fidelity when you need it.   |
| Manifest stored in-context (in the conversation itself) | When the window evicts it, recovery fails.                         |
| Steps that are neither idempotent nor compensable       | Re-running step 7 corrupts state; you can't resume cleanly.        |
| Scratchpad that the agent doesn't re-read               | Writing to durable memory is useless if you don't read from it.    |

## 7. Mini-exercise

You're 3 hours into a session. The agent has just proposed a
change that contradicts a decision made at hour 1. What three
operational moves do you make, _in order_? Compare with
[exercises/README.md → E6.3](../exercises/README.md#e63).

## 8. Copilot drill

> _"Design a `.scratch/` directory layout for a multi-day data-
> migration project. List each file, its purpose, who writes
> (agent / human / both), and its update cadence. Then write the
> system-prompt addendum that tells the agent: (a) which files to
> read before any non-trivial action, (b) which to append to when
> decisions are made, (c) which never to read into the window
> unless explicitly asked (large data dumps)."_

## 9. Scenario answer

What's happening:

1. **Hour 2 contradiction:** the rejection of pattern X was
   summarized as "discussed pattern X" — negation flipped (L6.1).
2. **Hour 3 false claim:** recency bias. The agent's most recent
   self-narrative dominates over the actual tool-call history of
   2 hours ago.

Operational fix:

1. Pause. Have the agent **write current decisions and TODOs to
   `.scratch/`** before continuing.
2. Use `/compact` _only after_ the scratchpad write.
3. Add `.scratch/out-of-scope.md` with "Pattern X is rejected; do
   not re-introduce."
4. Tell the agent: "Before each non-trivial change, re-read
   `.scratch/decisions.md` and `.scratch/out-of-scope.md`."
5. Consider starting a fresh session that loads only the
   scratchpad as initial context. New window, same memory.

## 10. Key takeaways

- Long sessions degrade via **window pressure + recency bias +
  instruction fade**.
- The **scratchpad** moves durable memory _outside_ the window.
- `/compact` is a **lossy** user-invoked tool; pair it with a
  scratchpad write.
- A **manifest file** + content-addressed artifacts = crash
  recovery for LLM workflows (this is WAL, CS12.2).
- Each step must be **idempotent or compensable**.
- The discipline is ~10% token overhead and rescues entire
  multi-hour sessions.
