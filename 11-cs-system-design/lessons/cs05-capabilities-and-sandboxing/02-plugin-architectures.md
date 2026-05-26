# CS5.2 — Plugin Architectures: LSP, MCP, and the Host-Server Contract

> **Companion to:** Module 03 [Lesson 3.4](../../../04-tools-and-mcp/lessons/04-mcp-foundations.md).
>
> MCP didn't appear from nowhere. It's the latest entry in a 30-year
> tradition of **plugin architectures**: stable hosts, swappable
> servers, versioned protocols. Studying its predecessors is the
> fastest way to predict where MCP is going.

---

## 1. What a plugin architecture is

Three roles:

- **Host** — the long-lived process the user interacts with (an editor,
  a browser, an LLM client).
- **Server / extension / plugin** — a short-lived process or module
  that adds capabilities to the host.
- **Protocol** — the versioned contract between them.

The host **doesn't know what the servers can do** until it asks; the
server **doesn't know which host loaded it** beyond the protocol
version. Both are loosely coupled.

This decoupling is the economic engine: each side can iterate
independently. Vendors ship servers; host vendors ship hosts; users
compose.

## 2. Five exemplars

### 2.1 LSP — Language Server Protocol (2016, Microsoft + RedHat + Codenvy)

- Host: code editor (VS Code, neovim, …).
- Server: per-language analysis (Pyright, rust-analyzer, …).
- Protocol: JSON-RPC over stdio.
- Operations: `textDocument/hover`, `textDocument/completion`, `textDocument/definition`, …

Before LSP: every editor wrote its own integration for every language
(M editors × N languages = M×N work). After LSP: M+N. This **M×N→M+N
reduction** is the canonical reason plugin architectures exist.

### 2.2 DAP — Debug Adapter Protocol

Same idea applied to debuggers. JSON-RPC, same shape. Editor talks DAP,
adapter translates to LLDB / GDB / node-inspector / pdb.

### 2.3 VS Code Extensions

Two-tier:

- **Extensions** run in a sandboxed Node process; talk to VS Code via a
  typed API.
- **Language servers** spoken via LSP over stdio from those extensions.

The host (VS Code) is _picky_ about what extensions can touch; the
**capability surface** is documented and stable.

### 2.4 Web browsers + extensions

Extensions run in a sandbox; talk to the page via a messaging
protocol; access privileged APIs (downloads, tabs, history) through
declared _permissions_ — capabilities granted at install.

### 2.5 MCP — Model Context Protocol (2024, Anthropic)

The newest entrant. Host: an LLM client (Claude Code, Claude Desktop,
others). Server: a domain-specific tool provider (GitHub, filesystem,
your internal API). Protocol: JSON-RPC over stdio or SSE.

> **The "LSP for LLMs" framing isn't marketing.** It's the actual
> design rationale. The same M×N→M+N collapse applies to LLM
> integrations.

## 3. The host-server contract — what every protocol must specify

1. **Transport.** stdio? SSE? HTTP? Pipe shape? Framing?
2. **Handshake.** How does the host announce its version + capabilities;
   how does the server announce its tools/resources?
3. **Capability negotiation.** What if the host is v2 but the server is
   v1? Graceful degradation is the only acceptable answer.
4. **Lifecycle.** When does the server start, stop, restart?
5. **Error model.** A typed envelope for failures (see CS4.2).
6. **Discovery.** How does the host list available tools/resources?
7. **Notifications / streaming.** Does the protocol support server →
   host pushes?
8. **Security model.** Where are secrets? What's sandboxed? What's
   ambient?

LSP, DAP, MCP all answer these questions explicitly. If you're ever
asked to design a plugin protocol for a new domain, work the list.

## 4. Why JSON-RPC keeps winning

For plugin protocols specifically:

- **Polyglot.** Any language with `json` and a pipe can implement it.
- **Stream-friendly.** stdio is universal; framing is trivial.
- **Async-friendly.** IDs decouple request/response; notifications are
  natural.
- **Versionable.** Capabilities blob at handshake = forward + backward
  compatibility.
- **Cheap to mock.** Tests are JSON dictionaries.

If you compare to alternatives:

- **REST**: requires an HTTP server in the plugin. Heavy. Plus per-
  endpoint URL space doesn't make sense for plugins.
- **gRPC**: codegen overhead; binary; ships with the kitchen sink.
  Great for internal services, too much for plugins.
- **Custom binary protocols**: every implementer has to write a parser.
  Slow ecosystem growth.

JSON-RPC's _boring_-ness is its feature.

## 5. Common pitfalls in designing plugin protocols

- **Underspecified capability negotiation.** "Just check the version"
  leads to incompatibility hell.
- **Mixing transport concerns into the message format.** Frames
  embedded in JSON bodies, etc.
- **Single-host coupling.** "It works in VS Code" but the protocol
  assumes VS Code's threading model.
- **No clear ownership of the registry.** Who lists plugins? Who signs
  them? Where does the user search?
- **Inadequate security model.** Plugins inherit everything the host
  can do — a recipe for supply-chain risk.

> The exam may frame MCP-server design problems this way: a candidate
> answer that ignores the security model loses, even if the rest is
> elegant.

## 6. Where MCP will likely go (predictions, not promises)

Tracking LSP's history:

- **Server registries** with signing and reputation.
- **Streaming** (resources you `subscribe` to, not just `read`).
- **Richer capability blobs**: not just "I support tools," but
  "I support tools constrained to read-only," etc.
- **Cross-host portability** as more LLM clients adopt MCP — already
  happening with Claude Desktop, Cline, others.

For an architect, the design lessons are the same regardless: small
core protocol, explicit capability negotiation, narrow security model.

## 7. Take-aways

- Plugin architectures collapse M×N integration work to M+N.
- LSP / DAP / MCP share the same skeleton: JSON-RPC, handshake,
  capabilities, narrow protocol.
- A plugin protocol must specify **8 things**: transport, handshake,
  capability negotiation, lifecycle, error model, discovery,
  notifications, security model.
- JSON-RPC keeps winning because it's polyglot, async-friendly, and
  cheap to mock.
- For your own MCP servers and tool design, treat the host-server
  contract as a _first-class_ artifact — versioned, documented,
  reviewed.
