"""Citation checker — deterministic gate run after lead synthesis.

Rules enforced:

1. Every URL in any section's `citations` list must appear in the
   findings index (URL set).
2. Every section must have at least one citation (we don't allow
   uncited paragraphs in a research report).

We return the offending lists rather than raising — the caller decides
whether to fail the workflow or report partial success.
"""

from __future__ import annotations

from dataclasses import dataclass

from schemas import Finding, ReportDraft


@dataclass(frozen=True)
class CitationCheck:
    ok: bool
    uncited_urls: tuple[str, ...]       # cited in report but unknown to findings
    missing_sections: tuple[str, ...]   # section headings with zero citations


def verify(draft: ReportDraft, findings: tuple[Finding, ...]) -> CitationCheck:
    known_urls = {f.citation_url for f in findings}
    uncited: list[str] = []
    missing: list[str] = []
    for section in draft.sections:
        if not section.citations:
            missing.append(section.heading)
            continue
        for url in section.citations:
            if url not in known_urls and url not in uncited:
                uncited.append(url)
    return CitationCheck(
        ok=not uncited and not missing,
        uncited_urls=tuple(uncited),
        missing_sections=tuple(missing),
    )
