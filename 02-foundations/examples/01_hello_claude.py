"""Example 01 — "Hello, Claude" against the FakeClaudeClient.

WHAT YOU LEARN
- The Messages API request/response shape (Lesson 1.5).
- All four `stop_reason` values and how to handle each.
- Why hexagonal architecture (depend on a port, inject the adapter)
  produces code that is testable, swappable, and observable.

RUN IT
    pytest 02-foundations/examples/test_hello_claude.py -q
    python  02-foundations/examples/01_hello_claude.py
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from lib.anthropic_client import (
    FakeClaudeClient,
    LLMPort,
    Message,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
)

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Application code — depends only on LLMPort, not on any vendor SDK.           #
# This is the entire point of the port/adapter pattern.                        #
# --------------------------------------------------------------------------- #


class TruncatedOutputError(RuntimeError):
    """Raised when the model hit `max_tokens` without finishing its answer."""


class UnhandledStopReasonError(RuntimeError):
    """Defensive: future-proofs against new stop_reason values."""


@dataclass
class CallResult:
    """A tiny value-object so callers don't have to know SDK internals."""

    text: str
    input_tokens: int
    output_tokens: int
    stop_reason: str


def summarize(
    client: LLMPort,
    text: str,
    *,
    model: str = "claude-sonnet-4-5",
    max_tokens: int = 512,
) -> CallResult:
    """Return a CallResult or raise a *typed* exception.

    Design notes (CS/SWE):
    - Pure dependency injection: the client is a parameter, not a global.
    - We raise *typed* exceptions; the caller can catch only what it
      handles. This is "errors as values" applied via Python's
      `try/except` (CS11.3).
    - We *do not* parse the response text to decide what happened —
      we trust `stop_reason`. This kills exam anti-pattern #1.
    """
    msg: Message = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=0.0,  # deterministic; cache-friendly; compliance-friendly
        system="You are a terse, accurate summarizer. Reply with the summary only.",
        messages=[{"role": "user", "content": f"Summarize:\n\n{text}"}],
    )

    if msg.stop_reason == "end_turn":
        return CallResult(
            text=msg.text,
            input_tokens=msg.usage.input_tokens,
            output_tokens=msg.usage.output_tokens,
            stop_reason="end_turn",
        )

    if msg.stop_reason == "max_tokens":
        raise TruncatedOutputError(
            f"Model truncated at {msg.usage.output_tokens} output tokens. "
            "Retry with a larger max_tokens, or chunk the input."
        )

    if msg.stop_reason == "stop_sequence":
        # We didn't pass stop_sequences; if we get here, something is off.
        log.warning("Unexpected stop_sequence: %r", msg.stop_sequence)
        return CallResult(
            text=msg.text,
            input_tokens=msg.usage.input_tokens,
            output_tokens=msg.usage.output_tokens,
            stop_reason="stop_sequence",
        )

    if msg.stop_reason == "tool_use":
        # In this example we have no tools; reaching here is a bug.
        raise UnhandledStopReasonError(
            "Got tool_use but registered no tools. See Module 03 for tool design."
        )

    # Defensive default — future Claude versions may add new stop_reason values.
    raise UnhandledStopReasonError(f"Unknown stop_reason: {msg.stop_reason!r}")


# --------------------------------------------------------------------------- #
# Demo entry point: scripted run against the fake client.                      #
# --------------------------------------------------------------------------- #


def _build_demo_client() -> FakeClaudeClient:
    """Return a fake client scripted to demonstrate each stop_reason."""
    return FakeClaudeClient(
        script=[
            # 1) Normal completion.
            ScriptedResponse(text="A concise summary."),
            # 2) max_tokens (we'll force a truncation by asking for tiny max).
            ScriptedResponse(text="X" * 4000),
        ]
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    client = _build_demo_client()

    # 1) Normal call.
    r1 = summarize(client, "Some short document.")
    log.info("OK   : %s  (in=%d, out=%d)", r1.text, r1.input_tokens, r1.output_tokens)

    # 2) Truncation: tiny max_tokens forces stop_reason="max_tokens".
    try:
        summarize(client, "Another doc.", max_tokens=5)
    except TruncatedOutputError as e:
        log.info("OOPS : %s", e)


if __name__ == "__main__":
    main()
