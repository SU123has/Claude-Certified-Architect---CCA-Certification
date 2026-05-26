# CS10.1 — Pipelines as DAGs with caching

> _"Make is older than I am and still the best build system."_
> — every senior engineer, eventually.

A CI pipeline is a **directed acyclic graph** (DAG) of tasks plus
a **content-addressable cache** of their outputs. Everything good
about pipelines — speed, reproducibility, debuggability — falls
out of getting those two pieces right.

## DAG structure

A pipeline node is `(inputs, command, outputs)`. An edge is "this
node's output is that node's input."

For a pipeline to be:

- **Sound** — execute every node before its consumers.
- **Reproducible** — same inputs → same outputs.
- **Cacheable** — skip a node if a previous run had the same inputs.

You need **content-addressed** inputs and outputs: hash of source

- hash of dependencies + hash of command line → cache key.

### Worked example: a typical CI pipeline

```mermaid
graph LR
  src[Source checkout] --> install[Install deps]
  install --> lint[Lint]
  install --> typecheck[Type check]
  install --> unit[Unit tests]
  install --> build[Build]
  build --> integ[Integration tests]
  lint --> verdict[Verdict]
  typecheck --> verdict
  unit --> verdict
  integ --> verdict
```

Each node is a fan-in/fan-out point. **Parallelize where the DAG
allows.** Most CI tools (GitHub Actions, GitLab CI, CircleCI) let
you express `needs:` relationships and run independent jobs
concurrently — that's literally executing the DAG.

## Content-addressable caching

The seminal modern build systems — **Bazel, Buck, Pants, Nix,
Turborepo** — share one architectural insight: **cache by content
hash, not by timestamp**.

### Why timestamps lose

- `make` uses mtime. Branch switch, file restore, generated file
  → spurious rebuilds.
- Doesn't distinguish "same content, different mtime" → wastes work.
- Doesn't distinguish "different content, same mtime" → produces
  wrong output. (Yes, this happens.)

### How content-addressed wins

- `hash(inputs) → cache_key`. Hit → restore. Miss → run, cache.
- Distributed cache: hit across machines. CI runner #1 builds it,
  CI runner #2 (and every dev laptop) gets the binary for free.
- **Hermetic builds** — declare inputs explicitly; non-declared
  inputs → undefined behavior. Forces honesty about dependencies.

### Caching for Claude pipelines

Same logic applies. A PR review is a function:
`f(diff, system_prompt, model, tool_set) → review_json`.

`cache_key = sha256(diff || system_prompt || model || tool_set)`.
Hit → no API call. Miss → call, cache the response. Saves money,
saves latency, keeps results stable across re-runs of the same PR.

## GitHub Actions, internals view

GH Actions is a DAG executor with:

- **Triggers** (push, pull_request, schedule, etc.) — the event source.
- **Workflows** — top-level YAML defining jobs.
- **Jobs** — DAG nodes; `needs:` defines edges.
- **Steps** — sequential within a job.
- **Caches** — `actions/cache` with explicit `key`. Content-
  addressed if you build the key from file hashes.
- **Artifacts** — outputs persisted across jobs.
- **Concurrency groups** — global locks for "only one deploy at a
  time" semantics.

### Common DX failures

1. **Cache key uses branch name, not content hash.** → mostly misses.
2. **Job runs the whole test suite for every PR.** → no incremental.
3. **Secrets in workflow YAML.** → use OIDC / secret manager.
4. **No `concurrency:` group.** → two PR pushes race for the same
   resource and one wins randomly.
5. **No `timeout-minutes:`.** → a hung job blocks the queue.
6. **`continue-on-error: true` everywhere.** → green CI lies.

### Mapping to CCA-relevant scenarios

| Concept     | CI primitive              | Claude pipeline analog                                         |
| ----------- | ------------------------- | -------------------------------------------------------------- |
| DAG node    | Job                       | `claude -p` invocation                                         |
| DAG edge    | `needs:`                  | Tool-use turn → tool result                                    |
| Cache       | `actions/cache`           | Prompt cache (M03) / response cache by diff hash               |
| Artifact    | `actions/upload-artifact` | Persisted batch results (M05 L5.5)                             |
| Idempotency | `concurrency:`            | Deterministic `tool_use_id`s; idempotency keys on side-effects |
| Step budget | `timeout-minutes:`        | `--max-turns N`                                                |
| Secrets     | OIDC / KMS                | API key rotation (CS9.3 closing argument)                      |

## When to break the pipeline mental model

A pipeline assumes batch-like, terminating work. Two patterns
break that:

- **Streaming.** Continuous flow; no "end". → topology + windowing.
- **Interactive.** A user is in the loop. → request-response.

Most Claude work is **batch-shaped** (a PR, a batch job, a CLI
run) — the pipeline mental model fits.

## Key takeaways

- A pipeline is **a DAG plus a content-addressed cache**.
- Cache by **content hash**, not timestamp.
- Modern build systems (Bazel/Buck/Nix/Turborepo) all share this
  insight.
- GH Actions is a DAG executor; learn its primitives
  (`needs:`/`concurrency:`/`actions/cache`/`timeout-minutes:`).
- Same caching mental model applies to **Claude PR review** and
  **eval pipelines** — cache by content hash of inputs.
