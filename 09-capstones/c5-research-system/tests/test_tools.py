"""Tests for the corpus + tool handlers."""

from __future__ import annotations

from tools import (
    HANDLERS,
    SubagentToolContext,
    handle_fetch_document,
    handle_record_finding,
    handle_web_search,
    seed_corpus,
)


def _ctx(max_findings=5):
    return SubagentToolContext(corpus=seed_corpus(), sub_question_id="Q1", max_findings=max_findings)


def test_search_returns_hits_by_keyword() -> None:
    ctx = _ctx()
    out = handle_web_search(ctx, {"query": "multi-agent orchestration"})
    assert out["count"] >= 1
    urls = [h["url"] for h in out["hits"]]
    assert "https://example.com/multi-agent" in urls


def test_search_misses_return_zero_hits() -> None:
    ctx = _ctx()
    out = handle_web_search(ctx, {"query": "blockchain quantum gpt-9000"})
    assert out["count"] == 0


def test_fetch_existing_url_returns_content() -> None:
    ctx = _ctx()
    out = handle_fetch_document(ctx, {"url": "https://example.com/agent-loops"})
    assert "title" in out and "content" in out
    assert "bounded" in out["content"].lower()


def test_fetch_unknown_url_returns_error() -> None:
    ctx = _ctx()
    out = handle_fetch_document(ctx, {"url": "https://nope"})
    assert out == {"error": "not_found", "url": "https://nope"}


def test_record_finding_appends_to_context() -> None:
    ctx = _ctx()
    out = handle_record_finding(ctx, {
        "claim": "Lead-subagent systems decompose queries.",
        "citation_url": "https://example.com/multi-agent",
        "confidence": "high",
    })
    assert out["status"] == "recorded"
    assert len(ctx.findings) == 1
    assert ctx.findings[0].source_title.startswith("Multi-agent")


def test_record_finding_rejects_unknown_url() -> None:
    ctx = _ctx()
    out = handle_record_finding(ctx, {
        "claim": "x", "citation_url": "https://hallucinated", "confidence": "low",
    })
    assert out == {"error": "unknown_citation_url", "url": "https://hallucinated"}
    assert ctx.findings == []


def test_record_finding_enforces_max_findings() -> None:
    ctx = _ctx(max_findings=1)
    handle_record_finding(ctx, {
        "claim": "x", "citation_url": "https://example.com/agent-loops", "confidence": "medium",
    })
    out = handle_record_finding(ctx, {
        "claim": "y", "citation_url": "https://example.com/agent-loops", "confidence": "medium",
    })
    assert out["error"] == "max_findings_exceeded"


def test_handlers_table_complete() -> None:
    assert set(HANDLERS) == {"web_search", "fetch_document", "record_finding"}
