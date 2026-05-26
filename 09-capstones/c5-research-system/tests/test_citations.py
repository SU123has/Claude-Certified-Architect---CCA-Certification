"""Tests for the citation checker."""

from __future__ import annotations

from citations import verify
from schemas import Finding, ReportDraft, ReportSection


def _draft(*sections) -> ReportDraft:
    return ReportDraft(question="q", summary="s", sections=tuple(sections))


def _section(citations: tuple[str, ...]) -> ReportSection:
    return ReportSection(heading="h", body="b", citations=citations)


def _finding(url: str) -> Finding:
    return Finding("Q1", "claim", url, "medium")


def test_verify_ok() -> None:
    draft = _draft(_section(("https://a",)))
    out = verify(draft, (_finding("https://a"),))
    assert out.ok and out.uncited_urls == () and out.missing_sections == ()


def test_verify_flags_uncited_url() -> None:
    draft = _draft(_section(("https://hallucinated",)))
    out = verify(draft, (_finding("https://a"),))
    assert not out.ok and "https://hallucinated" in out.uncited_urls


def test_verify_flags_missing_section() -> None:
    draft = _draft(_section(()))
    out = verify(draft, (_finding("https://a"),))
    assert not out.ok and "h" in out.missing_sections


def test_verify_dedupes_uncited() -> None:
    draft = _draft(
        _section(("https://x",)),
        _section(("https://x",)),
    )
    out = verify(draft, ())
    # Both sections cite https://x; uncited_urls list reports it once.
    assert out.uncited_urls.count("https://x") == 1


def test_verify_multiple_sections_each_must_have_citation() -> None:
    draft = _draft(
        _section(("https://a",)),
        _section(()),
    )
    out = verify(draft, (_finding("https://a"),))
    assert not out.ok and out.missing_sections == ("h",)
