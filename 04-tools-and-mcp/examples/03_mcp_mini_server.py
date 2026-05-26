"""Example 03 — Minimal MCP-style server (Lesson 3.5).

We build an *in-process* MCP-like server: same JSON-RPC shape, same
handshake, same tools/list and tools/call methods — but talking to a
test harness instead of stdin/stdout. The point is to make the protocol
shape visible and testable without OS plumbing.

What's demonstrated:

- `initialize` → `tools/list` → `tools/call` flow.
- A *whitelist* tools registry (capability scoping).
- Path confinement against directory escape (`safe_path`).
- Error envelope reuse from example 02 — same shape on success/failure.
- An audit log of every call.

What's deliberately omitted (kept simple):

- stdio / SSE transport.
- Notifications, batching, content-length framing.
- Async / cancellation.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

# Reuse the envelope from example 02 (Lesson 3.2).
_env = importlib.import_module("02_error_envelope_and_agent_loop")
err = _env.err
ok = _env.ok


# --------------------------------------------------------------------------- #
# 1. Path confinement (Lesson 3.5 §3.3).                                       #
# --------------------------------------------------------------------------- #


def safe_path(root: str | Path, relative: str) -> Path:
    """Resolve `relative` inside `root`; raise if it escapes."""
    root_real = Path(os.path.realpath(str(root)))
    candidate = Path(os.path.realpath(str(root_real / relative)))
    try:
        candidate.relative_to(root_real)
    except ValueError as e:
        raise PermissionError(f"path escapes root: {relative!r}") from e
    return candidate


# --------------------------------------------------------------------------- #
# 2. Server.                                                                   #
# --------------------------------------------------------------------------- #


@dataclass
class AuditEntry:
    timestamp: float
    request_id: str
    method: str
    tool_name: str | None
    is_error: bool
    error_category: str | None


@dataclass
class MCPServer:
    """A minimal MCP-style server. Read-only by design."""

    name: str
    version: str = "0.1.0"
    protocol_version: str = "2024-11-05"
    tools: dict[str, dict[str, Any]] = field(default_factory=dict)
    handlers: dict[str, Callable[[dict[str, Any]], Any]] = field(default_factory=dict)
    audit: list[AuditEntry] = field(default_factory=list)
    _initialized: bool = False

    # -- registration --------------------------------------------------------#

    def register_tool(
        self,
        spec: dict[str, Any],
        handler: Callable[[dict[str, Any]], Any],
    ) -> None:
        if not spec.get("name"):
            raise ValueError("tool spec must have a name")
        if spec["name"] in self.tools:
            raise ValueError(f"tool {spec['name']!r} already registered")
        self.tools[spec["name"]] = spec
        self.handlers[spec["name"]] = handler

    # -- dispatch ------------------------------------------------------------#

    def handle(self, request: dict[str, Any]) -> dict[str, Any]:
        method = request.get("method")
        rid = request.get("id")
        if method == "initialize":
            return self._on_initialize(rid)
        if not self._initialized:
            return self._rpc_error(rid, code=-32002, msg="not initialized")
        if method == "tools/list":
            return self._on_list(rid)
        if method == "tools/call":
            return self._on_call(rid, request.get("params") or {})
        if method == "shutdown":
            self._initialized = False
            return self._rpc_result(rid, {})
        return self._rpc_error(rid, code=-32601, msg=f"method not found: {method!r}")

    # -- handlers ------------------------------------------------------------#

    def _on_initialize(self, rid: Any) -> dict[str, Any]:
        self._initialized = True
        return self._rpc_result(
            rid,
            {
                "protocolVersion": self.protocol_version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": self.name, "version": self.version},
            },
        )

    def _on_list(self, rid: Any) -> dict[str, Any]:
        return self._rpc_result(rid, {"tools": list(self.tools.values())})

    def _on_call(self, rid: Any, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name", "")
        args = params.get("arguments") or {}
        request_id = str(uuid.uuid4())

        handler = self.handlers.get(name)
        if handler is None:
            envelope = err(
                "invalid_input",
                f"unknown tool {name!r}",
                request_id=request_id,
            )
            self._log(request_id, "tools/call", name, envelope)
            return self._rpc_tool_result(rid, envelope)

        try:
            data = handler(args)
            envelope = ok(data)
        except PermissionError as e:
            envelope = err("permission_denied", str(e), request_id=request_id)
        except FileNotFoundError as e:
            envelope = err("not_found", str(e), request_id=request_id)
        except ValueError as e:
            envelope = err("invalid_input", str(e), request_id=request_id)
        except Exception as e:  # noqa: BLE001
            envelope = err("internal_error", repr(e), request_id=request_id)

        self._log(request_id, "tools/call", name, envelope)
        return self._rpc_tool_result(rid, envelope)

    # -- helpers -------------------------------------------------------------#

    def _log(
        self,
        request_id: str,
        method: str,
        tool_name: str | None,
        envelope: dict[str, Any],
    ) -> None:
        self.audit.append(
            AuditEntry(
                timestamp=time.time(),
                request_id=request_id,
                method=method,
                tool_name=tool_name,
                is_error=bool(envelope.get("isError")),
                error_category=envelope.get("errorCategory"),
            )
        )

    @staticmethod
    def _rpc_result(rid: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    @staticmethod
    def _rpc_error(rid: Any, *, code: int, msg: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}

    @staticmethod
    def _rpc_tool_result(rid: Any, envelope: dict[str, Any]) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "isError": bool(envelope.get("isError")),
                "content": [{"type": "text", "text": json.dumps(envelope)}],
            },
        }


# --------------------------------------------------------------------------- #
# 3. Demo: a tiny "docs reader" server with one tool.                          #
# --------------------------------------------------------------------------- #


def build_docs_server(root: str | Path) -> MCPServer:
    root_path = Path(os.path.realpath(str(root)))
    server = MCPServer(name="docs-readonly")

    def read_doc(args: dict[str, Any]) -> dict[str, Any]:
        rel = args.get("path")
        if not isinstance(rel, str) or not rel:
            raise ValueError("missing 'path' argument")
        p = safe_path(root_path, rel)
        if not p.exists():
            raise FileNotFoundError(f"{rel!r} not found")
        return {"path": rel, "content": p.read_text(encoding="utf-8")}

    server.register_tool(
        spec={
            "name": "read_doc",
            "description": (
                "Read a markdown document from the docs/ directory by relative "
                "path. Use this for reading reference docs. Do NOT use to "
                "read files outside docs/."
            ),
            "inputSchema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path inside docs/, e.g. 'guides/intro.md'.",
                        "maxLength": 200,
                    }
                },
                "required": ["path"],
            },
        },
        handler=read_doc,
    )
    return server


def main() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "intro.md").write_text("# Intro\nHello, MCP.\n")
        server = build_docs_server(td)

        for req in [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "read_doc", "arguments": {"path": "intro.md"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "read_doc", "arguments": {"path": "../../etc/passwd"}},
            },
        ]:
            print(json.dumps(server.handle(req), indent=2))


if __name__ == "__main__":
    main()
