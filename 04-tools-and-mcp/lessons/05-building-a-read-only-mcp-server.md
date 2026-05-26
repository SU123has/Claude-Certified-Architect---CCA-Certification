# Lesson 3.5 — Building a (Read-Only) Custom MCP Server

> **Time:** ~35 min · **Covers:** sub-lesson 3.8.
>
> You've used built-in tools and third-party servers. Now you build your
> own. We'll do this as a **read-only** server because almost every
> production MCP server should start that way: the security boundary is
> dramatically cleaner when there's nothing to corrupt.

---

## 1. When to write a custom MCP server

Build one when:

- You have an **internal API** (Jira-but-not-Jira, a metrics service,
  a private knowledge base) that the model should reach.
- Sharing the implementation across **multiple hosts** (Claude Code,
  Claude Desktop, other MCP-compatible agents) is valuable.
- You need **stronger policy** (auth, audit, redaction) than what
  in-API tools provide.

Don't build one when:

- A built-in tool plus a hook would suffice.
- The tool is single-use & lives entirely inside one agent (then just
  inline it in your application code).

---

## 2. Minimum viable MCP server — the shape

In any language. Conceptually:

```
[host launches process]
   │
   ▼
[your server, stdio loop]
   │
   ├── on `initialize` → return your capabilities (version, name)
   ├── on `tools/list` → return your tool definitions
   ├── on `tools/call(name, arguments)` → execute, return envelope
   ├── on `resources/list` & `resources/read` (optional)
   └── on shutdown → flush logs, exit
```

You can use the official `@modelcontextprotocol/sdk` (TypeScript) or
`mcp` Python SDK. We'll write the _protocol-level_ shape ourselves so
the moving parts are visible.

### 2.1 Python sketch

```python
import sys, json, uuid

def respond(id_, *, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": id_}
    if error is not None:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()

def main():
    for line in sys.stdin:
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        handle(req)

def handle(req):
    method = req.get("method")
    if method == "initialize":
        respond(req["id"], result={
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "kb-readonly", "version": "0.1.0"}
        })
    elif method == "tools/list":
        respond(req["id"], result={"tools": TOOL_DEFS})
    elif method == "tools/call":
        run_tool(req)
    elif method == "shutdown":
        respond(req["id"], result={})
        sys.exit(0)
    else:
        respond(req["id"], error={"code": -32601, "message": "method not found"})
```

A real server adds: notifications, batching, content-length framing
(if not using stdio line mode), TLS for remote, and an SDK. The
_conceptual_ shape is the above.

---

## 3. Capability-based security in the server

Your server **chooses** what it advertises. Two design rules:

### 3.1 Whitelist, don't blacklist

Don't ship "tools to do anything in the KB, with a flag to disable
write." Ship a server that only knows how to read. If write is needed
later, a _separate_ server (loaded only in privileged sessions) does it.

### 3.2 Scope the surface

If the KB has 12 endpoints (search, get, list, etc.), expose only the
3–5 you've vetted. Adding `delete` later requires _deliberate_ config
change visible in the repo's `.mcp.json`. Diff-reviewable security.

### 3.3 Path / tenant confinement

If your server can read files, **never** accept absolute paths from
the model. Confine inputs to a configured root:

```python
import os
ROOT = os.path.realpath(os.environ["KB_ROOT"])

def safe_path(rel):
    p = os.path.realpath(os.path.join(ROOT, rel))
    if not p.startswith(ROOT + os.sep):
        raise ValueError("path escapes root")
    return p
```

`os.path.realpath` resolves symlinks; the `startswith` check stops `..`
traversal. **Both** are needed; either alone is bypassable.

> **CS adjacency — sandboxing.** This is the same trick used by chroot,
> Docker volume mounts, and browser fs APIs. See
> [`../11-cs-system-design/lessons/cs05-capabilities-and-sandboxing/03-sandboxing.md`](../../11-cs-system-design/lessons/cs05-capabilities-and-sandboxing/03-sandboxing.md).

---

## 4. Authentication & secrets

- Read secrets from **environment variables** at process start.
- **Never log secrets.** Add a scrub function to your logger.
- For remote MCP servers, prefer **mutual TLS** or short-lived OAuth
  tokens over static API keys.
- Rotate. Audit. The exam loves "rotation policy" as a correct answer.

---

