"""Tests for example 03 — minimal MCP-style server."""

from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

srv = importlib.import_module("03_mcp_mini_server")


# --- safe_path ------------------------------------------------------------- #


def test_safe_path_allows_inside_root(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("x")
    p = srv.safe_path(tmp_path, "a.md")
    assert p.exists()


def test_safe_path_blocks_parent_traversal(tmp_path: Path) -> None:
    with pytest.raises(PermissionError):
        srv.safe_path(tmp_path, "../etc/passwd")


def test_safe_path_blocks_absolute_outside_root(tmp_path: Path) -> None:
    # On windows /etc/passwd resolves under drive; on Linux it's absolute.
    # Either way, joining with realpath should escape -> PermissionError.
    other = tmp_path.parent
    with pytest.raises(PermissionError):
        srv.safe_path(tmp_path, str(other / "neighbour.txt"))


# --- protocol -------------------------------------------------------------- #


def _initialized_server(tmp_path: Path) -> srv.MCPServer:
    (tmp_path / "intro.md").write_text("hello")
    s = srv.build_docs_server(tmp_path)
    s.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    return s


def test_initialize_marks_server_ready(tmp_path: Path) -> None:
    s = srv.build_docs_server(tmp_path)
    resp = s.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert resp["id"] == 1
    assert resp["result"]["serverInfo"]["name"] == "docs-readonly"
    assert resp["result"]["protocolVersion"]


def test_calls_before_initialize_fail(tmp_path: Path) -> None:
    s = srv.build_docs_server(tmp_path)
    resp = s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert "error" in resp
    assert resp["error"]["code"] == -32002


def test_tools_list_returns_registered_tools(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    resp = s.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = resp["result"]["tools"]
    assert len(tools) == 1
    assert tools[0]["name"] == "read_doc"
    assert tools[0]["inputSchema"]["additionalProperties"] is False


def test_unknown_method_returns_minus_32601(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    resp = s.handle({"jsonrpc": "2.0", "id": 9, "method": "nope"})
    assert resp["error"]["code"] == -32601


def test_unknown_tool_returns_envelope_invalid_input(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    resp = s.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "delete_everything", "arguments": {}},
        }
    )
    assert resp["result"]["isError"] is True
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["errorCategory"] == "invalid_input"


def test_tools_call_happy_path(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    resp = s.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "read_doc", "arguments": {"path": "intro.md"}},
        }
    )
    assert resp["result"]["isError"] is False
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["data"]["content"] == "hello"


def test_tools_call_path_escape_returns_permission_denied(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    resp = s.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "read_doc", "arguments": {"path": "../../etc/passwd"}},
        }
    )
    assert resp["result"]["isError"] is True
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["errorCategory"] == "permission_denied"


def test_tools_call_missing_path_argument_returns_invalid_input(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    resp = s.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "read_doc", "arguments": {}},
        }
    )
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["errorCategory"] == "invalid_input"


def test_tools_call_nonexistent_file_returns_not_found(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    resp = s.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "read_doc", "arguments": {"path": "missing.md"}},
        }
    )
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["errorCategory"] == "not_found"


# --- audit log ------------------------------------------------------------- #


def test_every_tools_call_is_audited(tmp_path: Path) -> None:
    s = _initialized_server(tmp_path)
    for path in ["intro.md", "missing.md", "../../etc/passwd"]:
        s.handle(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {"name": "read_doc", "arguments": {"path": path}},
            }
        )
    assert len(s.audit) == 3
    cats = [e.error_category for e in s.audit]
    assert cats == [None, "not_found", "permission_denied"]
    assert all(e.tool_name == "read_doc" for e in s.audit)


def test_register_duplicate_tool_raises(tmp_path: Path) -> None:
    s = srv.build_docs_server(tmp_path)
    with pytest.raises(ValueError):
        s.register_tool(s.tools["read_doc"], lambda a: None)
