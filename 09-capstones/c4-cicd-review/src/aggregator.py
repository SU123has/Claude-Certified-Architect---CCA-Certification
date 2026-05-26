"""Aggregator: dedupe and order findings deterministically."""

from __future__ import annotations

from schemas import Finding, SEVERITY_RANK


def aggregate(findings_lists: list[list[Finding]]) -> tuple[Finding, ...]:
    """Flatten, dedupe, and sort findings.

    Sort key: (-severity_rank, file_path, line, category, message)
    — highest severity first, then alphabetical for stable diffs.
    """
    seen: dict[tuple, Finding] = {}
    for sub in findings_lists:
        for f in sub:
            key = f.dedupe_key()
            if key not in seen:
                seen[key] = f
    return tuple(
        sorted(
            seen.values(),
            key=lambda f: (
                -SEVERITY_RANK[f.severity],
                f.file_path,
                f.line,
                f.category,
                f.message,
            ),
        )
    )
