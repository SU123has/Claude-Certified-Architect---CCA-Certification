# CS7.3 — Copy-on-write and forking semantics

**Maps to Module 04 lesson 4.4 (`fork_session`).**

`fork_session` looks like an Anthropic feature; it's actually a 60-
year-old systems concept. Knowing the lineage makes the design
choices obvious.

## 1. Copy-on-write (CoW)

The idea: when you "copy" a data structure, **don't actually copy**.
Share the underlying pages / nodes. Only copy on the first _write_
to a shared region.

Implementations across history:

- **`fork()` (UNIX, 1969 → CoW added in BSD 4.3, 1986).** Parent's
  pages are marked read-only; child shares them. First write traps
  and copies the page.
- **`btrfs`, `ZFS` snapshots (filesystem).** Snapshot = pointer to
  the current root; writes go to new blocks; old blocks stay
  visible to the snapshot.
- **`git`'s object model.** Commits share unchanged trees and blobs;
  only modified objects are new.
- **Persistent data structures (Okasaki, _Purely Functional Data
  Structures_, 1998).** Same idea at the language level.

Why CoW dominates for "branch / explore" use cases:

- **Cheap.** O(1) snapshot; pay for divergence, not state size.
- **Isolated.** Branches can't corrupt each other.
- **Verifiable.** The lineage (parent → child) is explicit.

## 2. `fork_session` semantics in agent terms

```
parent.messages = [...]
child = fork(parent)
# Initially: child.messages content is logically identical to parent.
# Modify child: child gets its own copy on first append.
# parent.messages is untouched.
```

Three guarantees that make this safe:

1. **Lineage is recorded.** `child.parent_id = parent.id`. Audit can
   replay either branch.
2. **No back-reference from parent to child.** Parent does not know
   it was forked; cannot be polluted by child.
3. **Snapshot pinning is inherited.** Child has the same model id,
   tools hash, system prompt hash as parent at fork time.

## 3. When to fork

- **Explore an alternative** without losing the current path.
- **Try a hypothetical** ("what if the policy were X?") and see what
  the agent does.
- **Branch-and-test.** Run the same prompt against two coordinator
  strategies, compare outcomes.
- **Recover from a bad turn.** Fork from an earlier good checkpoint,
  proceed differently.

When **not** to fork:

- As a "save game" before every tool call (overhead grows).
- To run things in parallel that don't share history (just dispatch
  fresh subagents).
- To merge messages back into the parent (anti-pattern; merge
  _results_ not messages).

## 4. The merge problem

CoW makes branching cheap; **merging branches is hard**. In `git`,
merge is a deliberate ceremony with conflict resolution. In an agent
context, **don't try to merge message histories** — the conversation
DAG would be incoherent. Instead:

- Each fork produces a small **result** (a synthesis, a recommendation,
  a derived artifact).
- The parent receives that result as a tool result, evaluates, and
  proceeds.
- The fork's messages are kept for audit but never replayed into the
  parent's `messages`.

This is _exactly_ how subagent fan-in already works. Fork is just
"subagent inheriting parent's context."

## 5. Storage implications

If you implement forks naively (deep-copy `messages` at fork time),
you pay O(history size) per fork. For long-running sessions that's
expensive. Real implementations use:

- **Persistent vectors** (HAMT / RRB trees) under the hood.
- **Append-only logs** with branch pointers (like `git` packfiles).
- **Lazy materialization**: store the parent id + the delta; reconstruct
  on read.

For the curriculum you implemented `copy.deepcopy`. Production: pick
a persistent structure or a delta-based store.

## 6. Audit & reproducibility

A forked session is a _named experiment_. You can:

- Replay parent + child to confirm divergence point.
- Compare metrics on parent and child paths.
- Roll back to parent if child went badly.
- Cite the lineage in a postmortem.

This is the same value `git` provides for code: a structured way to
explore without losing history.

## 7. Anti-patterns

- **Mutating shared messages.** If two sessions point to the same
  list and one appends, the other sees it. Always deep-copy on
  fork _or_ use truly persistent structures.
- **Forking without recording parent id.** You lose lineage.
- **Forking inside a tight loop.** Storage blowup.
- **Merging messages back to parent.** Conversation DAG becomes
  incoherent.

## Further reading

- Ritchie & Thompson, _The UNIX Time-Sharing System_ (1974)
- Bonwick et al., _ZFS: The Last Word in Filesystems_ (2003)
- Okasaki, _Purely Functional Data Structures_ (1998) — Ch. on
  persistent data structures
- Linus Torvalds, _git internals_ — the object model is CoW
