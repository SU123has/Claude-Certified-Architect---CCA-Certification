"""Tests for example 01 — context packer."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("01_context_packer")


def _inputs(**overrides):
    base = dict(
        system_prompt="You are a careful assistant.",
        case_facts=["Customer ID: C-91482", "Order: ORD-7281", "Amount: $4,250"],
        retrieved_chunks=["chunk-best", "chunk-2", "chunk-3", "chunk-4", "chunk-worst"],
        tool_outputs=[ex.ToolOutput(tool_name="search", text="hit1\nhit2")],
        history=[
            ex.Turn("user", "older question 1"),
            ex.Turn("assistant", "older answer 1"),
            ex.Turn("user", "older question 2"),
            ex.Turn("assistant", "older answer 2"),
            ex.Turn("user", "recent question"),
            ex.Turn("assistant", "recent answer"),
        ],
        user_turn="What is the current order status?",
    )
    base.update(overrides)
    return ex.PackInputs(**base)


def test_pack_includes_all_sections() -> None:
    p = ex.pack_prompt(_inputs())
    names = [s.name for s in p.sections]
    assert names == [
        "system",
        "case_facts",
        "retrieved",
        "history",
        "tool_outputs",
        "user_turn",
    ]


def test_case_facts_come_before_retrieved_and_history() -> None:
    p = ex.pack_prompt(_inputs())
    rendered = p.render()
    i_facts = rendered.find("[case_facts]")
    i_retr = rendered.find("[retrieved]")
    i_hist = rendered.find("[history]")
    i_user = rendered.find("[user_turn]")
    assert 0 <= i_facts < i_retr < i_hist < i_user


def test_user_turn_is_last_and_never_truncated() -> None:
    long_user = "Q: " + ("blah " * 5000)
    p = ex.pack_prompt(_inputs(user_turn=long_user))
    last = p.sections[-1]
    assert last.name == "user_turn"
    assert last.text == long_user  # exact preservation


def test_tool_output_truncated_to_per_call_cap() -> None:
    big_tool = ex.ToolOutput(tool_name="search", text="X" * 20000)
    cfg = ex.BudgetConfig(per_tool_output_max_tokens=50)
    p = ex.pack_prompt(_inputs(tool_outputs=[big_tool]), config=cfg)
    tool_section = next(s for s in p.sections if s.name == "tool_outputs")
    assert "[truncated]" in tool_section.text
    assert tool_section.tokens <= 100  # 50 cap + header overhead


def test_retrieved_chunks_interleaved_best_at_ends() -> None:
    chunks = [f"chunk-{i}" for i in range(5)]   # 0=best, 4=worst
    p = ex.pack_prompt(_inputs(retrieved_chunks=chunks))
    retr = next(s for s in p.sections if s.name == "retrieved")
    blocks = retr.text.split("\n\n---\n\n")
    # Best-ranked should be at the ends of the retrieved block.
    assert blocks[0] == "chunk-0"
    assert blocks[-1] == "chunk-1"  # second-best at the tail


def test_history_summarization_keeps_recent_turns_verbatim() -> None:
    long_hist = [ex.Turn("user", f"q{i}") for i in range(20)] + [
        ex.Turn("assistant", f"a{i}") for i in range(20)
    ]
    p = ex.pack_prompt(_inputs(history=long_hist))
    hist = next(s for s in p.sections if s.name == "history")
    # The most recent 4 turns should appear verbatim.
    for t in long_hist[-4:]:
        assert t.content in hist.text
    # And the summary marker should be present.
    assert "compressed" in hist.text.lower()


def test_budget_validator_passes_under_cap() -> None:
    cfg = ex.BudgetConfig(total_tokens=8000)
    p = ex.pack_prompt(_inputs(), config=cfg)
    ex.validate_packed(p, cfg)  # should not raise


def test_budget_validator_raises_when_over_cap() -> None:
    cfg = ex.BudgetConfig(total_tokens=8000)
    p = ex.pack_prompt(_inputs(), config=cfg)
    # Force over-cap by inflating reported tokens.
    p.total_tokens = 999999
    with pytest.raises(ex.BudgetExceeded):
        ex.validate_packed(p, cfg)


def test_case_facts_overflow_drops_extras_not_truncates_each() -> None:
    huge_facts = [f"fact-{i}: " + ("x" * 500) for i in range(50)]
    cfg = ex.BudgetConfig(total_tokens=2000)
    p = ex.pack_prompt(_inputs(case_facts=huge_facts), config=cfg)
    facts = next(s for s in p.sections if s.name == "case_facts")
    # Whatever survived must be intact (no "[truncated]" inside facts).
    assert "[truncated]" not in facts.text
