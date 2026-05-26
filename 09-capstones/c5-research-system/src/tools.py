"""Subagent tools: web_search, fetch_document, record_finding.

Tools share an in-memory corpus so tests are deterministic and offline.
A production deployment swaps `Corpus` for a real search index — the
tool boundary stays the same (hexagonal port).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from schemas import Confidence, Finding


# --------------------------------------------------------------------------- #
# Corpus                                                                       #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Document:
    url: str
    title: str
    content: str
    keywords: tuple[str, ...] = ()


@dataclass
class Corpus:
    docs: dict[str, Document] = field(default_factory=dict)

    def add(self, doc: Document) -> "Corpus":
        self.docs[doc.url] = doc
        return self

    def search(self, query: str, *, k: int = 5) -> list[dict[str, Any]]:
        q = query.lower().strip()
        scored: list[tuple[int, Document]] = []
        for d in self.docs.values():
            score = 0
            for kw in d.keywords:
                if kw.lower() in q:
                    score += 2
            for token in q.split():
                if token and token in d.title.lower():
                    score += 2
                if token and token in d.content.lower():
                    score += 1
            if score > 0:
                scored.append((score, d))
        scored.sort(key=lambda x: (-x[0], x[1].url))
        return [
            {"title": d.title, "url": d.url, "snippet": d.content[:120]}
            for _, d in scored[:k]
        ]


# --------------------------------------------------------------------------- #
# Tool schemas (Anthropic shape)                                               #
# --------------------------------------------------------------------------- #


WEB_SEARCH = {
    "name": "web_search",
    "description": (
        "Search the research corpus for documents matching a free-text query. "
        "Returns up to 5 hits as a list of {title, url, snippet}."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "minLength": 2, "maxLength": 200},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
}


FETCH_DOCUMENT = {
    "name": "fetch_document",
    "description": (
        "Fetch the full text of a document by URL. Returns {url, title, content} "
        "on success or {error: 'not_found', url} when the URL is unknown."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "minLength": 1, "maxLength": 300},
        },
        "required": ["url"],
        "additionalProperties": False,
    },
}


RECORD_FINDING = {
    "name": "record_finding",
    "description": (
        "Record a single research finding for the current sub-question. "
        "Each finding has one claim, one citation URL (must come from a "
        "fetched/searched document), a confidence tier, and the source title."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "claim":         {"type": "string", "minLength": 4, "maxLength": 400},
            "citation_url":  {"type": "string", "minLength": 1, "maxLength": 300},
            "confidence":    {"type": "string", "enum": ["low", "medium", "high"]},
            "source_title":  {"type": "string", "maxLength": 200},
        },
        "required": ["claim", "citation_url", "confidence"],
        "additionalProperties": False,
    },
}


ALL_TOOLS = [WEB_SEARCH, FETCH_DOCUMENT, RECORD_FINDING]
TOOL_NAMES = frozenset(t["name"] for t in ALL_TOOLS)


# --------------------------------------------------------------------------- #
# Handlers                                                                     #
# --------------------------------------------------------------------------- #


@dataclass
class SubagentToolContext:
    corpus: Corpus
    sub_question_id: str
    findings: list[Finding] = field(default_factory=list)
    max_findings: int = 5


def handle_web_search(ctx: SubagentToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    query = payload.get("query", "")
    hits = ctx.corpus.search(query)
    return {"query": query, "hits": hits, "count": len(hits)}


def handle_fetch_document(ctx: SubagentToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    url = payload.get("url", "")
    doc = ctx.corpus.docs.get(url)
    if doc is None:
        return {"error": "not_found", "url": url}
    return {"url": doc.url, "title": doc.title, "content": doc.content}


def handle_record_finding(ctx: SubagentToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    if len(ctx.findings) >= ctx.max_findings:
        return {"error": "max_findings_exceeded", "max": ctx.max_findings}
    citation_url = str(payload.get("citation_url", ""))
    if citation_url not in ctx.corpus.docs:
        # Hard rule: only cite URLs known to the corpus.
        return {"error": "unknown_citation_url", "url": citation_url}
    f = Finding(
        sub_question_id=ctx.sub_question_id,
        claim=str(payload.get("claim", "")).strip(),
        citation_url=citation_url,
        confidence=payload.get("confidence", "medium"),
        source_title=str(payload.get("source_title", "") or ctx.corpus.docs[citation_url].title),
    )
    ctx.findings.append(f)
    return {"status": "recorded", "finding_id": f"{ctx.sub_question_id}-{len(ctx.findings)}"}


HANDLERS: dict[str, Callable[[SubagentToolContext, dict[str, Any]], dict[str, Any]]] = {
    "web_search": handle_web_search,
    "fetch_document": handle_fetch_document,
    "record_finding": handle_record_finding,
}


# --------------------------------------------------------------------------- #
# Seed corpus (used by tests + evals)                                          #
# --------------------------------------------------------------------------- #


def seed_corpus() -> Corpus:
    """A small, deterministic corpus covering a few exam-relevant topics."""
    docs = [
        Document(
            url="https://example.com/anthropic-tool-use",
            title="Claude tool use overview",
            content=(
                "Claude's tool-use API lets a model request that the host "
                "execute a named function. The model returns a tool_use "
                "block; the host runs the tool and returns a tool_result. "
                "Iterations continue until stop_reason becomes end_turn."
            ),
            keywords=("tool use", "tool_use", "stop_reason"),
        ),
        Document(
            url="https://example.com/agent-loops",
            title="Agent loops: design patterns",
            content=(
                "Bounded agent loops cap iterations, tokens, and wall time. "
                "Capability registries enforce per-session amount limits."
            ),
            keywords=("agent", "loop", "bounded", "iterations"),
        ),
        Document(
            url="https://example.com/multi-agent",
            title="Multi-agent orchestration",
            content=(
                "Lead-subagent systems decompose a query into sub-questions, "
                "spawn parallel subagents that run their own tool loops, then "
                "synthesise a single cited report."
            ),
            keywords=("multi-agent", "subagent", "research", "orchestration"),
        ),
        Document(
            url="https://example.com/citation-gate",
            title="Citation verification gates",
            content=(
                "A citation gate verifies every claim in a final report maps "
                "to a recorded finding URL. Uncited claims are rejected."
            ),
            keywords=("citation", "gate", "verification"),
        ),
        Document(
            url="https://example.com/cost-routing",
            title="Cost-aware model routing",
            content=(
                "Route trivial classification to haiku, bulk work to sonnet, "
                "and irreversible decisions to opus."
            ),
            keywords=("cost", "routing", "haiku", "sonnet", "opus"),
        ),
    ]
    c = Corpus()
    for d in docs:
        c.add(d)
    return c
