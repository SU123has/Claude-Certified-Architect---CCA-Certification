"""Tests for the lead orchestrator (end-to-end)."""

from __future__ import annotations

import json

import pytest

from lib.anthropic_client import (
    FakeClaudeClient,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
)

from lead import LeadBudgets, ResearchLead
from subagent import ResearchSubagent, SubagentBudgets
from tools import seed_corpus


# ---------------------------------------------------------------- helpers --


def _json_resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


def _tu(name, inp, use_id="tu"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


def _lead(script):
    client = FakeClaudeClient(script=script)
    subagent = ResearchSubagent(
        client=client, corpus=seed_corpus(),
        budgets=SubagentBudgets(max_iterations=4, max_tool_calls=8, min_findings=1, max_findings=3),
    )
    lead = ResearchLead(
        client=client, subagent=subagent,
        budgets=LeadBudgets(max_sub_questions=3, max_total_cost_usd=10.0),
    )
    return lead, client


# ----- pieces shared across scenarios

_PLAN_ONE = {
    "question": "How do agent loops work?",
    "sub_questions": [{"id": "Q1", "question": "What bounds an agent loop?"}],
}

_REPORT_OK = {
    "question": "How do agent loops work?",
    "summary": "Agent loops are bounded by iterations and tokens.",
    "sections": [{
        "heading": "Bounded loops",
        "body": "An agent loop caps iterations and tokens.",
        "citations": ["https://example.com/agent-loops"],
    }],
}

_REPORT_BAD_CITATION = {
    "question": "How do agent loops work?",
    "summary": "...",
    "sections": [{
        "heading": "Bounded loops", "body": "x",
        "citations": ["https://hallucinated.example"],
    }],
}


def _subagent_findings_for_q1():
    return [
        ScriptedResponse(content=[_tu("web_search", {"query": "agent loops"}, "1")]),
        ScriptedResponse(content=[_tu("fetch_document", {"url": "https://example.com/agent-loops"}, "2")]),
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "Agent loops cap iterations and tokens.",
            "citation_url": "https://example.com/agent-loops",
            "confidence": "high",
        }, "3")]),
        ScriptedResponse(content=[TextBlock(text="done")], stop_reason="end_turn"),
    ]


# ----------------------------------------------------------- happy path ---


def test_research_completes_with_one_subagent() -> None:
    script = [
        _json_resp(_PLAN_ONE),
        *_subagent_findings_for_q1(),
        _json_resp(_REPORT_OK),
    ]
    lead, _ = _lead(script)
    report, audit = lead.research("How do agent loops work?")
    assert report.outcome == "completed"
    assert report.draft is not None
    assert len(report.findings) == 1
    assert "lead" in audit.cost_by_actor
    assert "subagent:Q1" in audit.cost_by_actor


def test_research_two_subagents_findings_merged() -> None:
    plan = {
        "question": "Patterns for multi-agent systems?",
        "sub_questions": [
            {"id": "Q1", "question": "What is the lead role?"},
            {"id": "Q2", "question": "Why cite sources?"},
        ],
    }
    sub_q2 = [
        ScriptedResponse(content=[_tu("web_search", {"query": "citation"}, "1")]),
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "Citation gates reject uncited claims.",
            "citation_url": "https://example.com/citation-gate",
            "confidence": "high",
        }, "2")]),
        ScriptedResponse(content=[TextBlock(text="done")], stop_reason="end_turn"),
    ]
    final_report = {
        "question": plan["question"],
        "summary": "Lead orchestrates; gates enforce honesty.",
        "sections": [
            {"heading": "Lead role", "body": "...",
             "citations": ["https://example.com/agent-loops"]},
            {"heading": "Citations", "body": "...",
             "citations": ["https://example.com/citation-gate"]},
        ],
    }
    script = [_json_resp(plan), *_subagent_findings_for_q1(), *sub_q2, _json_resp(final_report)]
    lead, _ = _lead(script)
    report, _ = lead.research(plan["question"])
    assert report.outcome == "completed"
    assert {f.sub_question_id for f in report.findings} == {"Q1", "Q2"}


# ----------------------------------------------------------- failure modes


def test_plan_parse_failure() -> None:
    script = [ScriptedResponse(content=[TextBlock(text="not json")], stop_reason="end_turn")]
    lead, _ = _lead(script)
    report, _ = lead.research("q?")
    assert report.outcome == "plan_failed"


def test_plan_validation_failure_empty_subquestions() -> None:
    script = [_json_resp({"question": "q", "sub_questions": []})]
    lead, _ = _lead(script)
    report, _ = lead.research("q?")
    assert report.outcome == "plan_failed"


def test_no_findings_short_circuits() -> None:
    script = [
        _json_resp(_PLAN_ONE),
        ScriptedResponse(content=[TextBlock(text="couldn't find")], stop_reason="end_turn"),
    ]
    lead, _ = _lead(script)
    report, _ = lead.research("q?")
    assert report.outcome == "no_findings"


def test_synth_validation_failure() -> None:
    bad_report = {"question": "q", "summary": "s", "sections": []}
    script = [_json_resp(_PLAN_ONE), *_subagent_findings_for_q1(), _json_resp(bad_report)]
    lead, _ = _lead(script)
    report, _ = lead.research("q?")
    assert report.outcome == "synth_failed"


def test_citation_violation_fails_gate() -> None:
    script = [_json_resp(_PLAN_ONE), *_subagent_findings_for_q1(), _json_resp(_REPORT_BAD_CITATION)]
    lead, _ = _lead(script)
    report, _ = lead.research("q?")
    assert report.outcome == "citation_violation"
    assert "https://hallucinated.example" in report.uncited_urls


def test_citation_violation_when_section_missing_citations() -> None:
    final_report = {
        "question": "q",
        "summary": "s",
        "sections": [{
            "heading": "Bounded loops",
            "body": "An agent loop caps iterations.",
            "citations": [],
        }],
    }
    script = [_json_resp(_PLAN_ONE), *_subagent_findings_for_q1(), _json_resp(final_report)]
    lead, _ = _lead(script)
    report, _ = lead.research("q?")
    assert report.outcome == "citation_violation"
    assert "Bounded loops" in report.missing_sections


def test_models_used_per_actor() -> None:
    script = [_json_resp(_PLAN_ONE), *_subagent_findings_for_q1(), _json_resp(_REPORT_OK)]
    lead, client = _lead(script)
    lead.research("q?")
    models = [c["model"] for c in client.calls]
    # Lead plan call is first, then 4 subagent calls, then lead synthesize.
    assert models[0] == "claude-opus-4"
    assert all(m == "claude-sonnet-4-5" for m in models[1:-1])
    assert models[-1] == "claude-opus-4"
