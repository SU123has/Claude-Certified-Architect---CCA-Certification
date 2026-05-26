"""
Interactive + scriptable mock-exam runner.

Usage from the workspace root:

    python -m runner --mock 1
    python -m runner --mock 2 --timed 90
    python -m runner --mock 3 --explanations

When `--script` is provided (path to a JSON list of {qid, chosen} entries), the
runner is non-interactive — used by tests to verify scoring + breakdowns.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

from schema import Domain, Question, VALID_OPTION_KEYS, assert_mock_shape
from stats import Answer, MockResult


# --------------------------------------------------------------------------- #
# Question filtering — drives --review-wrong-only / --auto-quiz / --resume.   #
# --------------------------------------------------------------------------- #


def filter_review_wrong_only(
    questions: Sequence[Question], prior: MockResult
) -> list[Question]:
    """Keep only the questions the user got wrong in ``prior``.

    Property: ``len(out) == len(prior.wrong_question_ids())`` (modulo ids
    that aren't in the question bank anymore — a defensive intersection).
    """

    wrong = set(prior.wrong_question_ids())
    return [q for q in questions if q.id in wrong]


def filter_auto_quiz_domain(
    questions: Sequence[Question], prior: MockResult, domain: Domain
) -> list[Question]:
    """Keep only questions in ``domain``. Used by ``--auto-quiz weakest-domain``."""

    return [q for q in questions if q.domain == domain]


def filter_resume(
    questions: Sequence[Question], prior: MockResult
) -> list[Question]:
    """Drop questions already attempted in ``prior`` (answered or skipped)."""

    seen = prior.answered_question_ids()
    return [q for q in questions if q.id not in seen]


# --------------------------------------------------------------------------- #
# Mock loading                                                                #
# --------------------------------------------------------------------------- #


def load_mock(mock_number: int) -> tuple[str, list[Question]]:
    """Import `bank.MOCK_N` and return (name, questions)."""

    if mock_number not in (1, 2, 3):
        raise ValueError(f"mock_number must be 1, 2, or 3 (got {mock_number})")
    import bank

    questions = getattr(bank, f"MOCK_{mock_number}")
    name = f"mock-{mock_number}"
    problems = assert_mock_shape(name, questions)
    if problems:
        raise AssertionError("\n".join(problems))
    return name, list(questions)


# --------------------------------------------------------------------------- #
# Pluggable I/O                                                               #
# --------------------------------------------------------------------------- #


@dataclass
class Prompter:
    """All I/O lives here so tests can inject a scripted prompter."""

    ask: Callable[[Question], str | None]
    say: Callable[[str], None]
    clock: Callable[[], float]


def stdin_ask(question: Question) -> str | None:
    print()
    print(f"[{question.id} | D{question.domain.value} {question.domain.name}]")
    print(question.stem)
    for key in VALID_OPTION_KEYS:
        print(f"  {key}. {question.options[key]}")
    while True:
        raw = input("answer (A/B/C/D, blank = skip, q = quit): ").strip().upper()
        if raw == "":
            return None
        if raw == "Q":
            raise KeyboardInterrupt
        if raw in VALID_OPTION_KEYS:
            return raw
        print(f"  -> please enter one of {', '.join(VALID_OPTION_KEYS)} (or blank/q)")


def stdout_say(text: str) -> None:
    print(text)


def make_stdio_prompter() -> Prompter:
    return Prompter(ask=stdin_ask, say=stdout_say, clock=time.monotonic)


# --------------------------------------------------------------------------- #
# Core loop                                                                   #
# --------------------------------------------------------------------------- #


def run_mock(
    questions: Sequence[Question],
    prompter: Prompter,
    mock_name: str,
    timed_seconds: int | None = None,
    show_explanations: bool = False,
) -> MockResult:
    result = MockResult(mock_name=mock_name)
    start = prompter.clock()
    for q in questions:
        q_start = prompter.clock()
        if timed_seconds is not None and (q_start - start) >= timed_seconds:
            prompter.say(f"[time] hit the {timed_seconds}s budget — auto-skipping remaining.")
            chosen: str | None = None
            seconds = 0.0
        else:
            chosen = prompter.ask(q)
            seconds = prompter.clock() - q_start
        is_correct = chosen == q.correct
        result.answers.append(
            Answer(question_id=q.id, chosen=chosen, is_correct=is_correct, seconds=seconds)
        )
        if show_explanations:
            verdict = "correct" if is_correct else f"wrong — answer is {q.correct}"
            prompter.say(f"[{q.id}] {verdict}. {q.explanation}")
    return result


# --------------------------------------------------------------------------- #
# Reporting                                                                   #
# --------------------------------------------------------------------------- #


def format_report(result: MockResult, questions: Sequence[Question]) -> str:
    lines: list[str] = []
    lines.append(f"== {result.mock_name} ==")
    lines.append(
        f"score: {result.correct}/{result.total} "
        f"({result.overall_pct:.1f}%) | skipped {result.skipped} | "
        f"{'PASS (>=80%)' if result.passed else 'FAIL (<80%)'}"
    )
    lines.append("")
    lines.append("by domain:")
    for domain, (correct, total, pct) in result.by_domain(questions).items():
        bar = "█" * int(round(pct / 5)) + "·" * (20 - int(round(pct / 5)))
        lines.append(f"  D{domain.value} {domain.name:<13} {correct:>2}/{total:<2}  {pct:5.1f}%  {bar}")
    weakest = result.weakest_domain(questions)
    if weakest is not None:
        lines.append("")
        lines.append(f"weakest domain: D{weakest.value} {weakest.name}")
    slow = result.slow_questions(questions)
    if slow:
        lines.append(f"slow questions (>90s): {', '.join(slow)}")
    wrong = [a.question_id for a in result.answers if not a.is_correct and a.chosen is not None]
    if wrong:
        lines.append("")
        lines.append("review wrong answers:")
        for qid in wrong:
            lines.append(f"  - {qid}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Scripted prompter (for tests / non-interactive runs)                        #
# --------------------------------------------------------------------------- #


def scripted_prompter(
    script: Mapping[str, str | None],
    seconds_per_question: float = 1.0,
) -> Prompter:
    """script: {question_id: chosen_letter_or_None}.  Unknown ids -> skip."""

    times = iter(range(10_000_000))  # monotonic counter

    def _clock() -> float:
        # Advance by seconds_per_question on each call so question elapsed
        # times are predictable in tests.
        return next(times) * seconds_per_question / 2.0

    def _ask(q: Question) -> str | None:
        return script.get(q.id)

    def _say(_msg: str) -> None:
        return None

    return Prompter(ask=_ask, say=_say, clock=_clock)


# --------------------------------------------------------------------------- #
# CLI                                                                         #
# --------------------------------------------------------------------------- #


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="runner", description="CCA mock-exam runner")
    parser.add_argument("--mock", type=int, choices=(1, 2, 3), required=True)
    parser.add_argument(
        "--timed",
        type=int,
        metavar="SECONDS",
        help="Total exam budget; remaining questions auto-skip when exhausted.",
    )
    parser.add_argument(
        "--explanations",
        action="store_true",
        help="Print the explanation after each answer (untimed practice mode).",
    )
    parser.add_argument(
        "--script",
        type=Path,
        help="Non-interactive run: JSON file of {qid: choice}.",
    )
    parser.add_argument(
        "--save-session",
        type=Path,
        metavar="PATH",
        help="After the run, write the result to PATH for later --resume / --review-wrong-only.",
    )
    parser.add_argument(
        "--resume",
        type=Path,
        metavar="PATH",
        help="Load a saved session and continue with only the un-attempted questions.",
    )
    parser.add_argument(
        "--review-wrong-only",
        type=Path,
        metavar="PATH",
        help="Load a saved session and replay ONLY the questions previously answered wrong.",
    )
    parser.add_argument(
        "--auto-quiz",
        choices=("weakest-domain",),
        metavar="MODE",
        help=(
            "Re-quiz a subset of the mock based on a prior session. "
            "Requires --resume or --review-wrong-only to point at the prior session. "
            "Currently supports: 'weakest-domain'."
        ),
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    # --- mutual-exclusion sanity (replaces multiple cross-arg ``required``s). #
    filter_flags = sum(
        1 for f in (args.resume, args.review_wrong_only) if f is not None
    )
    if filter_flags > 1:
        print("error: --resume and --review-wrong-only are mutually exclusive.", file=sys.stderr)
        return 2
    if args.auto_quiz and filter_flags == 0:
        print(
            "error: --auto-quiz requires --resume PATH or --review-wrong-only PATH "
            "to point at the prior session.",
            file=sys.stderr,
        )
        return 2

    name, questions = load_mock(args.mock)

    # --- load prior session if any ---------------------------------------- #
    prior: MockResult | None = None
    prior_path: Path | None = args.resume or args.review_wrong_only
    if prior_path is not None:
        try:
            prior = MockResult.from_dict(json.loads(prior_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError) as e:
            print(f"error: could not load prior session from {prior_path}: {e}", file=sys.stderr)
            return 2
        if prior.mock_name != name:
            print(
                f"error: prior session is for {prior.mock_name!r}, "
                f"but --mock points at {name!r}.",
                file=sys.stderr,
            )
            return 2

    # --- apply filters in a deterministic order --------------------------- #
    if args.review_wrong_only is not None and prior is not None:
        questions = filter_review_wrong_only(questions, prior)
    elif args.resume is not None and prior is not None:
        questions = filter_resume(questions, prior)

    if args.auto_quiz == "weakest-domain" and prior is not None:
        weakest = prior.weakest_domain(list(questions) or load_mock(args.mock)[1])
        if weakest is not None:
            questions = filter_auto_quiz_domain(questions, prior, weakest)

    if not questions:
        print(
            "[runner] nothing to do — the selected filter produced 0 questions.",
            file=sys.stderr,
        )
        return 0

    if args.script:
        script_data = json.loads(args.script.read_text(encoding="utf-8"))
        if not isinstance(script_data, dict):
            print("error: --script JSON must be a {qid: choice} object.", file=sys.stderr)
            return 2
        prompter = scripted_prompter(script_data)
    else:
        prompter = make_stdio_prompter()

    try:
        result = run_mock(
            questions,
            prompter,
            mock_name=name,
            timed_seconds=args.timed,
            show_explanations=args.explanations,
        )
    except KeyboardInterrupt:
        print("\n[interrupted — partial results below]")
        result = MockResult(mock_name=name)  # empty

    if args.save_session is not None:
        try:
            args.save_session.write_text(
                json.dumps(result.to_dict(), indent=2), encoding="utf-8"
            )
            print(f"[runner] session saved to {args.save_session}")
        except OSError as e:
            print(f"warning: could not save session to {args.save_session}: {e}", file=sys.stderr)

    print()
    print(format_report(result, questions))
    return 0 if result.passed else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
