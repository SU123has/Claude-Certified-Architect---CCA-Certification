"""Deterministic conflict-resolution gate for contradictory findings.

Runs HOST-side after all subagents report and BEFORE synthesis.

Why this exists
---------------
Each `Finding` carries provenance (citation_url, confidence, source_title).
Two subagents researching the same sub_question can return findings that
contradict each other. The exam anti-pattern is "arbitrarily pick one or
average". The exam correct answer is "resolve based on reliability (the
provenance fields we already track)".

Policy (deterministic, no model call)
-------------------------------------
1. Group findings by `sub_question_id`.
2. A group has a *conflict* when it contains ≥2 findings with distinct
   `(citation_url, claim)` signatures. Identical duplicates are collapsed
   silently. Distinct URLs OR distinct claim text both trigger the gate —
   the host should not arbitrate which of several sources to trust on
   behalf of the model.
3. For each conflict, pick the winner:
   - Highest `confidence` (high > medium > low).
   - Tie on confidence  → lexicographically smallest `citation_url`.
   - Same confidence AND same URL but different claims (data bug) →
     `resolution="unresolved_tie"`, `winning_finding=None`, escalate.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal, Sequence

from schemas import Finding


Resolution = Literal["resolved_by_confidence", "unresolved_tie", "no_conflict"]

_CONFIDENCE_RANK = {"low": 1, "medium": 2, "high": 3}


@dataclass(frozen=True)
class Conflict:
    sub_question_id: str
    findings: tuple[Finding, ...]
    winning_finding: Finding | None
    resolution: Resolution
    reason: str


# --------------------------------------------------------------------------- #
# Detection                                                                    #
# --------------------------------------------------------------------------- #


def detect_conflicts(findings: Sequence[Finding]) -> tuple[Conflict, ...]:
    """Group by sub_question_id; emit a Conflict only where findings disagree.

    Disagreement = the group has ≥2 distinct (citation_url, claim) tuples.
    Groups with no conflict are NOT returned.
    """
    groups: dict[str, list[Finding]] = defaultdict(list)
    for f in findings:
        groups[f.sub_question_id].append(f)

    conflicts: list[Conflict] = []
    # Sort sub_question_ids for deterministic output ordering.
    for sqid in sorted(groups):
        group = tuple(groups[sqid])
        signatures = {(f.citation_url, f.claim) for f in group}
        if len(signatures) < 2:
            continue
        conflicts.append(Conflict(
            sub_question_id=sqid,
            findings=group,
            winning_finding=None,
            resolution="no_conflict",  # placeholder; resolve_conflicts overwrites
            reason=f"{len(signatures)} distinct (url, claim) signatures",
        ))
    return tuple(conflicts)


# --------------------------------------------------------------------------- #
# Resolution                                                                   #
# --------------------------------------------------------------------------- #


def _sort_key(f: Finding) -> tuple[int, str]:
    # Higher confidence first → negate rank so ascending sort yields winner first.
    return (-_CONFIDENCE_RANK.get(f.confidence, 0), f.citation_url)


def resolve_conflicts(conflicts: Sequence[Conflict]) -> tuple[Conflict, ...]:
    """Pick a winner per conflict using a deterministic policy."""
    resolved: list[Conflict] = []
    for c in conflicts:
        ordered = sorted(c.findings, key=_sort_key)
        top = ordered[0]
        runner_ups = ordered[1:]
        # Genuine tie: another finding has same confidence AND same URL
        # but different claim (data bug worth surfacing).
        true_ties = [
            r for r in runner_ups
            if r.confidence == top.confidence
            and r.citation_url == top.citation_url
            and r.claim != top.claim
        ]
        if true_ties:
            resolved.append(Conflict(
                sub_question_id=c.sub_question_id,
                findings=c.findings,
                winning_finding=None,
                resolution="unresolved_tie",
                reason=(
                    f"{1 + len(true_ties)} findings share confidence="
                    f"{top.confidence!r} and citation_url={top.citation_url!r} "
                    "with conflicting claims"
                ),
            ))
            continue
        resolved.append(Conflict(
            sub_question_id=c.sub_question_id,
            findings=c.findings,
            winning_finding=top,
            resolution="resolved_by_confidence",
            reason=(
                f"winner has confidence={top.confidence!r}; "
                f"tie-break on citation_url={top.citation_url!r}"
            ),
        ))
    return tuple(resolved)
