"""
Scoring + statistics for a completed (or in-progress) mock exam.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Sequence

from schema import Domain, Question


@dataclass(frozen=True)
class Answer:
    question_id: str
    chosen: str | None       # None = skipped
    is_correct: bool
    seconds: float           # elapsed seconds on this question


@dataclass
class MockResult:
    mock_name: str
    answers: list[Answer] = field(default_factory=list)

    # --- top-line ---------------------------------------------------------- #

    @property
    def total(self) -> int:
        return len(self.answers)

    @property
    def correct(self) -> int:
        return sum(1 for a in self.answers if a.is_correct)

    @property
    def skipped(self) -> int:
        return sum(1 for a in self.answers if a.chosen is None)

    @property
    def overall_pct(self) -> float:
        if self.total == 0:
            return 0.0
        return 100.0 * self.correct / self.total

    @property
    def passed(self) -> bool:
        """≥80% is the published cut score the README references."""

        return self.overall_pct >= 80.0

    # --- breakdowns -------------------------------------------------------- #

    def by_domain(self, questions: Sequence[Question]) -> Mapping[Domain, tuple[int, int, float]]:
        """Return {domain: (correct, total, pct)}."""

        index = {q.id: q for q in questions}
        buckets: dict[Domain, list[bool]] = {d: [] for d in Domain}
        for a in self.answers:
            q = index.get(a.question_id)
            if q is None:
                continue
            buckets[q.domain].append(a.is_correct)
        report: dict[Domain, tuple[int, int, float]] = {}
        for d, flags in buckets.items():
            total = len(flags)
            correct = sum(1 for f in flags if f)
            pct = (100.0 * correct / total) if total else 0.0
            report[d] = (correct, total, pct)
        return report

    def weakest_domain(self, questions: Sequence[Question]) -> Domain | None:
        """The domain with the lowest accuracy (ties broken by lowest enum value).

        Returns None when no answers have been recorded yet.
        """

        if not self.answers:
            return None
        report = self.by_domain(questions)
        scored = [(pct, total, d) for d, (_, total, pct) in report.items() if total > 0]
        if not scored:
            return None
        scored.sort(key=lambda row: (row[0], row[2].value))
        return scored[0][2]

    def slow_questions(
        self,
        questions: Sequence[Question],
        threshold_seconds: float = 90.0,
    ) -> list[str]:
        """IDs of questions where the user spent more than the threshold."""

        return [a.question_id for a in self.answers if a.seconds > threshold_seconds]

    # --- persistence ------------------------------------------------------- #

    def to_dict(self) -> dict:
        """Serialise to a JSON-safe dict for ``--save-session``.

        Versioned so future format changes can migrate cleanly. The
        schema is intentionally tiny — just enough to support
        ``--resume``, ``--review-wrong-only``, and ``--auto-quiz``.
        """

        return {
            "schema_version": 1,
            "mock_name": self.mock_name,
            "answers": [
                {
                    "question_id": a.question_id,
                    "chosen": a.chosen,
                    "is_correct": a.is_correct,
                    "seconds": a.seconds,
                }
                for a in self.answers
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MockResult":
        """Inverse of ``to_dict``. Raises on schema mismatch."""

        version = data.get("schema_version")
        if version != 1:
            raise ValueError(f"unsupported session schema_version: {version!r}")
        result = cls(mock_name=data["mock_name"])
        for a in data.get("answers", []):
            result.answers.append(
                Answer(
                    question_id=a["question_id"],
                    chosen=a["chosen"],
                    is_correct=bool(a["is_correct"]),
                    seconds=float(a["seconds"]),
                )
            )
        return result

    def wrong_question_ids(self) -> list[str]:
        """IDs of questions answered incorrectly (skips don't count as wrong)."""

        return [a.question_id for a in self.answers if a.chosen is not None and not a.is_correct]

    def answered_question_ids(self) -> set[str]:
        """IDs the user has already seen (answered OR explicitly skipped)."""

        return {a.question_id for a in self.answers}
