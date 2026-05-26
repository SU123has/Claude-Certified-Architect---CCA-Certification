# CS5.3 — Sandboxing: How to Confine Untrusted Code

> **Companion to:** Module 03 [Lesson 3.5](../../../04-tools-and-mcp/lessons/05-building-a-read-only-mcp-server.md).
>
> An MCP server, a built-in `Bash` tool, even a `read_doc(path)` call —
> all of these execute _capabilities the model exercises_. Confining
> them is the same engineering problem operating systems and browsers
> have solved (and re-solved) for decades. This is the speed-tour.

---

## 1. Layers of confinement

From cheapest/weakest to most expensive/strongest:

| Layer                                                       | Confines                          | Defeats                       |
| ----------------------------------------------------------- | --------------------------------- | ----------------------------- |
| In-process input validation                                 | obvious bad input                 | bugs in your code             |
| Path / scope confinement                                    | filesystem escape                 | crash bugs, race conditions   |
| `chroot` / `pivot_root`                                     | filesystem to a subtree           | non-fs syscalls; ptrace; suid |
| Linux namespaces (containers)                               | pid / net / fs / user             | kernel bugs; misconfig        |
| `seccomp-bpf`                                               | which syscalls are allowed        | needs careful curation        |
| OS sandboxes (Capsicum, Win32 AppContainer, macOS sandboxd) | broad capability narrowing        | OS-specific                   |
| Hypervisor VMs                                              | almost everything                 | VM escape (rare)              |
| MicroVMs (Firecracker)                                      | almost everything, faster boot    | VM escape (rare)              |
| WebAssembly                                                 | memory + syscalls (via WASI caps) | very small attack surface     |

You combine layers: a Lambda runs in a microVM that runs a container
that runs your code under seccomp. **Defense in depth.**

## 2. Path confinement — the bread-and-butter trick

Almost every "read a file by name" tool needs this. We saw it in
Lesson 3.5:

```python
ROOT = Path(os.path.realpath(KB_ROOT))

def safe_path(rel: str) -> Path:
    p = Path(os.path.realpath(ROOT / rel))
    p.relative_to(ROOT)  # raises ValueError on escape
    return p
```

What can defeat a naive `..` substring check:

- `..` in URL-encoded form (`%2e%2e`).
- Symlinks pointing outside the root (`docs/sneaky → /etc`).
- Windows-specific tricks (`C:..\..\windows`, `\\server\share`).
- TOCTOU: you `realpath`ed, then between check and use, the symlink
  changed.

The fixes:

- **`realpath`** resolves all symlinks recursively → defeats symlink
  tricks.
- **`relative_to`** (or `startswith(root + sep)`) → defeats traversal.
- **Open by fd, then operate on fd** (POSIX `O_NOFOLLOW`, `openat`) →
  defeats TOCTOU.

Combined, you have ~95% of practical filesystem confinement for
trivially small code. Don't reinvent.

## 3. `chroot` and namespaces

- **`chroot`** changes a process's root directory. Old; defeated by
  root-with-`mount` powers; defeated by being able to call `chroot`
  again. Not security-sufficient alone.
- **Linux namespaces** isolate `pid`, `net`, `mount`, `uts`, `ipc`,
  `user`. Containers (Docker, Podman) compose these.
- **`user namespaces`** map UID 0 inside to an unprivileged UID outside —
  the foundation of "rootless containers."

For an MCP server, you rarely need to drop into namespaces yourself. If
you're running the server inside a container the host platform manages,
you inherit much of this for free.

## 4. `seccomp-bpf`: which syscalls?

Linux's most powerful confinement primitive. You install a BPF program
that decides for each syscall whether to allow, deny, or kill the
process. Used by:

- Docker (default seccomp profile blocks ~50 syscalls).
- Chrome's renderer (extreme profile).
- Firefox's content processes.
- Node.js workers under restricted runtimes.

You can imagine an MCP server that wraps `Bash` and uses seccomp to
forbid `execve` of `rm`. Mostly overkill, but it's the right tool when
you absolutely cannot trust the code being run.

## 5. Browser sandboxes — the gold standard

Browsers run untrusted JS from arbitrary websites, untrusted images,
untrusted PDFs. Their architecture:

- **Renderer process** per site (lowest privilege; only sees a small
  IPC).
- **Network process** (handles cookies, TLS).
- **GPU process** (handles GPU drivers' dangerous attack surface).
- **Plug-in processes** (sandboxed per plug-in).
- **Browser process** (the trusted core, smallest possible).

The architectural principle: _the trusted component is small; everything
else is in a sandbox with the least privilege necessary._ That's the
same principle behind a read-only MCP server: the server holds the
capability narrowly; the host orchestrates; the model lives in the
least-privileged zone of all.

## 6. WebAssembly + WASI

WebAssembly is _deny-by-default_: a Wasm module cannot do anything that
isn't explicitly imported by the host. There's no syscall surface at
all by default — only imports.

WASI (WebAssembly System Interface) adds **capability-based** file and
network APIs: a Wasm module can only access files via handles the host
hands it. This is _exactly_ the capability model from CS5.1 enforced by
a VM.

For LLM-tool authors, Wasm is a tempting future for "run model-emitted
code safely." Today it's used by tools like Deno, Cloudflare Workers,
and the [WasmEdge](https://wasmedge.org/) project. Worth tracking.

## 7. Practical confinement recipe for an MCP server

The pragmatic stack for "a server that exposes some narrow capability":

1. **Process-level**: run as an unprivileged user; not root.
2. **Filesystem**: `safe_path` for everything; never accept absolute paths.
3. **Network**: deny outbound except to the specific upstream API host
   (firewall rule or runtime allowlist).
4. **Secrets**: in env; rotated; logged-redacted.
5. **Time / resource limits**: cap CPU, memory, wall-clock per call.
6. **Audit log** for every call.
7. **If running custom user code** (e.g., Python plugins): consider
   `pyodide` (Wasm) or a microVM (Firecracker).

You can ship 1–6 in a hundred lines of Python. 7 is "we're a platform
now" territory.

## 8. Anti-patterns

- **Substring blacklists** for path components. Always bypassable.
- **"We control all callers"** as a security argument. Today maybe; in
  18 months your tool is in someone else's pipeline.
- **`Bash` tool with no filter** as a permanent solution. Treat it as a
  developer-only emergency power; replace with vetted-command MCP server.
- **Trusting the model's path/command argument** without server-side
  validation. The model is creative; the server is the boundary.
- **"Defense in depth" used as an excuse for missing primary defense.**
  Each layer should be load-bearing on its own.

## 9. Take-aways

- Confinement is **layered**: validation → scope → OS sandbox → VM.
- For file-path tools, **`realpath` + `relative_to`** is the practical
  90% solution; use `openat` to seal TOCTOU.
- **Browser sandbox architecture** (small trusted core, many small
  privileged-as-needed satellites) is the reference design for any
  multi-capability system — including LLM hosts.
- **Wasm + capabilities** is the likely future for running model-emitted
  code safely.
- Build for **least privilege at registration**, not "every call asks a
  policy engine."
