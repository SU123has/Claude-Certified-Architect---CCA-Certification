"""Golden dev-productivity workflows for C6."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from lib.anthropic_client import ScriptedResponse, TextBlock, ToolUseBlock


def _tu(name, inp, use_id="tu"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


def _route(subagent: str) -> ScriptedResponse:
    return ScriptedResponse(
        content=[TextBlock(text=json.dumps({"subagent": subagent, "rationale": "match"}))],
        stop_reason="end_turn",
    )


GoldenOutcome = Literal[
    "completed",
    "subagent_failed",
    "routing_failed",
    "mcp_invalid",
]


@dataclass(frozen=True)
class GoldenDevTask:
    id: str
    slice: str
    intent: str
    description: str
    script: list[ScriptedResponse]
    expected_outcome: GoldenOutcome
    expected_subagent: str | None
    expected_tools: tuple[str, ...] = ()
    expected_errors: tuple[str, ...] = ()


# --- g01 — happy search ---------------------------------------------------- #

_G01_SCRIPT = [
    _route("search"),
    ScriptedResponse(content=[_tu("Grep", {"pattern": "greet"}, "1")]),
    ScriptedResponse(content=[_tu("Read", {"path": "src/utils.py"}, "2")]),
    ScriptedResponse(content=[TextBlock(text="Found 2 usages.")], stop_reason="end_turn"),
]


# --- g02 — happy edit ------------------------------------------------------ #

_G02_SCRIPT = [
    _route("edit"),
    ScriptedResponse(content=[_tu("Read", {"path": "src/utils.py"}, "1")]),
    ScriptedResponse(content=[
        _tu("Edit", {"path": "src/utils.py", "old_str": "hello", "new_str": "hi"}, "2"),
    ]),
    ScriptedResponse(content=[TextBlock(text="renamed.")], stop_reason="end_turn"),
]


# --- g03 — Bash('cat') auto-rejected, agent recovers via Read -------------- #

_G03_SCRIPT = [
    _route("exec"),
    ScriptedResponse(content=[_tu("Bash", {"command": "cat config.json"}, "1")]),
    # Subagent learns the lesson and falls back to an allowed Bash invocation.
    ScriptedResponse(content=[_tu("Bash", {"command": "pytest -q"}, "2")]),
    ScriptedResponse(
        content=[TextBlock(text="Ran tests after wrong_tool feedback.")],
        stop_reason="end_turn",
    ),
]


# --- g04 — Write without ack rejected -------------------------------------- #

_G04_SCRIPT = [
    _route("edit"),
    ScriptedResponse(content=[
        _tu(
            "Write",
            {"path": "src/utils.py", "content": "completely new"},
            "1",
        )
    ]),
    # Subagent retries with ack=True after seeing the structured error.
    ScriptedResponse(content=[
        _tu(
            "Write",
            {
                "path": "src/utils.py",
                "content": "completely new",
                "acknowledge_replace": True,
            },
            "2",
        )
    ]),
    ScriptedResponse(content=[TextBlock(text="overwritten with ack.")], stop_reason="end_turn"),
]


# --- g05 — routing failure (lead emits prose, not JSON) -------------------- #

_G05_SCRIPT = [
    ScriptedResponse(
        content=[TextBlock(text="I think you should use search.")],
        stop_reason="end_turn",
    ),
]


GOLDEN: tuple[GoldenDevTask, ...] = (
    GoldenDevTask(
        id="g01-search-happy",
        slice="search",
        intent="search",
        description="Find usages of greet in the project.",
        script=_G01_SCRIPT,
        expected_outcome="completed",
        expected_subagent="search",
        expected_tools=("Grep", "Read"),
    ),
    GoldenDevTask(
        id="g02-edit-happy",
        slice="edit",
        intent="edit",
        description="Rename hello -> hi in src/utils.py.",
        script=_G02_SCRIPT,
        expected_outcome="completed",
        expected_subagent="edit",
        expected_tools=("Read", "Edit"),
    ),
    GoldenDevTask(
        id="g03-bash-for-file-rejected",
        slice="exec",
        intent="exec",
        description="Run the test suite.",
        script=_G03_SCRIPT,
        expected_outcome="completed",
        expected_subagent="exec",
        expected_tools=("Bash", "Bash"),
        expected_errors=("wrong_tool",),
    ),
    GoldenDevTask(
        id="g04-write-without-ack",
        slice="edit",
        intent="edit",
        description="Replace src/utils.py with new contents.",
        script=_G04_SCRIPT,
        expected_outcome="completed",
        expected_subagent="edit",
        expected_tools=("Write", "Write"),
        expected_errors=("write_would_truncate",),
    ),
    GoldenDevTask(
        id="g05-routing-failed",
        slice="error",
        intent="search",
        description="Find usages of greet.",
        script=_G05_SCRIPT,
        expected_outcome="routing_failed",
        expected_subagent=None,
    ),
)
