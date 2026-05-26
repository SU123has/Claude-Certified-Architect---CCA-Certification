# CS4.1 — REST vs RPC vs GraphQL (and why MCP chose JSON-RPC)

> **Companion to:** Module 03 [Lesson 3.4](../../../04-tools-and-mcp/lessons/04-mcp-foundations.md).
>
> Three integration styles dominate the industry. Each makes a different
> trade-off. Once you understand the trade-offs, MCP's choice of
> **JSON-RPC** is obvious.

---

## 1. The three styles in one line each

- **REST** — _resources are nouns_. You CRUD them via standard HTTP verbs.
- **RPC** — _operations are verbs_. You call functions; the transport is
  incidental.
- **GraphQL** — _the client describes the shape of the data it wants_; one
  endpoint, one query language.

## 2. Side-by-side: "get a user's open invoices"

| Style   | Shape                                                           |
| ------- | --------------------------------------------------------------- |
| REST    | `GET /users/{id}/invoices?status=open`                          |
| RPC     | `getOpenInvoices(user_id)` → returns the list                   |
| GraphQL | `query { user(id:"u1") { invoices(status:OPEN){ id total } } }` |

## 3. Trade-offs that actually matter

| Axis                               | REST              | RPC                | GraphQL                |
| ---------------------------------- | ----------------- | ------------------ | ---------------------- |
| **Mental model**                   | resources         | functions          | query the schema       |
| **Caching by URL**                 | great             | hard               | hard                   |
| **Discoverability**                | links / OpenAPI   | IDL / docs         | schema + introspection |
| **N+1 / over-fetch**               | common            | rare (call shape)  | solved (client picks)  |
| **Versioning**                     | URL or headers    | per-method         | additive schema        |
| **Streaming / bidi**               | SSE / awkward     | natural (gRPC)     | subscriptions          |
| **Tooling for "many small calls"** | medium            | excellent          | medium                 |
| **Schema strictness**              | loose (JSON+docs) | strict (proto/IDL) | strict (SDL)           |

## 4. When each shines

- **REST**: public, cacheable APIs over HTTP; document-oriented data;
  long-lived stable contracts.
- **RPC** (JSON-RPC, gRPC): internal service-to-service calls; many short
  ops; strong IDLs; bidi streaming.
- **GraphQL**: client-driven UIs that mix many entities per screen;
  product teams iterating on data needs without API revs.

## 5. Why MCP is JSON-RPC

Look at what MCP needs:

- **Many small operations** (`tools/list`, `tools/call`, `resources/read`).
  → favors RPC over REST.
- **Local transports** (stdio) where there is no URL space to cache against.
  → REST's superpower (HTTP caching) doesn't apply.
- **Plugins from many vendors** with **no shared deployment**.
  → wants a _lightweight_ schema, not a Protobuf compile step.
- **Tiny servers** running on the user's laptop.
  → can't justify gRPC's HTTP/2 + codegen overhead.
- **Versioned, capability-negotiated handshake**.
  → JSON-RPC `initialize` + `capabilities` blob is exactly this.

JSON-RPC is the _minimum viable RPC_: a request envelope, a response
envelope, IDs, notifications. Nothing more. It's the right tool for an
ecosystem where many small servers must come and go without ceremony.

> The LSP precedent matters here: LSP picked JSON-RPC in 2016 for the
> same reasons (many editors × many languages × must run locally). MCP
> rhymes with LSP by design.

## 6. What about gRPC?

gRPC is a stronger RPC: strict schemas (Protobuf), HTTP/2 streaming,
codegen. Great for internal services where you control both ends and
where you can afford the build pipeline.

The cost gRPC imposes — `proto` files, `protoc`, generated client/server
stubs, binary framing — is too much friction for a plugin protocol.
JSON-RPC's "any HTTP-capable language can produce a JSON line" lowers
the bar to ~5 lines of code.

## 7. A common architect question

> _"My team's microservices use REST. Should I expose them to Claude
> through individual REST endpoints or by writing a small MCP server in
> front?"_

Almost always the MCP server. Reasons:

- The model wants _operations_ (verbs), not resources. Even REST APIs
  often need a custom view per call.
- One MCP server consolidates auth, audit, redaction, and rate limiting.
- The MCP server is your **anti-corruption layer**: when your REST
  shape changes, the MCP tool descriptions are the stable contract the
  model sees.

This is the **adapter pattern** at the protocol level.

## 8. Take-aways

- REST = resources; RPC = operations; GraphQL = client-shaped queries.
- For _plugin ecosystems_ where local processes ship to many hosts:
  **JSON-RPC** wins on simplicity and time-to-first-call.
- MCP is JSON-RPC over stdio/SSE, exactly like LSP — by deliberate
  precedent.
- For team REST services exposed to Claude, an MCP server is your
  adapter / anti-corruption layer.
