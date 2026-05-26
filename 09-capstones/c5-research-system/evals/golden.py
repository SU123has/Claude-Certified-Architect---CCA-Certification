"""Golden research workflows for C5."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from lib.anthropic_client import ScriptedResponse, TextBlock, ToolUseBlock


def _json_resp(payload: dict) -> ScriptedResponse:
    return ScriptedResponse(content=[TextBlock(text=json.dumps(payload))], stop_reason="end_turn")


def _tu(name, inp, use_id="tu"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


Outcome = Literal["completed", "no_findings", "citation_violation", "plan_failed", "synth_failed"]


@dataclass(frozen=True)
class GoldenResearch:
    id: str
    slice: str
    question: str
    script: list[ScriptedResponse]
    expected_outcome: Outcome
    expected_findings: int = 0
    expected_sections: int = 0


# --- shared fragments ----------------------------------------------------

_PLAN_AGENT = {
    "question": "How do agent loops work?",
    "sub_questions": [{"id": "Q1", "question": "How are agent loops bounded?"}],
}

_SUBAGENT_HAPPY = [
    ScriptedResponse(content=[_tu("web_search", {"query": "agent loops"}, "1")]),
    ScriptedResponse(content=[_tu("fetch_document", {"url": "https://example.com/agent-loops"}, "2")]),
    ScriptedResponse(content=[_tu("record_finding", {
        "claim": "Agent loops cap iterations and tokens.",
        "citation_url": "https://example.com/agent-loops",
        "confidence": "high",
    }, "3")]),
    ScriptedResponse(content=[TextBlock(text="done")], stop_reason="end_turn"),
]

_REPORT_OK = {
    "question": "How do agent loops work?",
    "summary": "Bounded loops.",
    "sections": [{
        "heading": "Bounded loops",
        "body": "An agent loop caps iterations and tokens.",
        "citations": ["https://example.com/agent-loops"],
    }],
}


GOLDEN: list[GoldenResearch] = [
    GoldenResearch(
        id="g01-happy-one-subagent",
        slice="happy_one_subagent",
        question=_PLAN_AGENT["question"],
        script=[_json_resp(_PLAN_AGENT), *_SUBAGENT_HAPPY, _json_resp(_REPORT_OK)],
        expected_outcome="completed",
        expected_findings=1,
        expected_sections=1,
    ),
    GoldenResearch(
        id="g02-two-subagents-merge",
        slice="two_subagents_merge",
        question="Multi-agent patterns + citation gates?",
        script=[
            _json_resp({
                "question": "Multi-agent patterns + citation gates?",
                "sub_questions": [
                    {"id": "Q1", "question": "lead vs subagent?"},
                    {"id": "Q2", "question": "what does a citation gate enforce?"},
                ],
            }),
            *_SUBAGENT_HAPPY,
            ScriptedResponse(content=[_tu("web_search", {"query": "citation"}, "1")]),
            ScriptedResponse(content=[_tu("record_finding", {
                "claim": "Citation gates reject uncited claims.",
                "citation_url": "https://example.com/citation-gate",
                "confidence": "high",
            }, "2")]),
            ScriptedResponse(content=[TextBlock(text="done")], stop_reason="end_turn"),
            _json_resp({
                "question": "Multi-agent patterns + citation gates?",
                "summary": "Lead delegates; gate enforces honesty.",
                "sections": [
                    {"heading": "Lead", "body": "...",
                     "citations": ["https://example.com/agent-loops"]},
                    {"heading": "Gate", "body": "...",
                     "citations": ["https://example.com/citation-gate"]},
                ],
            }),
        ],
        expected_outcome="completed",
        expected_findings=2,
        expected_sections=2,
    ),
    GoldenResearch(
        id="g03-citation-violation",
        slice="citation_violation",
        question="How do agent loops work?",
        script=[
            _json_resp(_PLAN_AGENT),
            *_SUBAGENT_HAPPY,
            _json_resp({
                "question": "How do agent loops work?",
                "summary": "...",
                "sections": [{
                    "heading": "Bounded loops", "body": "x",
                    "citations": ["https://hallucinated.example"],
                }],
            }),
        ],
        expected_outcome="citation_violation",
        expected_findings=1,
        expected_sections=1,
    ),
    GoldenResearch(
        id="g04-no-findings",
        slice="no_findings",
        question="How do agent loops work?",
        script=[
            _json_resp(_PLAN_AGENT),
            ScriptedResponse(content=[TextBlock(text="couldn't find anything")], stop_reason="end_turn"),
        ],
        expected_outcome="no_findings",
        expected_findings=0,
    ),
    GoldenResearch(
        id="g05-plan-validation-fails",
        slice="plan_validation_fails",
        question="q?",
        script=[_json_resp({"question": "q", "sub_questions": []})],
        expected_outcome="plan_failed",
    ),
]
