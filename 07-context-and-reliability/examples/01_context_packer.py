"""Example 01 — Context packer (Lesson 6.1).

Packs a prompt under a token budget with **position awareness**:

- A small **verbatim core** ("case facts") is always kept and
  placed at the top.
- **Tool outputs** are trimmed at the source — each output is
  capped to a small per-call budget.
- **Conversation history** is preserved most-recently-first up to
  its share of the budget; older turns are summarized into a
  single block placed in the middle (the cognitive valley).
- The final user turn is always at the bottom.

The output is a `PackedPrompt` describing what would be sent and
how many tokens each section consumed. The packing is *the* answer
to "lost in the middle": critical content lives at top + bottom;
the periphery lives in the middle where attention is weakest.

We use `approx_count_tokens` from `lib.anthropic_client` so this
module is fully offline and deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Literal

from lib.anthropic_client import approx_count_tokens


Role = Literal["user", "assistant"]


@dataclass
class Turn:
    role: Role
    content: str


@dataclass
class ToolOutput:
    tool_name: str
    text: str


@dataclass
class PackInputs:
    system_prompt: str
    case_facts: list[str]          # verbatim items
    retrieved_chunks: list[str]    # ranked best→worst
    tool_outputs: list[ToolOutput]
    history: list[Turn]            # chronological; oldest first
    user_turn: str


@dataclass
class PackedSection:
    name: str
    text: str
    tokens: int


@dataclass
class PackedPrompt:
    sections: list[PackedSection]
    total_tokens: int

    def render(self) -> str:
        return "\n\n".join(f"## [{s.name}]\n{s.text}" for s in self.sections)


# --------------------------------------------------------------------------- #
# Budget config                                                                #
# --------------------------------------------------------------------------- #


@dataclass
class BudgetConfig:
    """Token budget shares per section. Must sum to ≤ 1.0."""
    total_tokens: int = 8_000
    system: float = 0.05
    case_facts: float = 0.10
    retrieved: float = 0.45
    history: float = 0.25
    tool_outputs: float = 0.10
    headroom: float = 0.05            # reserved for response

    per_tool_output_max_tokens: int = 400  # hard cap per tool output

    def share(self, name: str) -> int:
        return int(self.total_tokens * getattr(self, name))


# --------------------------------------------------------------------------- #
# Trimming helpers                                                              #
# --------------------------------------------------------------------------- #


def _truncate_to_tokens(text: str, max_tokens: int) -> str:
    if max_tokens <= 0:
        return ""
    if approx_count_tokens(text) <= max_tokens:
        return text
    # Binary search on character length.
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if approx_count_tokens(text[:mid]) <= max_tokens:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + " …[truncated]"


def _summarize_old_history(history: list[Turn], keep_recent: int) -> tuple[str, list[Turn]]:
    """Split history into (summary_of_old, recent_kept).

    A real implementation would call an LLM; here we just produce a
    deterministic placeholder so tests are reproducible.
    """
    if len(history) <= keep_recent:
        return "", list(history)
    old = history[:-keep_recent]
    recent = history[-keep_recent:]
    lines: list[str] = []
    for t in old:
        head = t.content.split("\n", 1)[0][:80]
        lines.append(f"- {t.role}: {head}")
    summary = "Prior turns (compressed):\n" + "\n".join(lines)
    return summary, recent


# --------------------------------------------------------------------------- #
# Main packer                                                                  #
# --------------------------------------------------------------------------- #


def pack_prompt(inputs: PackInputs, config: BudgetConfig | None = None) -> PackedPrompt:
    config = config or BudgetConfig()
    sections: list[PackedSection] = []

    # 1. System prompt — top, capped to its share.
    sys_text = _truncate_to_tokens(inputs.system_prompt, config.share("system"))
    sections.append(PackedSection("system", sys_text, approx_count_tokens(sys_text)))

    # 2. Case facts — top, verbatim (no truncation per-fact; only drop overflow).
    fact_budget = config.share("case_facts")
    fact_lines: list[str] = []
    used = 0
    for fact in inputs.case_facts:
        t = approx_count_tokens(fact)
        if used + t > fact_budget:
            break
        fact_lines.append(f"- {fact}")
        used += t
    fact_text = "\n".join(fact_lines)
    sections.append(PackedSection("case_facts", fact_text, used))

    # 3. Retrieved chunks — position-policy: best-ranked at the ENDS of the block;
    #    weaker chunks in the middle (mitigates lost-in-the-middle).
    retr_budget = config.share("retrieved")
    chunks_kept: list[str] = []
    used = 0
    for chunk in inputs.retrieved_chunks:
        t = approx_count_tokens(chunk)
        if used + t > retr_budget:
            break
        chunks_kept.append(chunk)
        used += t
    reordered = _interleave_for_position(chunks_kept)
    retr_text = "\n\n---\n\n".join(reordered)
    sections.append(PackedSection("retrieved", retr_text, used))

    # 4. History — summarize old turns; keep last 4 verbatim.
    hist_budget = config.share("history")
    summary, recent = _summarize_old_history(inputs.history, keep_recent=4)
    recent_text = "\n".join(f"{t.role}: {t.content}" for t in recent)
    hist_blob = (summary + "\n\n" + recent_text).strip()
    hist_blob = _truncate_to_tokens(hist_blob, hist_budget)
    sections.append(PackedSection("history", hist_blob, approx_count_tokens(hist_blob)))

    # 5. Tool outputs — trim each at the source.
    tool_budget = config.share("tool_outputs")
    tool_chunks: list[str] = []
    used = 0
    for to in inputs.tool_outputs:
        trimmed = _truncate_to_tokens(to.text, config.per_tool_output_max_tokens)
        block = f"### tool: {to.tool_name}\n{trimmed}"
        t = approx_count_tokens(block)
        if used + t > tool_budget:
            break
        tool_chunks.append(block)
        used += t
    tools_text = "\n\n".join(tool_chunks)
    sections.append(PackedSection("tool_outputs", tools_text, used))

    # 6. User turn — bottom, never truncated (user content is sacred).
    sections.append(
        PackedSection("user_turn", inputs.user_turn, approx_count_tokens(inputs.user_turn))
    )

    total = sum(s.tokens for s in sections)
    return PackedPrompt(sections=sections, total_tokens=total)


def _interleave_for_position(chunks: list[str]) -> list[str]:
    """Place best-ranked items at the ends; weaker in the middle.

    Given ranked chunks [a, b, c, d, e] (best→worst), produce
    [a, c, e, d, b] so a and b end up at positions 0 and -1.
    """
    if len(chunks) <= 2:
        return list(chunks)
    head: list[str] = []
    tail: list[str] = []
    for i, c in enumerate(chunks):
        if i % 2 == 0:
            head.append(c)
        else:
            tail.append(c)
    tail.reverse()
    return head + tail


# --------------------------------------------------------------------------- #
# Validators (operational guards)                                              #
# --------------------------------------------------------------------------- #


class BudgetExceeded(RuntimeError):
    pass


def validate_packed(prompt: PackedPrompt, config: BudgetConfig) -> None:
    """Raise if the packed prompt exceeds its budget."""
    cap = config.total_tokens - int(config.total_tokens * config.headroom)
    if prompt.total_tokens > cap:
        raise BudgetExceeded(
            f"packed prompt {prompt.total_tokens} tokens > usable cap {cap}"
        )
