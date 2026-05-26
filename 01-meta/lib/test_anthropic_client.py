"""Tests for the FakeClaudeClient (port/adapter for the Messages API)."""

from __future__ import annotations

import pytest

from lib.anthropic_client import (
    FakeClaudeClient,
    Message,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
    approx_count_tokens,
    estimate_cost_usd,
    messages_token_count,
)


# --------------------------------------------------------------------------- #
# Tokenizer helpers                                                            #
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "text, expected",
    [
        ("", 0),
        ("a", 1),
        ("abcd", 1),
        ("abcde", 2),  # ceil(5/4) = 2
        ("a" * 100, 25),
    ],
)
def test_approx_count_tokens(text: str, expected: int) -> None:
    assert approx_count_tokens(text) == expected


def test_messages_token_count_includes_system_and_user() -> None:
    n = messages_token_count(
        [{"role": "user", "content": "abcdabcd"}],  # 8 chars -> 2 tokens
        system="abcd",  # 4 chars -> 1 token
    )
    assert n == 3


def test_messages_token_count_handles_block_content() -> None:
    msgs = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "abcdabcd"},  # 2 tokens
                {"type": "tool_result", "content": "abcd"},  # 1 token
            ],
        }
    ]
    assert messages_token_count(msgs) == 3


# --------------------------------------------------------------------------- #
# Scripted responses                                                           #
# --------------------------------------------------------------------------- #


def test_scripted_text_response_defaults_to_end_turn() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="hello")])
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=100,
        messages=[{"role": "user", "content": "hi"}],
    )
    assert isinstance(msg, Message)
    assert msg.role == "assistant"
    assert msg.text == "hello"
    assert msg.stop_reason == "end_turn"
    assert msg.usage.input_tokens >= 1
    assert msg.usage.output_tokens >= 1


def test_tool_use_block_sets_stop_reason() -> None:
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[
                    TextBlock(text="Let me check that."),
                    ToolUseBlock(id="tu_1", name="search", input={"q": "weather"}),
                ]
            )
        ]
    )
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=100,
        messages=[{"role": "user", "content": "What's the weather?"}],
    )
    assert msg.stop_reason == "tool_use"
    assert len(msg.tool_uses) == 1
    assert msg.tool_uses[0].name == "search"


def test_stop_sequence_truncates_and_sets_reason() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="prefix STOP suffix")])
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=100,
        messages=[{"role": "user", "content": "go"}],
        stop_sequences=["STOP"],
    )
    assert msg.stop_reason == "stop_sequence"
    assert msg.stop_sequence == "STOP"
    assert msg.text == "prefix "


def test_max_tokens_overflows_to_max_tokens_stop_reason() -> None:
    # 100 chars -> ~25 tokens; ask for max 5 tokens -> overflow.
    client = FakeClaudeClient(script=[ScriptedResponse(text="x" * 100)])
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=5,
        messages=[{"role": "user", "content": "go"}],
    )
    assert msg.stop_reason == "max_tokens"


def test_exhaustion_raises() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="only one")])
    client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=10,
        messages=[{"role": "user", "content": "hi"}],
    )
    with pytest.raises(RuntimeError):
        client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=10,
            messages=[{"role": "user", "content": "hi again"}],
        )


# --------------------------------------------------------------------------- #
# Handler-based dynamic behaviour                                              #
# --------------------------------------------------------------------------- #


def test_handler_can_branch_on_user_message() -> None:
    def handler(call: dict) -> ScriptedResponse:
        user = call["messages"][-1]["content"]
        if "weather" in user:
            return ScriptedResponse(text="It's sunny.")
        return ScriptedResponse(text="I don't know.")

    client = FakeClaudeClient(handler=handler)

    msg1 = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=20,
        messages=[{"role": "user", "content": "what's the weather?"}],
    )
    msg2 = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=20,
        messages=[{"role": "user", "content": "what's the meaning of life?"}],
    )
    assert msg1.text == "It's sunny."
    assert msg2.text == "I don't know."


def test_calls_are_recorded_for_assertions() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="ok")])
    client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=10,
        messages=[{"role": "user", "content": "ping"}],
        system="be terse",
    )
    assert len(client.calls) == 1
    assert client.last_call["system"] == "be terse"
    assert client.last_call["messages"][0]["content"] == "ping"


def test_requires_script_or_handler() -> None:
    with pytest.raises(ValueError):
        FakeClaudeClient()  # type: ignore[call-arg]


# --------------------------------------------------------------------------- #
# Cost model                                                                   #
# --------------------------------------------------------------------------- #


def test_estimate_cost_unknown_model_raises() -> None:
    with pytest.raises(KeyError):
        estimate_cost_usd("gpt-imaginary", 1, 1)


def test_estimate_cost_haiku_is_cheaper_than_opus() -> None:
    haiku = estimate_cost_usd("claude-haiku-4", 1_000_000, 1_000_000)
    opus = estimate_cost_usd("claude-opus-4", 1_000_000, 1_000_000)
    assert haiku < opus


def test_estimate_cost_known_value() -> None:
    # 1M input + 1M output on Sonnet => 3.00 + 15.00 = 18.00
    assert estimate_cost_usd("claude-sonnet-4-5", 1_000_000, 1_000_000) == pytest.approx(18.0)
