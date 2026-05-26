"""Example 01 — Explicit-state-machine agent loop (Lesson 4.1).

A hardened agent loop with:

- An `AgentState` enum and explicit transitions.
- Branching on `stop_reason` (never on text).
- Both a step budget AND a wall-clock deadline.
- A structured per-turn trace (replayable).
- Typed exceptions for refusal, timeout, step exhaustion.

Tests live next to it and use `FakeClaudeClient` from `lib.anthropic_client`.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from lib.anthropic_client import LLMPort, Message


# --------------------------------------------------------------------------- #
# State + errors                                                                #
# --------------------------------------------------------------------------- #


class AgentState(str, Enum):
    WAITING_FOR_MODEL = "waiting_for_model"
    INSPECTING_RESPONSE = "inspecting_response"
    EXECUTING_TOOLS = "executing_tools"
    RETURNING = "returning"
    FAILING = "failing"


class AgentError(RuntimeError):
    """Base for agent-loop failures."""


class StepBudgetExceeded(AgentError):
    pass


class DeadlineExceeded(AgentError):
    pass


class ModelRefused(AgentError):
    pass


class UnexpectedStopReason(AgentError):
    pass


# --------------------------------------------------------------------------- #
# Trace event                                                                  #
# --------------------------------------------------------------------------- #


@dataclass
class TraceEvent:
    step: int
    state: AgentState
    stop_reason: str | None = None
    tool_calls: list[str] = field(default_factory=list)
    elapsed_seconds: float = 0.0


# --------------------------------------------------------------------------- #
# The loop                                                                     #
# --------------------------------------------------------------------------- #


@dataclass
class AgentLoop:
    client: LLMPort
    tools_spec: list[dict[str, Any]]
    tool_handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]]
    system: str
    model: str = "claude-sonnet-4-5"
    max_steps: int = 10
    deadline_seconds: float = 60.0
    session_id: str = field(default_factory=lambda: f"sess_{uuid.uuid4().hex[:8]}")
    messages: list[dict[str, Any]] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)
    state: AgentState = AgentState.WAITING_FOR_MODEL

    def run(self, user_text: str) -> str:
        self.messages = [{"role": "user", "content": user_text}]
        start = time.monotonic()

        for step in range(self.max_steps):
            elapsed = time.monotonic() - start
            if elapsed > self.deadline_seconds:
                self.state = AgentState.FAILING
                self._record(step, stop_reason=None, elapsed=elapsed)
                raise DeadlineExceeded(
                    f"deadline {self.deadline_seconds}s exceeded after {elapsed:.2f}s"
                )

            # WAITING_FOR_MODEL -> InspectingResponse
            self.state = AgentState.WAITING_FOR_MODEL
            msg: Message = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                temperature=0.0,
                system=self.system,
                tools=self.tools_spec,
                tool_choice={"type": "auto"},
                messages=self.messages,
            )

            self.state = AgentState.INSPECTING_RESPONSE
            elapsed = time.monotonic() - start

            tool_names = [tu.name for tu in msg.tool_uses]
            self._record(step, stop_reason=msg.stop_reason, elapsed=elapsed, tool_calls=tool_names)

            if msg.stop_reason == "end_turn":
                self.state = AgentState.RETURNING
                return msg.text
            if msg.stop_reason == "tool_use":
                self.state = AgentState.EXECUTING_TOOLS
                self.messages.append({"role": "assistant", "content": msg.content})
                tool_results = [self._execute(tu) for tu in msg.tool_uses]
                self.messages.append({"role": "user", "content": tool_results})
                continue
            if msg.stop_reason == "max_tokens":
                self.state = AgentState.FAILING
                raise UnexpectedStopReason(
                    "max_tokens: output truncated; increase max_tokens or compact context"
                )
            if msg.stop_reason == "refusal":
                self.state = AgentState.FAILING
                raise ModelRefused("safety classifier refused")
            self.state = AgentState.FAILING
            raise UnexpectedStopReason(f"unhandled stop_reason {msg.stop_reason!r}")

        self.state = AgentState.FAILING
        raise StepBudgetExceeded(f"max_steps={self.max_steps} exhausted")

    # ----------------------------------------------------------------- #

    def _execute(self, tool_use) -> dict[str, Any]:
        handler = self.tool_handlers.get(tool_use.name)
        if handler is None:
            payload = {
                "isError": True,
                "errorCategory": "invalid_input",
                "isRetryable": False,
                "message": f"unknown tool {tool_use.name!r}",
            }
        else:
            try:
                payload = handler(tool_use.input)
            except Exception as e:  # noqa: BLE001
                payload = {
                    "isError": True,
                    "errorCategory": "internal_error",
                    "isRetryable": False,
                    "message": repr(e),
                }
        return {
            "type": "tool_result",
            "tool_use_id": tool_use.id,
            "is_error": bool(payload.get("isError")),
            "content": json.dumps(payload),
        }

    def _record(
        self,
        step: int,
        *,
        stop_reason: str | None,
        elapsed: float,
        tool_calls: list[str] | None = None,
    ) -> None:
        self.trace.append(
            TraceEvent(
                step=step,
                state=self.state,
                stop_reason=stop_reason,
                tool_calls=tool_calls or [],
                elapsed_seconds=elapsed,
            )
        )


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, ToolUseBlock

    client = FakeClaudeClient(
        script=[
            ScriptedResponse(content=[ToolUseBlock(id="t1", name="echo", input={"q": "hi"})]),
            ScriptedResponse(text="all done"),
        ]
    )
    loop = AgentLoop(
        client=client,
        tools_spec=[{
            "name": "echo",
            "description": "Echo back the query. Do NOT use for anything important.",
            "input_schema": {"type": "object", "additionalProperties": False,
                              "properties": {"q": {"type": "string", "maxLength": 100}},
                              "required": ["q"]}
        }],
        tool_handlers={"echo": lambda args: {"isError": False, "data": args.get("q")}},
        system="You are a demo agent.",
    )
    print(loop.run("say hi"))
    for ev in loop.trace:
        print(ev)


if __name__ == "__main__":
    main()
