"""
The canonical six built-in tools — Read / Write / Edit / Bash / Grep / Glob —
plus a dispatcher (`HANDLERS`) that:

1. Wires each tool to the `VirtualFS` (no host I/O in tests).
2. Refuses `Bash("cat …")`, `Bash("grep …")`, `Bash("ls …")`, etc. with a
   structured `{"error": "wrong_tool"}` payload — the canonical scenario-4
   anti-pattern fix.
3. Refuses `Write` on an existing file unless `acknowledge_replace=True`.
4. Restricts Bash to a small whitelist (`pytest`, `python -m`, `git status`,
   `npm test`).

Tool descriptions are deliberately >=80 chars and concrete; the exam tests
"tool description best practices" as a D2 skill.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from filesystem import VirtualFS


# --------------------------------------------------------------------------- #
# Anthropic-style tool schemas                                                #
# --------------------------------------------------------------------------- #


READ_TOOL: dict[str, Any] = {
    "name": "Read",
    "description": (
        "Read the entire UTF-8 text content of one file from the project. "
        "Always prefer this over Bash('cat …'). Returns the file body as a "
        "string plus byte size; returns a structured not_found error if the "
        "path does not exist. Use this before Edit to inspect current state."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Project-relative path."},
        },
        "required": ["path"],
        "additionalProperties": False,
    },
}


WRITE_TOOL: dict[str, Any] = {
    "name": "Write",
    "description": (
        "Replace a file's ENTIRE contents. If the file already exists you must "
        "pass acknowledge_replace=True to confirm you have read it first and "
        "intend to drop everything not in your new content. For targeted "
        "in-place changes to existing files, prefer the Edit tool instead."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
            "acknowledge_replace": {"type": "boolean"},
        },
        "required": ["path", "content"],
        "additionalProperties": False,
    },
}


EDIT_TOOL: dict[str, Any] = {
    "name": "Edit",
    "description": (
        "Substitute one exact occurrence of old_str with new_str in an existing "
        "file. old_str must appear EXACTLY ONCE; zero matches returns "
        "old_string_not_found and multiple returns old_string_ambiguous. Use "
        "this for targeted edits — it preserves all unrelated bytes verbatim."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "old_str": {"type": "string"},
            "new_str": {"type": "string"},
        },
        "required": ["path", "old_str", "new_str"],
        "additionalProperties": False,
    },
}


BASH_TOOL: dict[str, Any] = {
    "name": "Bash",
    "description": (
        "Run a process from a small whitelist (pytest, python -m, npm test, "
        "git status). NEVER use Bash to read/write/search files — there are "
        "dedicated Read/Write/Edit/Grep/Glob tools that are safer and cheaper. "
        "Bash invocations starting with cat, grep, ls, find are auto-rejected."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "command": {"type": "string"},
        },
        "required": ["command"],
        "additionalProperties": False,
    },
}


GREP_TOOL: dict[str, Any] = {
    "name": "Grep",
    "description": (
        "Regex-search file contents across the project. Returns a list of "
        "hits as {path, line, text}. Pass optional path_glob to scope. Always "
        "prefer this over Bash('grep …') — it is sandboxed and structured."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "pattern": {"type": "string"},
            "path_glob": {"type": "string"},
        },
        "required": ["pattern"],
        "additionalProperties": False,
    },
}


GLOB_TOOL: dict[str, Any] = {
    "name": "Glob",
    "description": (
        "Filename pattern search. Returns project-relative paths matching the "
        "given fnmatch pattern (e.g. 'src/**/*.py'). Always prefer this over "
        "Bash('find …') or Bash('ls …') — it is deterministic and structured."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "pattern": {"type": "string"},
        },
        "required": ["pattern"],
        "additionalProperties": False,
    },
}


ALL_TOOLS: tuple[dict[str, Any], ...] = (
    READ_TOOL,
    WRITE_TOOL,
    EDIT_TOOL,
    BASH_TOOL,
    GREP_TOOL,
    GLOB_TOOL,
)


# --------------------------------------------------------------------------- #
# Subagent tool slices                                                        #
# --------------------------------------------------------------------------- #


SEARCH_TOOLS = (GREP_TOOL, GLOB_TOOL, READ_TOOL)
EDIT_TOOLS = (READ_TOOL, EDIT_TOOL, WRITE_TOOL)
EXEC_TOOLS = (BASH_TOOL,)

MAX_TOOLS_PER_AGENT = 5

assert len(SEARCH_TOOLS) <= MAX_TOOLS_PER_AGENT
assert len(EDIT_TOOLS) <= MAX_TOOLS_PER_AGENT
assert len(EXEC_TOOLS) <= MAX_TOOLS_PER_AGENT


# --------------------------------------------------------------------------- #
# Dispatcher                                                                  #
# --------------------------------------------------------------------------- #


@dataclass
class ToolContext:
    fs: VirtualFS
    bash_whitelist: tuple[str, ...] = (
        "pytest",
        "python -m",
        "npm test",
        "git status",
    )
    file_op_bash_prefixes: tuple[str, ...] = (
        "cat",
        "grep",
        "ls",
        "find",
        "head",
        "tail",
        "sed",
        "awk",
    )


def _ensure(payload: Mapping[str, Any], key: str) -> tuple[Any, dict | None]:
    if key not in payload:
        return None, {"error": "missing_field", "field": key}
    return payload[key], None


def handle_read(ctx: ToolContext, payload: Mapping[str, Any]) -> dict[str, Any]:
    path, err = _ensure(payload, "path")
    if err:
        return err
    content = ctx.fs.read(path)
    if content is None:
        return {"error": "not_found", "path": path}
    return {"path": path, "content": content, "bytes": len(content.encode("utf-8"))}


def handle_write(ctx: ToolContext, payload: Mapping[str, Any]) -> dict[str, Any]:
    path, err = _ensure(payload, "path")
    if err:
        return err
    content, err = _ensure(payload, "content")
    if err:
        return err
    ack = bool(payload.get("acknowledge_replace", False))
    if ctx.fs.exists(path) and not ack:
        return {
            "error": "write_would_truncate",
            "path": path,
            "hint": "Set acknowledge_replace=True, or use Edit for targeted changes.",
        }
    ctx.fs.write(path, content)
    return {"path": path, "bytes_written": len(content.encode("utf-8"))}


def handle_edit(ctx: ToolContext, payload: Mapping[str, Any]) -> dict[str, Any]:
    path, err = _ensure(payload, "path")
    if err:
        return err
    old, err = _ensure(payload, "old_str")
    if err:
        return err
    new, err = _ensure(payload, "new_str")
    if err:
        return err
    ok, reason = ctx.fs.edit(path, old, new)
    if not ok:
        return {"error": reason, "path": path}
    return {"path": path, "applied": True}


def handle_bash(ctx: ToolContext, payload: Mapping[str, Any]) -> dict[str, Any]:
    command, err = _ensure(payload, "command")
    if err:
        return err
    if not isinstance(command, str) or not command.strip():
        return {"error": "empty_command"}
    head = command.strip().split()[0]
    if head in ctx.file_op_bash_prefixes:
        suggest = {
            "cat": "Read",
            "grep": "Grep",
            "ls": "Glob",
            "find": "Glob",
            "head": "Read",
            "tail": "Read",
            "sed": "Edit",
            "awk": "Grep",
        }[head]
        return {
            "error": "wrong_tool",
            "command": command,
            "suggest": suggest,
            "hint": (
                f"Bash('{head} …') is the canonical scenario-4 anti-pattern. "
                f"Use the dedicated {suggest} tool instead."
            ),
        }
    if not any(command.startswith(allowed) for allowed in ctx.bash_whitelist):
        return {
            "error": "command_not_allowed",
            "command": command,
            "allowed_prefixes": list(ctx.bash_whitelist),
        }
    # Sandbox: pretend it ran successfully — tests assert on routing, not on
    # subprocess behaviour.
    return {"command": command, "exit_code": 0, "stdout": "", "stderr": ""}


def handle_grep(ctx: ToolContext, payload: Mapping[str, Any]) -> dict[str, Any]:
    pattern, err = _ensure(payload, "pattern")
    if err:
        return err
    path_glob = payload.get("path_glob")
    hits = ctx.fs.grep(pattern, path_glob if isinstance(path_glob, str) else None)
    return {"pattern": pattern, "hits": hits, "count": len(hits)}


def handle_glob(ctx: ToolContext, payload: Mapping[str, Any]) -> dict[str, Any]:
    pattern, err = _ensure(payload, "pattern")
    if err:
        return err
    paths = ctx.fs.glob(pattern)
    return {"pattern": pattern, "paths": paths, "count": len(paths)}


HANDLERS: Mapping[str, Callable[[ToolContext, Mapping[str, Any]], dict[str, Any]]] = {
    "Read": handle_read,
    "Write": handle_write,
    "Edit": handle_edit,
    "Bash": handle_bash,
    "Grep": handle_grep,
    "Glob": handle_glob,
}
