"""Eval gate: run the research lead against golden questions."""

from __future__ import annotations

import pytest

from lib.anthropic_client import FakeClaudeClient

from evals.golden import GOLDEN
from lead import LeadBudgets, ResearchLead
from subagent import ResearchSubagent, SubagentBudgets
from tools import seed_corpus


@pytest.mark.parametrize("g", GOLDEN, ids=[g.id for g in GOLDEN])
def test_golden_research(g) -> None:
    client = FakeClaudeClient(script=list(g.script))
    subagent = ResearchSubagent(
        client=client, corpus=seed_corpus(),
        budgets=SubagentBudgets(max_iterations=4, max_tool_calls=8, min_findings=1, max_findings=3),
    )
    lead = ResearchLead(
        client=client, subagent=subagent,
        budgets=LeadBudgets(max_sub_questions=3, max_total_cost_usd=10.0),
    )
    report, _ = lead.research(g.question, research_id=g.id)
    assert report.outcome == g.expected_outcome, (
        f"{g.id}: outcome {report.outcome!r} != expected (reason: {report.failure_reason})"
    )
    assert len(report.findings) == g.expected_findings
    if g.expected_sections and report.draft is not None:
        assert len(report.draft.sections) == g.expected_sections


def test_golden_slices_complete() -> None:
    expected = {
        "happy_one_subagent",
        "two_subagents_merge",
        "citation_violation",
        "no_findings",
        "plan_validation_fails",
    }
    assert expected <= {g.slice for g in GOLDEN}


def test_golden_floor_size() -> None:
    assert len(GOLDEN) >= 5
