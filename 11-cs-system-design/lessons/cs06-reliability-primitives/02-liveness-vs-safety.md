# CS6.2 — Liveness vs safety; failure-mode classification

The classical lens for reasoning about correctness of a system that
runs _forever_ (a server, an agent loop).

## Definitions (Lamport, 1977)

- **Safety property:** "Nothing bad ever happens." A _safety violation_
  can be detected by observing a finite execution prefix.
- **Liveness property:** "Something good eventually happens." A
  _liveness violation_ requires an infinite execution to confirm.

Every correctness property is a conjunction of a safety and a liveness
part (Alpern & Schneider, 1985).

Examples for an agent loop:

| Property                                         | Kind     |
| ------------------------------------------------ | -------- |
| Never call `delete_account` without confirmation | Safety   |
| Never retry > 3 times                            | Safety   |
| Eventually return a response to the user         | Liveness |
| If `end_turn` arrives, the loop exits            | Liveness |
| Cost stays under $X per session                  | Safety   |
| Total tool calls bounded by `max_steps`          | Safety   |

## Why this matters for agents

- **Liveness depends on the harness, not the model.** The model can
  emit anything; only the harness can guarantee "the loop eventually
  exits." Hence: step budget + wall-clock deadline are _liveness
  guards_.
- **Safety depends on hooks + wrappers, not the prompt.** A prompt is
  a _recommendation_ about safety. A hook that blocks the call is
  the actual safety mechanism.
- **The two interact.** A hook that blocks a tool call is safety; it
  must also surface a typed error so the model can make progress
  (liveness). A hook that _silently swallows_ the call is a liveness
  bug — the loop has no signal to recover.

## Failure-mode classification

Map every failure your agent can experience to one of these classes.
The class determines the _layer_ that should handle it.

| Class                | Example                         | Handle at          | Retryable?            |
| -------------------- | ------------------------------- | ------------------ | --------------------- |
| Validation           | Bad arg shape, schema violation | Wrapper            | No                    |
| Authentication       | Expired token, bad creds        | Wrapper / infra    | No                    |
| Authorization        | Permission denied               | Hook / wrapper     | No                    |
| Not found            | Customer doesn't exist          | Wrapper            | No                    |
| Conflict             | Optimistic concurrency clash    | Wrapper / model    | Sometimes             |
| Rate limit           | 429                             | Wrapper (backoff)  | Yes                   |
| Upstream unavailable | 5xx, network error              | Wrapper (breaker)  | Yes                   |
| Timeout              | Deadline exceeded               | Wrapper            | Yes (smaller request) |
| Internal             | Bug, panic                      | Wrapper (surface)  | Once                  |
| Policy block         | Hook said no                    | Hook → model       | No                    |
| Refusal              | Model `stop_reason="refusal"`   | Loop               | No                    |
| Budget exhausted     | Step / time / $ cap hit         | Loop               | No                    |
| Unknown              | Anything not above              | Loop (fail loudly) | No                    |

The Anthropic exam loves "which layer handles X" questions.

## Eight failure-mode questions to ask of any agent design

1. What happens if a tool returns success but with bad data?
2. What happens if a tool returns 503 forever?
3. What happens if the model refuses?
4. What happens if a hook says block?
5. What happens at exactly `max_steps + 1`?
6. What happens at exactly the wall-clock deadline?
7. What happens if a fork's subagent crashes?
8. What happens if you resume a session whose tools have changed
   shape since?

If you can't name the layer that handles each, your design isn't done.

## Connection to the agent loop

- **Step budget = liveness guard.** Without it: infinite loop possible.
- **Wall-clock deadline = liveness guard.** Without it: stalls hide.
- **Tool wrappers = safety guards.** They catch every failure category
  _before_ the model sees raw exceptions.
- **Hooks = safety guards.** Block / clamp before bad things happen.
- **Refusal / unknown stop_reason = both** — they protect safety (don't
  do bad things) but you need clean termination (liveness) too.

## Further reading

- Lamport, _Proving the Correctness of Multiprocess Programs_ (1977)
- Alpern & Schneider, _Defining Liveness_ (1985)
- Nancy Lynch, _Distributed Algorithms_ — Ch. on safety/liveness
