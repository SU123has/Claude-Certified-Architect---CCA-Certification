"""Tests for example 01 — hello Claude."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

# Make sibling example modules importable by file path.
THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

example = importlib.import_module("01_hello_claude")  # type: ignore[assignment]

from lib.anthropic_client import (  # noqa: E402  (after sys.path tweak)
    FakeClaudeClient,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
)


def test_summarize_returns_text_on_end_turn() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="a summary")])
    result = example.summarize(client, "irrelevant input")
    assert result.text == "a summary"
    assert result.stop_reason == "end_turn"
    assert result.input_tokens > 0
    assert result.output_tokens > 0


def test_summarize_uses_temperature_zero() -> None:
    """Compliance check: production code must pin temperature=0 for determinism."""
    client = FakeClaudeClient(script=[ScriptedResponse(text="ok")])
    example.summarize(client, "hi")
    assert client.last_call["temperature"] == 0.0


def test_summarize_passes_system_prompt() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="ok")])
    example.summarize(client, "hi")
    assert "summarizer" in client.last_call["system"].lower()


def test_summarize_raises_on_max_tokens() -> None:
    # Script a very long response, but call with max_tokens=5.
    client = FakeClaudeClient(script=[ScriptedResponse(text="X" * 1000)])
    with pytest.raises(example.TruncatedOutputError):
        example.summarize(client, "doc", max_tokens=5)


def test_summarize_raises_on_unexpected_tool_use() -> None:
    # If the model emits a tool_use block but we registered no tools, that's a bug.
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[ToolUseBlock(id="tu1", name="search", input={"q": "x"})]
            )
        ]
    )
    with pytest.raises(example.UnhandledStopReasonError):
        example.summarize(client, "doc")


def test_summarize_handles_stop_sequence_gracefully() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="short STOP rest")])
    # Force a stop sequence to fire by passing stop_sequences via direct API.
    # We use a tiny wrapper: monkey-patching is overkill; instead we script
    # explicitly with stop_reason already resolved.
    client2 = FakeClaudeClient(
        script=[ScriptedResponse(text="all done", stop_reason="stop_sequence", stop_sequence="STOP")]
    )
    result = example.summarize(client2, "doc")
    assert result.stop_reason == "stop_sequence"
    assert result.text == "all done"
