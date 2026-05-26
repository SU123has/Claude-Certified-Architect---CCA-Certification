"""FakeClaudeClient — a deterministic, offline stand-in for Anthropic's Messages API.

WHY THIS EXISTS
---------------
We have no Anthropic API key (we use GitHub Copilot for interactive LLM work).
But we still want runnable, testable code that demonstrates the *patterns*
the exam tests: agentic loops, tool use, validation-retry, hooks, multi-pass
review.

DESIGN PATTERN (CS/SWE adjacency)
---------------------------------
This is the **port/adapter** half of a **hexagonal architecture**:

    Application logic   ──>  LLMPort (protocol)  ──> FakeClaudeClient (adapter)
                                                 ──> GitHubModelsClient (future)
                                                 ──> AnthropicClient (production)

- The application *never* imports `anthropic`; it depends only on `LLMPort`.
- Tests inject `FakeClaudeClient` with a *scripted* sequence of responses.
- Swapping adapters changes the I/O without touching business logic.

This mirrors how production LLM teams build for testability — and it's
exactly the kind of architectural reasoning the CCA exam rewards.

CONTRACT (Messages API shape)
-----------------------------
We model the subset of Anthropic's Messages API that the curriculum exercises:

    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=1024,
        system="You are ...",         # optional
        messages=[{"role": "user", "content": "Hi"}],
        tools=[{"name": "search", "description": "...", "input_schema": {...}}],  # optional
        tool_choice={"type": "auto"}, # optional
        temperature=0.0,              # optional
        stop_sequences=["END"],       # optional
    )

    msg.id                # str
    msg.role              # "assistant"
    msg.model             # str
    msg.content           # list of blocks (TextBlock | ToolUseBlock)
    msg.stop_reason       # "end_turn" | "tool_use" | "max_tokens" | "stop_sequence"
    msg.stop_sequence     # str | None
    msg.usage.input_tokens
    msg.usage.output_tokens

REAL-WORLD NOTE
---------------
When you later replace this with a real client (Anthropic SDK, GitHub Models,
etc.), the *only* file that changes is the adapter. Application code, tests,
and prompts stay the same. That's the value of a clean port.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Literal, Protocol, Sequence


# --------------------------------------------------------------------------- #
# Domain types — mirror the Anthropic SDK *shape* (not its internals).         #
# --------------------------------------------------------------------------- #


@dataclass
class TextBlock:
    """A plain text response block."""

    text: str
    type: Literal["text"] = "text"


@dataclass
class ToolUseBlock:
    """A request from the model to invoke a named tool with structured input."""

    id: str
    name: str
    input: dict[str, Any]
    type: Literal["tool_use"] = "tool_use"


ContentBlock = TextBlock | ToolUseBlock


StopReason = Literal["end_turn", "tool_use", "max_tokens", "stop_sequence"]


@dataclass
class Usage:
    input_tokens: int
    output_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class Message:
    """An assistant message — the response of `messages.create(...)`."""

    id: str
    model: str
    content: list[ContentBlock]
    stop_reason: StopReason
    usage: Usage
    role: Literal["assistant"] = "assistant"
    type: Literal["message"] = "message"
    stop_sequence: str | None = None

    @property
    def text(self) -> str:
        """Concatenate text blocks for ergonomic access in tests."""
        return "".join(b.text for b in self.content if isinstance(b, TextBlock))

    @property
    def tool_uses(self) -> list[ToolUseBlock]:
        return [b for b in self.content if isinstance(b, ToolUseBlock)]


# --------------------------------------------------------------------------- #
# Port — what application code depends on.                                     #
# --------------------------------------------------------------------------- #


class LLMPort(Protocol):
    """The narrow port our application code depends on.

    Any object that exposes `.messages.create(**kwargs) -> Message` satisfies it.
    """

    messages: "MessagesAPI"


class MessagesAPI(Protocol):
    def create(self, **kwargs: Any) -> Message: ...


# --------------------------------------------------------------------------- #
# Tokenizer — a *toy* one for cost-math lessons. Real tokenizers (BPE) are     #
# covered in 11-cs-system-design/cs01-foundations/01-tokenization.md.          #
# --------------------------------------------------------------------------- #

# Anthropic publishes a rule of thumb: ~3.5–4 characters per token for English.
# We use 4 to make mental math easy. This is intentionally approximate; do not
# use it for production cost forecasting.
_CHARS_PER_TOKEN = 4


def approx_count_tokens(text: str) -> int:
    """Estimate tokens via the ~4-chars/token heuristic.

    Returns at least 1 for non-empty strings so we never divide by zero in
    cost calculations.
    """
    if not text:
        return 0
    return max(1, math.ceil(len(text) / _CHARS_PER_TOKEN))


def messages_token_count(
    messages: Sequence[dict[str, Any]], system: str | None = None
) -> int:
    """Approximate the total input tokens for a Messages-API call."""
    total = approx_count_tokens(system or "")
    for m in messages:
        content = m.get("content", "")
        if isinstance(content, str):
            total += approx_count_tokens(content)
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        total += approx_count_tokens(block.get("text", ""))
                    elif block.get("type") == "tool_result":
                        total += approx_count_tokens(str(block.get("content", "")))
                    elif block.get("type") == "tool_use":
                        total += approx_count_tokens(str(block.get("input", "")))
    return total


# --------------------------------------------------------------------------- #
# Fake client — scripted responses, deterministic, fast.                       #
# --------------------------------------------------------------------------- #


@dataclass
class ScriptedResponse:
    """One scripted assistant turn the fake client will emit.

    You can either provide finished `content` blocks OR a `text` shortcut. A
    `text`-only response defaults to `stop_reason="end_turn"`. A response
    containing `ToolUseBlock`s defaults to `stop_reason="tool_use"`.
    """

    content: list[ContentBlock] | None = None
    text: str | None = None
    stop_reason: StopReason | None = None
    stop_sequence: str | None = None
    output_tokens: int | None = None  # override the approximation if you want

    def to_blocks(self) -> list[ContentBlock]:
        if self.content is not None:
            return list(self.content)
        if self.text is not None:
            return [TextBlock(text=self.text)]
        return []

    def resolve_stop_reason(self, blocks: list[ContentBlock]) -> StopReason:
        if self.stop_reason is not None:
            return self.stop_reason
        if any(isinstance(b, ToolUseBlock) for b in blocks):
            return "tool_use"
        return "end_turn"


class _FakeMessagesAPI:
    """The `.messages` namespace of the fake client."""

    def __init__(self, client: "FakeClaudeClient") -> None:
        self._client = client

    def create(self, **kwargs: Any) -> Message:
        return self._client._next_response(**kwargs)


class FakeClaudeClient:
    """A scripted, deterministic stand-in for `anthropic.Anthropic`.

    Two ways to script behaviour:

    1. Pass a list of `ScriptedResponse` objects; each call pops the next one.
    2. Pass a `handler` callable `(call_args) -> ScriptedResponse` for dynamic
       behaviour (e.g., respond differently based on the user message).

    The client records every call for assertions.
    """

    def __init__(
        self,
        script: Sequence[ScriptedResponse] | None = None,
        handler: Callable[[dict[str, Any]], ScriptedResponse] | None = None,
        default_model: str = "claude-sonnet-4-5",
    ) -> None:
        if script is None and handler is None:
            raise ValueError("Provide either `script` or `handler` (or both).")
        self._script: list[ScriptedResponse] = list(script or [])
        self._handler = handler
        self._default_model = default_model
        self.calls: list[dict[str, Any]] = []
        self.messages = _FakeMessagesAPI(self)

    # ------------------------------------------------------------------ #

    def _next_response(self, **kwargs: Any) -> Message:
        self.calls.append(kwargs)

        # 1) Prefer dynamic handler if supplied.
        if self._handler is not None:
            scripted = self._handler(kwargs)
        elif self._script:
            scripted = self._script.pop(0)
        else:
            raise RuntimeError(
                "FakeClaudeClient exhausted: no more scripted responses and no handler."
            )

        blocks = scripted.to_blocks()
        stop_reason = scripted.resolve_stop_reason(blocks)

        # Optional stop_sequences truncation, mirroring the real API.
        stop_sequence = scripted.stop_sequence
        if (
            stop_reason == "end_turn"
            and "stop_sequences" in kwargs
            and kwargs["stop_sequences"]
        ):
            for seq in kwargs["stop_sequences"]:
                # naive: if any text block contains the stop sequence, truncate.
                for i, b in enumerate(blocks):
                    if isinstance(b, TextBlock) and seq in b.text:
                        cut = b.text.split(seq, 1)[0]
                        blocks[i] = TextBlock(text=cut)
                        stop_reason = "stop_sequence"
                        stop_sequence = seq
                        break

        # max_tokens enforcement (approximate, for teaching).
        max_tokens = kwargs.get("max_tokens", 1024)
        output_text = "".join(b.text for b in blocks if isinstance(b, TextBlock))
        approx_out = (
            scripted.output_tokens
            if scripted.output_tokens is not None
            else approx_count_tokens(output_text)
        )
        if approx_out > max_tokens:
            stop_reason = "max_tokens"

        input_tokens = messages_token_count(
            kwargs.get("messages", []), kwargs.get("system")
        )

        return Message(
            id=f"msg_{uuid.uuid4().hex[:12]}",
            model=kwargs.get("model", self._default_model),
            content=blocks,
            stop_reason=stop_reason,
            stop_sequence=stop_sequence,
            usage=Usage(input_tokens=input_tokens, output_tokens=approx_out),
        )

    # Convenience helpers for tests ------------------------------------- #

    @property
    def last_call(self) -> dict[str, Any]:
        if not self.calls:
            raise IndexError("No calls recorded yet.")
        return self.calls[-1]

    def remaining_scripted(self) -> int:
        return len(self._script)


# --------------------------------------------------------------------------- #
# Cost model — toy pricing for the cost-estimator lesson.                      #
# --------------------------------------------------------------------------- #

# These are *illustrative* prices in USD per million tokens; they are NOT
# guaranteed to match Anthropic's current pricing. Always confirm at
# https://www.anthropic.com/pricing before relying on numbers.
@dataclass(frozen=True)
class ModelPricing:
    name: str
    input_per_mtok: float
    output_per_mtok: float


PRICING: dict[str, ModelPricing] = {
    "claude-opus-4": ModelPricing("claude-opus-4", 15.00, 75.00),
    "claude-sonnet-4-5": ModelPricing("claude-sonnet-4-5", 3.00, 15.00),
    "claude-haiku-4": ModelPricing("claude-haiku-4", 0.80, 4.00),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Return an approximate USD cost for one call."""
    if model not in PRICING:
        raise KeyError(f"Unknown model {model!r}. Known: {list(PRICING)}")
    p = PRICING[model]
    return (
        input_tokens / 1_000_000 * p.input_per_mtok
        + output_tokens / 1_000_000 * p.output_per_mtok
    )


__all__ = [
    "TextBlock",
    "ToolUseBlock",
    "ContentBlock",
    "Usage",
    "Message",
    "StopReason",
    "LLMPort",
    "MessagesAPI",
    "ScriptedResponse",
    "FakeClaudeClient",
    "approx_count_tokens",
    "messages_token_count",
    "PRICING",
    "ModelPricing",
    "estimate_cost_usd",
]
