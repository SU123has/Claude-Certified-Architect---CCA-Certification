"""Tests for the research subagent loop."""

from __future__ import annotations

import json

import pytest

from lib.anthropic_client import (
    FakeClaudeClient,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
)

from schemas import SubQuestion
from subagent import ResearchSubagent, SubagentBudgets
from telemetry import SystemAudit
from tools import seed_corpus


# ---------------------------------------------------------------- helpers --


def _tu(name, inp, use_id="tu"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


def _agent(script):
    return ResearchSubagent(
        client=FakeClaudeClient(script=script),
        corpus=seed_corpus(),
        budgets=SubagentBudgets(max_iterations=4, max_tool_calls=8, min_findings=1, max_findings=3),
    )


def _audit():
    return SystemAudit(research_id="r-test")


def _sq(sid="Q1", text="What is the agent loop pattern?"):
    return SubQuestion(id=sid, question=text)


# ------------------------------------------------------- happy paths ------


def test_search_fetch_record_then_end() -> None:
    script = [
        ScriptedResponse(content=[_tu("web_search", {"query": "agent loops"}, "1")]),
        ScriptedResponse(content=[_tu("fetch_document", {"url": "https://example.com/agent-loops"}, "2")]),
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "Bounded agent loops cap iterations.",
            "citation_url": "https://example.com/agent-loops",
            "confidence": "high",
        }, "3")]),
        ScriptedResponse(content=[TextBlock(text="Done.")], stop_reason="end_turn"),
    ]
    agent = _agent(script)
    audit = _audit()
    report = agent.investigate(_sq(), audit=audit)
    assert report.status == "complete"
    assert len(report.findings) == 1
    assert report.findings[0].citation_url == "https://example.com/agent-loops"


def test_partial_when_no_findings_recorded() -> None:
    script = [
        ScriptedResponse(content=[_tu("web_search", {"query": "x"}, "1")]),
        ScriptedResponse(content=[TextBlock(text="couldn't find anything")], stop_reason="end_turn"),
    ]
    report = _agent(script).investigate(_sq(), audit=_audit())
    assert report.status == "partial"
    assert report.findings == ()


def test_unknown_citation_url_rejected_at_handler_level() -> None:
    script = [
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "x", "citation_url": "https://hallucinated", "confidence": "low",
        }, "1")]),
        ScriptedResponse(content=[TextBlock(text="ok")], stop_reason="end_turn"),
    ]
    report = _agent(script).investigate(_sq(), audit=_audit())
    assert report.findings == ()
    assert report.status == "partial"


def test_max_tool_calls_trips_partial() -> None:
    # Many tool_use turns, never end_turn.
    script = [
        ScriptedResponse(content=[_tu("web_search", {"query": f"q{i}"}, f"{i}")])
        for i in range(10)
    ]
    agent = _agent(script)
    agent.budgets = SubagentBudgets(max_iterations=10, max_tool_calls=3, min_findings=1, max_findings=3)
    report = agent.investigate(_sq(), audit=_audit())
    assert report.status == "partial"
    assert "max_tool_calls" in (report.note or "")


def test_max_iterations_trips_failed_when_no_findings() -> None:
    script = [
        ScriptedResponse(content=[_tu("web_search", {"query": "x"}, f"{i}")])
        for i in range(10)
    ]
    agent = _agent(script)
    agent.budgets = SubagentBudgets(max_iterations=2, max_tool_calls=10, min_findings=1, max_findings=3)
    report = agent.investigate(_sq(), audit=_audit())
    assert report.status == "failed"
    assert "max_iterations" in (report.note or "")


def test_unexpected_stop_reason_marks_failed() -> None:
    script = [ScriptedResponse(text="weird", stop_reason="max_tokens")]
    report = _agent(script).investigate(_sq(), audit=_audit())
    assert report.status == "failed"
    assert "stop_reason" in (report.note or "")


def test_audit_records_per_subagent_actor() -> None:
    script = [
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "x", "citation_url": "https://example.com/agent-loops", "confidence": "medium",
        }, "1")]),
        ScriptedResponse(content=[TextBlock(text="done")], stop_reason="end_turn"),
    ]
    audit = _audit()
    _agent(script).investigate(_sq(sid="Q42"), audit=audit)
    actors = {e.actor for e in audit.events if e.kind == "subagent_call"}
    assert actors == {"subagent:Q42"}
    assert "subagent:Q42" in audit.cost_by_actor
