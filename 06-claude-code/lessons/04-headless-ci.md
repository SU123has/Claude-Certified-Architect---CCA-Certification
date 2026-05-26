# Lesson 5.4 — Headless / CI: `-p`, JSON output, session isolation

**Sub-lessons folded in:** 5.7 (CI/CD with `-p`, `--output-format json`),
5.8 (session isolation: generator vs reviewer).

> **Scenario (predict before reading).** Your team wants Claude to
> review every PR and post a structured verdict (`approve` / `request_changes`
> / `comment`) to GitHub. The same agent also wrote half the code in
> those PRs. What's the architectural problem, and how do you fix it
> in the CI config? _Answer at the bottom._

---

## 1. Headless mode in one paragraph

Claude Code's interactive REPL is great for humans. CI/CD pipelines
are not humans. Headless mode (`claude -p "<prompt>"`) runs Claude
non-interactively:

- Input: prompt + flags.
- Output: plain text by default; JSON or stream-JSON with
  `--output-format`.
- Exit code: 0 success, non-zero on error.
- No prompts, no spinners, no confirmation dialogs.

This is the "Claude as a CI step" mode. Think `make` or `pytest` —
it does its job and prints results.

### Why CI integration matters for the exam

Exam scenario 5 is "Claude Code for CI/CD." Expect questions about:

- The flags (`-p`, `--output-format json`, `--max-turns`,
  `--allowedTools`, `--disallowedTools`, etc. — _exact_ names vary
  with the docs; learn the _concepts_).
- Structured-output parsing (JSON, JSON Schema).
- Caching, parallelism, batch vs stream (paired with M05.5 and CS10).
- Session isolation (this lesson, below).
- Hooks and policy enforcement (M04 L4.5).

---

## 2. Common CI flags & their CS lineage

| Flag (concept)                                | What it does                                | CS analogue                            |
| --------------------------------------------- | ------------------------------------------- | -------------------------------------- |
| `-p "<prompt>"`                               | One-shot prompt; exits after final response | `sh -c` / non-interactive shell        |
| `--output-format json`                        | Structured output (machine-parseable)       | `--json` everywhere (kubectl, gh, jq)  |
| `--output-format stream-json`                 | Streaming JSON, one event per line          | NDJSON, SSE                            |
| `--max-turns N`                               | Bounded agentic loop                        | Step budget (M04)                      |
| `--allowed-tools`                             | Whitelist of tools                          | Capability token (M03)                 |
| `--disallowed-tools`                          | Blacklist                                   | (Use allowed-tools instead, generally) |
| `--system-prompt`                             | Override system prompt                      | env-specific config                    |
| `--model`                                     | Select Claude variant                       | model pinning                          |
| `--session-id` / `--resume`                   | Continue a prior session                    | event sourcing (CS8)                   |
| `--print` (synonym for `-p` in some versions) | Non-interactive print mode                  | `--no-edit` style flags                |

**Exam tip:** when you see a multiple-choice question about a flag,
the _concept_ (capability scoping, structured output, step budget) is
what matters. Anthropic doesn't test flag spelling.

---

## 3. JSON output & schema discipline

Default text output is fine for humans. CI needs _parseable_. Two
options:

### 3a. `--output-format json`

A single JSON document at the end:

```json
{
  "type": "result",
  "session_id": "sess_xxx",
  "stop_reason": "end_turn",
  "usage": { "input_tokens": 1248, "output_tokens": 312 },
  "result": "Review summary text…"
}
```

Parse with `jq`. Wrap in a CI step that fails the job if `stop_reason
!= "end_turn"`.

### 3b. `--output-format stream-json`

One JSON event per line; useful for live progress:

```
{"type":"system","subtype":"init",...}
{"type":"assistant","message":{...}}
{"type":"tool_use",...}
{"type":"tool_result",...}
{"type":"result",...}
```

Useful for: log streaming to UI, real-time cost tracking, partial-
progress reporting.

### 3c. JSON Schema for the _content_

The `result` field above is still a string. For _real_ CI use, get
JSON inside that string by:

- Prompting: _"Return only a JSON object matching this schema: …"_
- Validating with `jsonschema` (Python) / `ajv` (Node) at the next
  step.

Pattern:

```yaml
# .github/workflows/claude-review.yml
- name: Claude review
  run: |
    claude -p "$(cat .github/prompts/review.md)" \
      --output-format json \
      --max-turns 5 \
      --allowed-tools 'Read,Grep,Glob,Bash(git diff:*),Bash(git log:*)' \
      | jq -r '.result' \
      > review.json

- name: Validate schema
  run: python -m jsonschema -i review.json schemas/review.schema.json

- name: Post to PR
  run: gh pr comment "$PR" --body-file review.json
```

Three properties at once:

- **Bounded.** `--max-turns 5` (no runaway loops).
- **Scoped.** `--allowed-tools` restricts to read-only investigation
  - git inspection.
- **Validated.** Schema check before posting.

---

## 4. Session isolation — generator vs reviewer

A core exam concept and one of the most-tested CI/CD patterns. The
problem:

> If the agent that _wrote_ the code also _reviews_ the code, it has
> a vested interest in approving its own work. It will rationalize
> its own choices. The reviewer is not independent.

This is the same principle as **separation of duties** in accounting,
or **independence of samples** in statistics. The CS lens: an
estimator using its own output as input has correlated errors. The
review signal is biased.

### Fix

Run the reviewer **in a separate session**, with:

