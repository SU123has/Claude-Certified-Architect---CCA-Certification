# Module 03 — Quizzes

Two checkpoints. Take Q4 after Lesson 3.3; Q5 after Lesson 3.5.

---

## Quiz Q4 — Tool design & error envelopes (after L3.3)

Answer first, then check `Answers Q4` at the bottom.

1. Which set of verbs is the recommended convention for **side-effect-free
   reads** on tools?
   - (A) `get_*`, `list_*`, `search_*`, `compute_*`
   - (B) `read_*`, `find_*`, `do_*`
   - (C) `fetch_*` only (others are ambiguous)
   - (D) Any verb; the model figures it out

2. A tool's description is **20 words long** and says only "Searches the
   invoice DB." What is the _most_ important addition?
   - (A) JSON schema examples
   - (B) A "when to use / when NOT to use" pair
   - (C) The version number
   - (D) A description of the underlying SQL

3. You register both `search_orders` and `search_invoices` with similar
   descriptions. The model frequently picks the wrong one. Best fix?
   - (A) Lower temperature
   - (B) Add `priority: 1` to one of the tools
   - (C) Rewrite descriptions to state what each does AND what the _other_
     does; consider a single `search` with a `kind` enum
   - (D) Remove one of them

4. Which of the following is **not retryable by default**?
   - (A) `rate_limited`
   - (B) `upstream_unavailable`
   - (C) `permission_denied`
   - (D) `timeout`

5. Your tool encountered HTTP 429 from an upstream service. The envelope's
   `retryAfterSeconds` field should be set from…
   - (A) A constant (e.g., `5`).
   - (B) The `Retry-After` response header.
   - (C) Random jitter only.
   - (D) Omitted; the harness will figure it out.

6. Which field combination changes the _agent loop's_ behavior most directly?
   - (A) `message` and `context`
   - (B) `errorCategory` and `request_id`
   - (C) `isRetryable` and `retryAfterSeconds`
   - (D) `isError` only

7. A tool fails 5 times in a row with `internal_error / isRetryable: true`.
   The well-designed harness should…
   - (A) Continue retrying — the envelope said retryable.
   - (B) Stop after a bounded cap and tell the model to change strategy.
   - (C) Switch the tool to `isRetryable: false` and retry once more.
   - (D) Restart the conversation.

8. Which is **most appropriate** for `additionalProperties` at the top
   level of a tool's input schema?
   - (A) `true` (flexible)
   - (B) `false`
   - (C) Omit (Anthropic ignores it)
   - (D) Depends on the tool

9. The recommended **default** maximum number of tools per agent is…
   - (A) ≤ 4-5
   - (B) ≤ 10
   - (C) ≤ 25
   - (D) Unlimited; the model handles it

10. Which is the _strongest_ reason to split read tools from write tools
    into separate agents?
    - (A) Tokens
    - (B) Cost
    - (C) Security and auditability (least-privilege per agent)
    - (D) The model can't handle both

<details>
<summary>Answers Q4</summary>

1. **A.** `get/list/search/compute` are the canonical read verbs.
2. **B.** Scope (positive + negative) is what drives correct tool selection.
   The other items are useful but secondary.
3. **C.** Disambiguation in the description (or merging) — not knobs.
4. **C.** `permission_denied` is non-retryable by default.
5. **B.** Use the server-supplied hint when available. Falling back to a
   constant is fine; jitter alone misses upstream signals.
6. **C.** Those two flags directly steer retry behavior.
7. **B.** The harness bounds retries; pushing the model to change tack is
   safer than burning turns thrashing.
8. **B.** Closed objects keep the model honest.
9. **A.** The 4-5 rule of thumb.
10. **C.** Capability isolation is the architectural prize.

</details>

---

## Quiz Q5 — MCP foundations & custom servers (after L3.5)

1. MCP is best described as…
   - (A) Anthropic's proprietary REST API.
   - (B) A JSON-RPC 2.0 protocol over stdio/SSE, analogous to LSP for editors.
   - (C) A YAML-based config file format.
   - (D) A binary, schema-first RPC like gRPC.

2. The three MCP primitives are…
   - (A) Functions, classes, modules.
   - (B) Tools, resources, prompts.
   - (C) Inputs, outputs, errors.
   - (D) Requests, responses, notifications.

3. In Claude Code's configuration cascade, which has the **highest
   precedence**?
   - (A) Built-ins
   - (B) `~/.claude.json` (user)
   - (C) `.mcp.json` (project)
   - (D) CLI / runtime flag

4. You're standardizing the GitHub server across the whole team. The
   correct configuration layer is…
   - (A) Each user's `~/.claude.json`
   - (B) The repo's `.mcp.json`
   - (C) The CLI flag in everyone's IDE settings
   - (D) The system prompt

5. When using Claude Code, the best built-in tool to **find usages of a
   function across a large repo** is…
   - (A) `Read` each file in a loop.
   - (B) `Glob` for `**/*.ts` and read them.
   - (C) `Grep` for the function name (uses ripgrep).
   - (D) `Bash 'find -exec grep'`.

6. For modifying an existing file in place, prefer…
   - (A) `Write` (it's simpler).
   - (B) `Edit` (preserves the rest; fails loudly on mismatch).
   - (C) `Bash 'sed -i'`.
   - (D) Reading, mutating in the model, writing back.

7. Your custom read-only MCP server accepts a `path` argument. The
   minimum hardening to stop directory traversal is…
   - (A) Refuse paths containing `..`.
   - (B) `os.path.realpath(join(root, rel))` + verify it `startswith(root)`.
   - (C) Set chmod 600 on the file.
   - (D) Use `os.path.abspath`.

8. Where should the secret (API token) for your MCP server's upstream
   service come from?
   - (A) Hard-coded in the server source.
   - (B) The `.mcp.json` file.
   - (C) An environment variable read at process start.
   - (D) Passed as a `tools/call` argument.

9. A server's `tools/call` response contains `{"isError": true,
"content": [{"type":"text","text":"..."}]}`. The host (Claude Code)
   relays this back to the model. What format should the `text` field
   carry to maximize the model's ability to recover?
   - (A) Plain prose error message.
   - (B) The original Python stack trace.
   - (C) A JSON-stringified structured envelope (`errorCategory`,
     `isRetryable`, etc.).
   - (D) Just the HTTP status code.

10. The single biggest reason to start your MCP server **read-only** is…
    - (A) Performance.
    - (B) Smaller code.
    - (C) Drastically narrower threat model: no writes can be corrupted,
      duplicated, or replayed.
    - (D) Easier to test.

<details>
<summary>Answers Q5</summary>

1. **B.** "LSP for LLMs" is the standard analogy.
2. **B.** Tools, resources, prompts.
3. **D.** CLI > project > user > built-ins.
4. **B.** Team-shared rules live in the repo. Diff-reviewable.
5. **C.** Grep first; read what matched. Not the reverse.
6. **B.** `Edit` is the safer default for existing files.
7. **B.** `realpath` resolves symlinks; `startswith` defeats `..`. Both
   together. Substring-only checks for `..` are bypassable.
8. **C.** Env vars at process start. Never check secrets in.
9. **C.** Structured envelope lets the model reason about retryability,
   category, etc. Prose is OK; JSON is better.
10. **C.** Capability narrowing is the design prize — see Lesson 3.5.

</details>
