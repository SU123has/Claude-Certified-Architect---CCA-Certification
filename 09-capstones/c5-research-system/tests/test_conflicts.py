"""Tests for the deterministic conflict-resolution gate."""

from __future__ import annotations

import json

import pytest

from lib.anthropic_client import (
    FakeClaudeClient,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
)

from conflicts import Conflict, detect_conflicts, resolve_conflicts
from lead import LeadBudgets, ResearchLead
from schemas import Finding
from subagent import ResearchSubagent, SubagentBudgets
from tools import seed_corpus


# --------------------------------------------------------------------- unit


def _f(sqid, claim, url, conf="medium"):
    return Finding(sqid, claim, url, conf)


def test_no_conflict_when_all_findings_identical() -> None:
    # Same (url, claim) signature appearing twice → deduped, no conflict.
    findings = (
        _f("Q1", "Agent loops cap iterations and tokens.", "https://a", "high"),
        _f("Q1", "Agent loops cap iterations and tokens.", "https://a", "high"),
    )
    assert detect_conflicts(findings) == ()


def test_no_conflict_for_single_finding_per_subquestion() -> None:
    findings = (
        _f("Q1", "claim alpha beta", "https://a"),
        _f("Q2", "claim gamma delta", "https://b"),
    )
    assert detect_conflicts(findings) == ()


def test_confidence_picks_winner() -> None:
    findings = (
        _f("Q1", "Quokkas hibernate during winter months", "https://low.example", "low"),
        _f("Q1", "Quokkas remain active year-round and do not hibernate",
           "https://high.example", "high"),
    )
    conflicts = resolve_conflicts(detect_conflicts(findings))
    assert len(conflicts) == 1
    c = conflicts[0]
    assert c.resolution == "resolved_by_confidence"
    assert c.winning_finding is not None
    assert c.winning_finding.confidence == "high"
    assert c.winning_finding.citation_url == "https://high.example"


def test_url_tie_breaker_on_equal_confidence() -> None:
    findings = (
        _f("Q1", "Mercury orbits the sun every 88 days",
           "https://zeta.example", "medium"),
        _f("Q1", "Mercury completes an orbit roughly each terrestrial year",
           "https://alpha.example", "medium"),
    )
    conflicts = resolve_conflicts(detect_conflicts(findings))
    assert len(conflicts) == 1
    c = conflicts[0]
    assert c.resolution == "resolved_by_confidence"
    # Lexicographically smallest URL wins on tie.
    assert c.winning_finding.citation_url == "https://alpha.example"


def test_unresolved_tie_when_findings_truly_identical_provenance() -> None:
    findings = (
        _f("Q1", "Capacitors store energy as charge",
           "https://same.example", "high"),
        _f("Q1", "Capacitors release energy as heat",
           "https://same.example", "high"),
    )
    conflicts = resolve_conflicts(detect_conflicts(findings))
    assert len(conflicts) == 1
    c = conflicts[0]
    assert c.resolution == "unresolved_tie"
    assert c.winning_finding is None


# --------------------------------------------------------- lead integration


def _json_resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


def _tu(name, inp, use_id="tu"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


def _build(script):
    client = FakeClaudeClient(script=script)
    subagent = ResearchSubagent(
        client=client, corpus=seed_corpus(),
        budgets=SubagentBudgets(max_iterations=6, max_tool_calls=10,
                                min_findings=1, max_findings=5),
    )
    lead = ResearchLead(
        client=client, subagent=subagent,
        budgets=LeadBudgets(max_sub_questions=3, max_total_cost_usd=10.0),
    )
    return lead, client


_PLAN = {
    "question": "How do agent loops work?",
    "sub_questions": [{"id": "Q1", "question": "What bounds an agent loop?"}],
}

_REPORT = {
    "question": "How do agent loops work?",
    "summary": "Agent loops cap iterations and tokens deterministically.",
    "sections": [{
        "heading": "Bounded loops",
        "body": "An agent loop caps iterations and tokens.",
        "citations": ["https://example.com/agent-loops"],
    }],
}


def test_lead_resolves_conflict_and_synth_sees_only_winner() -> None:
    # Two subagent findings on Q1 with contradictory claims; high-confidence
    # one cites a URL that the report draft also cites. The low-confidence
    # finding cites a different URL that the report does NOT cite — proving
    # the loser was dropped before synthesis (otherwise it would show up in
    # the findings list passed to the synthesis model and the test could not
    # distinguish).
    subagent_script = [
        ScriptedResponse(content=[_tu("web_search", {"query": "agent loops"}, "1")]),
        ScriptedResponse(content=[_tu("fetch_document",
                                       {"url": "https://example.com/agent-loops"}, "2")]),
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "Agent loops cap iterations and tokens.",
            "citation_url": "https://example.com/agent-loops",
            "confidence": "high",
        }, "3")]),
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "Old folklore says runaway processes never terminate naturally.",
            "citation_url": "https://example.com/multi-agent",
            "confidence": "low",
        }, "4")]),
        ScriptedResponse(content=[TextBlock(text="done")], stop_reason="end_turn"),
    ]
    script = [_json_resp(_PLAN), *subagent_script, _json_resp(_REPORT)]
    lead, client = _build(script)
    report, audit = lead.research("How do agent loops work?")

    assert report.outcome == "completed"
    # Loser is dropped — only the winner remains.
    assert len(report.findings) == 1
    assert report.findings[0].citation_url == "https://example.com/agent-loops"
    # Conflict is recorded on the report and in the audit.
    assert len(report.conflicts) == 1
    assert report.conflicts[0].resolution == "resolved_by_confidence"
    assert report.conflicts[0].winning_finding.confidence == "high"
    assert audit.filter("conflict_resolved"), "audit must record resolution"

    # The synthesis payload (last lead call's user message) must NOT mention
    # the loser URL — proves the host filtered before the model saw findings.
    synth_call = client.calls[-1]
    synth_user = synth_call["messages"][0]["content"]
    assert "https://example.com/multi-agent" not in synth_user
    assert "https://example.com/agent-loops" in synth_user


def test_lead_short_circuits_on_unresolved_tie() -> None:
    subagent_script = [
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "Mercury orbits the sun every 88 days.",
            "citation_url": "https://example.com/agent-loops",
            "confidence": "high",
        }, "1")]),
        ScriptedResponse(content=[_tu("record_finding", {
            "claim": "Mercury completes one revolution roughly every terrestrial year.",
            "citation_url": "https://example.com/agent-loops",
            "confidence": "high",
        }, "2")]),
        ScriptedResponse(content=[TextBlock(text="done")], stop_reason="end_turn"),
    ]
    script = [_json_resp(_PLAN), *subagent_script]  # no synth response needed
    lead, _ = _build(script)
    report, audit = lead.research("Q?")

    assert report.outcome == "conflict_unresolved"
    assert report.draft is None
    assert len(report.conflicts) == 1
    assert report.conflicts[0].resolution == "unresolved_tie"
    assert audit.filter("conflict_unresolved")