## 5. Error envelope (recap, but server-side)

The same `errorCategory` / `isRetryable` envelope from Lesson 3.2 applies
verbatim. Pseudocode:

```python
def run_tool(req):
    name = req["params"]["name"]
    args = req["params"]["arguments"] or {}
    impl = TOOLS.get(name)
    if not impl:
        return respond(req["id"], result={
            "isError": True, "content":[{"type":"text",
                "text": json.dumps({"errorCategory":"invalid_input",
                                    "isRetryable": False,
                                    "message": f"Unknown tool {name!r}"})}]})
    try:
        out = impl(args)
        return respond(req["id"], result={
            "isError": False, "content":[{"type":"text","text": out}]})
    except RateLimited as e:
        return respond(req["id"], result=_err("rate_limited", str(e), True, e.retry_after))
    # ... etc.
```

`tools/call`'s result has `isError` and a `content` array of blocks
(usually `{"type":"text","text":"..."}`). The structured envelope is
typically JSON-stringified into the text block (one widely-used
convention).

---

## 6. Idempotency & side effects (preview)

We said _read-only_ server, but if you ever add a write tool:

- Accept an `idempotency_key` field; deduplicate server-side.
- Persist `(key → outcome)` for ≥ 24h.
- Return the original outcome on duplicate — same `isError`,
  same `request_id`.

This is Stripe-style idempotency, Module 02 L2.4 again.

---

## 7. Observability

Three logs you want from day one:

1. **Audit log.** Every `tools/call` with (timestamp, tool name, caller
   identity, args-hash, result-status, request_id). _Never_ the args
   themselves if they may contain PII.
2. **Metrics.** Counter per tool: success / each `errorCategory` /
   latency histogram.
3. **Traces.** If you're already in OTel-land, propagate trace context
   from the host (Claude Code can forward via env var).

In the FedRAMP / SOC2 / privacy world these aren't optional; they're
the audit evidence.

---

## 8. Testing your server

You can test _protocol_ and _tools_ separately:

- **Protocol tests.** Send hand-crafted JSON-RPC over stdio; assert
  responses. Fast, hermetic.
- **Tool tests.** Call the underlying handler with constructed args;
  assert the envelope.

For the curriculum we'll build a tiny in-process MCP-style harness
(no real stdio) in
[`examples/03_mcp_mini_server.py`](../examples/03_mcp_mini_server.py). It demonstrates the _shape_
without the OS plumbing.

---

## 9. Packaging & distribution

When your server stabilizes:

- Publish as a self-contained binary or as `npx`/`pipx`-installable.
- Pin a version in `.mcp.json` (`"args": ["server@1.2.3"]`).
- Tag releases; ship a `CHANGELOG.md`.
- Document **scope**, **capabilities**, **required env vars**, **threat
  model**.

This is just good plugin hygiene. Adopters depend on those guarantees.

---

## 10. Mini-exercise

Design (don't implement) an MCP server for your team's internal "Wiki":

1. List 3–5 read-only tools you'd expose. Write their names and
   one-line descriptions.
2. Specify the env var(s) for auth.
3. State the scoping rule (which wiki spaces are readable; never the
   whole instance).
4. Define the `errorCategory` enum your server returns (with `default
isRetryable` for each).
5. List two hooks the _host_ should add for safety.

Reference answers in [`../exercises/README.md`](../exercises/README.md#e35).

---

## 11. Copilot drill

> _"Critique this MCP server design as a CCA reviewer. Look for:
> capability over-reach, missing path confinement, mishandling of
> secrets, missing audit log, missing idempotency, mixed read/write
> exposure. Then refactor. [paste your sketch]"_

Compare Copilot's critique to §3-§7 above. Add any new failure modes
to your [`notes-from-me.md`](../notes-from-me.md).

---

## 12. Key takeaways

- An MCP server is a JSON-RPC process the host launches; talks
  `initialize`, `tools/list`, `tools/call`, `shutdown`.
- **Whitelist** tools; start **read-only**; **scope paths**; never
  trust the model's absolute paths.
- Secrets via env; never in config; rotate.
- Reuse the **error envelope** from Lesson 3.2.
- **Audit-log** every call; metrics + traces from day one.
- Version your server; document scope and threat model.

That's it for Module 03 lessons. **Take Quiz Q4** before the examples
and **Quiz Q5** after.
