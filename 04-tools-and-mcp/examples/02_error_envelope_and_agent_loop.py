"""Example 02 — Structured error envelope + tool-using agent loop (Lesson 3.2).

Demonstrates:

1. The canonical error envelope (`errorCategory`, `isRetryable`,
   `retryAfterSeconds`, `message`, `context`) and helpers to construct it.
2. A wrapping decorator that turns ordinary Python exceptions into the
   envelope shape — the "anti-corruption layer at the tool boundary."
3. A minimal *agent loop* that drives a tool-using conversation against
   our `FakeClaudeClient`: it handles `tool_use` blocks, posts
   `tool_result` blocks back, retries when `isRetryable=True`, and
   terminates on `end_turn` or after a bounded number of steps.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from lib.anthropic_client import (
    LLMPort,
    Message,
    ToolUseBlock,
)


# --------------------------------------------------------------------------- #
# 1. The envelope.                                                             #
# --------------------------------------------------------------------------- #


ErrorCategory = Literal[
    "invalid_input",
    "not_found",
    "permission_denied",
    "rate_limited",
    "upstream_unavailable",
    "timeout",
    "conflict",
    "validation_failed",
    "internal_error",
]


DEFAULT_RETRYABILITY: dict[str, bool] = {
    "invalid_input": False,
    "not_found": False,
    "permission_denied": False,
    "rate_limited": True,
    "upstream_unavailable": True,
    "timeout": True,
    "conflict": False,
    "validation_failed": False,
    "internal_error": True,
}


def ok(data: Any) -> dict[str, Any]:
    return {"isError": False, "data": data}


def err(
    category: ErrorCategory,
    message: str,
    *,
    is_retryable: bool | None = None,
    retry_after_seconds: int | None = None,
    request_id: str | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if is_retryable is None:
        is_retryable = DEFAULT_RETRYABILITY.get(category, False)
    return {
        "isError": True,
        "errorCategory": category,
        "isRetryable": is_retryable,
        "retryAfterSeconds": retry_after_seconds,
        "message": message,
        "context": {
            "request_id": request_id or str(uuid.uuid4()),
            **(context or {}),
        },
    }


# --------------------------------------------------------------------------- #
# 2. Anti-corruption wrapper: map Python exceptions → envelope.                #
# --------------------------------------------------------------------------- #


class RateLimited(Exception):
    def __init__(self, retry_after: int = 1):
        self.retry_after = retry_after


class UpstreamDown(Exception):
    pass


class NotFound(Exception):
    pass


class Forbidden(Exception):
    pass


def tool_wrapper(name: str, impl: Callable[[dict[str, Any]], Any]) -> Callable[[dict[str, Any]], dict[str, Any]]:
    def call(args: dict[str, Any]) -> dict[str, Any]:
        try:
            return ok(impl(args))
        except RateLimited as e:
            return err(
                "rate_limited",
                f"{name}: upstream rate limit hit; retry in {e.retry_after}s.",
                retry_after_seconds=e.retry_after,
            )
        except UpstreamDown:
            return err("upstream_unavailable", f"{name}: upstream down.")
        except NotFound as e:
            return err("not_found", f"{name}: {e}")
        except Forbidden as e:
            return err("permission_denied", f"{name}: {e}")
        except ValueError as e:
            # We treat ValueError as caller's fault (invalid_input).
            return err("invalid_input", f"{name}: {e}")
        except Exception as e:  # noqa: BLE001 — last-resort boundary
            return err("internal_error", f"{name}: unexpected error: {e!s}")

    return call


# --------------------------------------------------------------------------- #
# 3. Minimal agent loop using the LLMPort.                                     #
# --------------------------------------------------------------------------- #


class AgentLoopError(RuntimeError):
    pass


@dataclass
class AgentLoop:
    client: LLMPort
    tools_spec: list[dict[str, Any]]
    tool_handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]]
    system: str
    model: str = "claude-sonnet-4-5"
    max_steps: int = 6
    max_tool_attempts_per_id: int = 2
    _attempts: dict[str, int] = field(default_factory=dict)
    messages: list[dict[str, Any]] = field(default_factory=list)

    def run(self, user_text: str) -> str:
        self.messages = [{"role": "user", "content": user_text}]
        for _ in range(self.max_steps):
            msg: Message = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                temperature=0.0,
                system=self.system,
                tools=self.tools_spec,
                tool_choice={"type": "auto"},
                messages=self.messages,
            )
            if msg.stop_reason == "end_turn":
                return msg.text
            if msg.stop_reason != "tool_use":
                raise AgentLoopError(f"unexpected stop_reason {msg.stop_reason!r}")

            # Append the assistant message *as the model returned it*.
            self.messages.append({"role": "assistant", "content": msg.content})

            # Execute each tool use, append a tool_result block per call.
            tool_results: list[dict[str, Any]] = []
            for tu in msg.tool_uses:
                handler = self.tool_handlers.get(tu.name)
                if handler is None:
                    envelope = err("invalid_input", f"unknown tool {tu.name!r}")
                else:
                    envelope = handler(tu.input)

                # Track retry budget per tool_use_id chain.
                if envelope.get("isError") and envelope.get("isRetryable"):
                    self._attempts[tu.name] = self._attempts.get(tu.name, 0) + 1
                    if self._attempts[tu.name] > self.max_tool_attempts_per_id:
                        envelope = err(
                            "internal_error",
                            f"exhausted retries for {tu.name!r}",
                            is_retryable=False,
                        )
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu.id,
                        "is_error": bool(envelope.get("isError")),
                        "content": json.dumps(envelope),
                    }
                )

            self.messages.append({"role": "user", "content": tool_results})

        raise AgentLoopError(f"max_steps={self.max_steps} exhausted")


# --------------------------------------------------------------------------- #
# 4. Demo                                                                      #
# --------------------------------------------------------------------------- #


def _demo_handlers() -> dict[str, Callable[[dict[str, Any]], dict[str, Any]]]:
    def search_invoices(args: dict[str, Any]) -> Any:
        q = args.get("query", "")
        if not q:
            raise ValueError("query is empty")
        return [{"id": "INV-1", "vendor": "Acme", "total": 100.0}]

    return {"search_invoices": tool_wrapper("search_invoices", search_invoices)}


def main() -> None:
    from lib.anthropic_client import FakeClaudeClient, ScriptedResponse

    tools_spec = [
        {
            "name": "search_invoices",
            "description": "Search invoices. Do NOT use for billing accounts.",
            "input_schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"query": {"type": "string", "maxLength": 200}},
                "required": ["query"],
            },
        }
    ]

    client = FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[ToolUseBlock(id="t1", name="search_invoices", input={"query": "acme"})]
            ),
            ScriptedResponse(text="I found INV-1 from Acme for $100."),
        ]
    )
    loop = AgentLoop(
        client=client,
        tools_spec=tools_spec,
        tool_handlers=_demo_handlers(),
        system="You are a helpful invoice assistant.",
    )
    answer = loop.run("Find Acme invoices")
    print(answer)


if __name__ == "__main__":
    main()