- A separate `--session-id` (or no session — fresh context).
- A separate **system prompt** geared toward critique, not creation.
- A different **tool roster** (read-only for the reviewer).
- Ideally, a **different model variant** for additional independence
  (e.g., generator on Sonnet, reviewer on Opus or vice versa). Same
  model is acceptable if no other independence axes are available;
  _do not_ use the same session.

```yaml
- name: Generate
  run: claude -p "$(cat prompts/implement.md)" \
    --session-id "$CI_RUN-gen" \
    --output-format json > impl.json

- name: Review (separate session, read-only)
  run: claude -p "$(cat prompts/review.md)" \
    --session-id "$CI_RUN-rev" \
    --allowed-tools 'Read,Grep,Glob' \
    --output-format json > review.json
```

Two session IDs. Two prompts. Two tool rosters. The reviewer cannot
modify the artifact it's reviewing. Bias minimized; not eliminated
(the underlying model is the same), but the harness is no longer
_causing_ the bias.

### Why not "just trust the same session"?

Because:

- The same session has the generator's chain-of-thought in its
  history. The reviewer is primed to agree with it.
- Tools previously used (write, edit) are still in scope. The reviewer
  might "fix" things rather than report them.
- Token cost: the reviewer is paying for the generator's whole
  context, including its drafts.
- Auditability: distinct sessions = distinct logs = easier
  postmortem.

### Exam framing

If you see "the same agent both writes and reviews," the answer is
_always_ "separate sessions" + "different tool scopes" + (when
helpful) "different system prompt." Add "different model variant"
for higher independence if the question implies stakes are high.

---

## 5. Idempotency & determinism in CI

CI pipelines re-run. Claude in CI must be:

- **Reproducible.** `temperature=0` (or as close as possible) for
  review/extraction tasks. The exam likes
  `temperature` discussions for structured-output reliability.
- **Cached.** Don't re-call the API for content that hasn't
  changed. Hash the prompt + relevant file contents; cache the
  result by hash. (See CS10 for pipeline-caching patterns.)
- **Idempotent in side effects.** A re-run shouldn't post 2 PR
  comments. Use the M03 idempotency-key pattern: include
  `idempotency_key: $RUN_ID-review` and let the downstream (GitHub
  API) dedupe.

---

## 6. Cost & latency posture in CI

CI calls compound:

- 1000 PRs/day × 5 turns × 5k tokens = 25M tokens/day for review
  alone.
- Solutions: prompt caching (cache long-lived system prompts);
  smaller-model triage (Haiku for "is this PR even reviewable?"); Batch
  API for non-blocking work (next lesson).
- SLO: PR review should land in <2 min for developer flow. Use the
  fastest model that passes the eval; reserve Sonnet/Opus for the
  hard cases.

Add a CI step that records token usage from the JSON output and
emits a Prometheus metric per repo / per workflow. Cost runaways are
detectable only if measured.

---

## 7. Failure modes & how CI should handle them

| Failure                              | CI should…                                                                            |
| ------------------------------------ | ------------------------------------------------------------------------------------- |
| `stop_reason == "refusal"`           | Mark job as `warning`, post a brief note, **don't fail** the build.                   |
| `stop_reason == "max_tokens"`        | Mark as `error` and retry once with higher budget; if persists, fail.                 |
| API rate-limit                       | Retry with backoff (M04 L4.2); fail after attempts.                                   |
| JSON validation failure              | Fail the job. Don't post invalid output.                                              |
| Tool budget (`max-turns`) exhausted  | Mark as `error`. The agent ran out of room; the input is probably too big — chunk it. |
| Schema parse error in `result` field | Fail; surface the raw output for debugging.                                           |

A CI job that _always_ succeeds is broken. Some kinds of failures
should fail loudly; refusals (a feature) should not.

---

## 8. Scenario answer

The architectural problem: **same agent generates and reviews** →
biased review.

CI config fix:

- **Two GitHub Actions jobs** (or two steps), each with its **own
  `--session-id`**.
- **Different `--allowed-tools`:** generator gets write/edit;
  reviewer is **read-only** (Read, Grep, Glob, git inspection).
- **Different system prompts:** generator's prompt encourages
  shipping; reviewer's prompt encourages skepticism.
- **Optional:** different model variants for additional
  independence.
- **JSON-schema validation** of reviewer output before posting.
- **Idempotency key** to avoid duplicate PR comments on workflow
  re-runs.

---

## Mini-exercise

→ [E5.4 — Review pipeline design](../exercises/README.md#e54)

## Copilot drill

> _"Design a `claude-pr-review.yml` GitHub Action that: (a) runs on
> PR open / synchronize, (b) generates a review in a separate
> session from any prior 'generate' job, (c) outputs JSON validated
> against `schemas/review.schema.json`, (d) is idempotent across
> workflow re-runs, (e) caches its API call when the PR diff hash is
> unchanged, (f) fails the build only on hard errors (not on
> 'request_changes' verdicts). Include the prompt files and the
> schema."_

## Key takeaways

- **`claude -p`** = headless mode for CI. JSON output for
  parseability.
- Bound the loop with `--max-turns`; scope tools with `--allowed-tools`.
- **Validate JSON against a schema** in a separate CI step before
  doing anything with the output.
- **Generator and reviewer go in separate sessions** with separate
  tool rosters and ideally separate system prompts. Same agent →
  biased review.
- **Idempotency, caching, cost tracking** are CI-grade requirements,
  not nice-to-haves. Token bills compound.
- The exam tests _concepts_, not flag spelling. Capability scoping,
  structured output, step budgets, separation of duties.
