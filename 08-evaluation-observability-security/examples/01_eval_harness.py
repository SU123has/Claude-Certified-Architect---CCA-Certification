"""Example 01 — Eval harness (Lesson 7.1).

A minimum-viable eval harness with:

- A golden-set runner.
- Deterministic + LLM-as-judge scorers.
- Cohen's kappa for judge-vs-human agreement.
- McNemar's test for paired version comparisons.

The LLM judge is represented by an `LLMPort` from
`lib.anthropic_client` so tests inject `FakeClaudeClient`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from lib.anthropic_client import LLMPort, ScriptedResponse, ToolUseBlock


# --------------------------------------------------------------------------- #
# Dataset & runner                                                             #
# --------------------------------------------------------------------------- #


@dataclass
class GoldenExample:
    id: str
    inputs: dict[str, Any]
    expected: Any
    slice: str = "default"


@dataclass
class RunResult:
    example_id: str
    output: Any
    passed: bool
    score: float = 0.0       # 0..1 for graded cases
    judge_rationale: str = ""
    slice: str = "default"


Predictor = Callable[[dict[str, Any]], Any]
Scorer = Callable[[Any, Any], "ScoreOutcome"]


@dataclass
class ScoreOutcome:
    passed: bool
    score: float = 0.0
    rationale: str = ""


def run_eval(
    dataset: list[GoldenExample],
    predictor: Predictor,
    scorer: Scorer,
) -> list[RunResult]:
    """Apply predictor → scorer to each example. No statistics here."""
    results: list[RunResult] = []
    for ex in dataset:
        out = predictor(ex.inputs)
        outcome = scorer(out, ex.expected)
        results.append(
            RunResult(
                example_id=ex.id,
                output=out,
                passed=outcome.passed,
                score=outcome.score,
                judge_rationale=outcome.rationale,
                slice=ex.slice,
            )
        )
    return results


# --------------------------------------------------------------------------- #
# Aggregation                                                                  #
# --------------------------------------------------------------------------- #


@dataclass
class EvalSummary:
    n: int
    pass_count: int
    pass_rate: float
    mean_score: float
    by_slice: dict[str, "EvalSummary"] = field(default_factory=dict)


def summarize(results: list[RunResult]) -> EvalSummary:
    n = len(results)
    pass_count = sum(1 for r in results if r.passed)
    mean_score = (sum(r.score for r in results) / n) if n else 0.0
    by_slice: dict[str, EvalSummary] = {}
    slice_names = sorted({r.slice for r in results})
    for s in slice_names:
        bucket = [r for r in results if r.slice == s]
        if bucket and s != "__overall__":
            by_slice[s] = summarize_slice(bucket)
    return EvalSummary(
        n=n,
        pass_count=pass_count,
        pass_rate=(pass_count / n) if n else 0.0,
        mean_score=mean_score,
        by_slice=by_slice,
    )


def summarize_slice(results: list[RunResult]) -> EvalSummary:
    """Same as `summarize` but without recursing into sub-slices."""
    n = len(results)
    pass_count = sum(1 for r in results if r.passed)
    mean = (sum(r.score for r in results) / n) if n else 0.0
    return EvalSummary(
        n=n,
        pass_count=pass_count,
        pass_rate=(pass_count / n) if n else 0.0,
        mean_score=mean,
    )


# --------------------------------------------------------------------------- #
# Deterministic scorers                                                        #
# --------------------------------------------------------------------------- #


def exact_match(actual: Any, expected: Any) -> ScoreOutcome:
    ok = actual == expected
    return ScoreOutcome(passed=ok, score=1.0 if ok else 0.0)


def contains_all(actual: str, expected: list[str]) -> ScoreOutcome:
    a = actual.lower()
    missing = [e for e in expected if e.lower() not in a]
    return ScoreOutcome(
        passed=not missing,
        score=1.0 - (len(missing) / max(len(expected), 1)),
        rationale=("ok" if not missing else f"missing: {missing}"),
    )


# --------------------------------------------------------------------------- #
# LLM-as-judge                                                                 #
# --------------------------------------------------------------------------- #


JUDGE_SCHEMA: dict[str, Any] = {
    "name": "judge_response",
    "description": (
        "Score a candidate response on three rubric dimensions, list any "
        "policy violations, and emit an overall pass/fail verdict. Use the "
        "scale 1-5 for each dimension."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["faithfulness", "completeness", "tone", "verdict", "rationale"],
        "properties": {
            "faithfulness": {"type": "integer", "minimum": 1, "maximum": 5},
            "completeness": {"type": "integer", "minimum": 1, "maximum": 5},
            "tone": {"type": "integer", "minimum": 1, "maximum": 5},
            "violations": {
                "type": "array",
                "items": {"type": "string", "maxLength": 80},
                "maxItems": 10,
            },
            "verdict": {"type": "string", "enum": ["pass", "fail"]},
            "rationale": {"type": "string", "minLength": 1, "maxLength": 400},
        },
    },
}


@dataclass
class JudgeVerdict:
    faithfulness: int
    completeness: int
    tone: int
    violations: list[str]
    verdict: Literal["pass", "fail"]
    rationale: str

    @property
    def mean_score(self) -> float:
        return (self.faithfulness + self.completeness + self.tone) / 3.0


def llm_judge(
    *,
    client: LLMPort,
    judge_model: str,
    rubric_system: str,
    question: str,
    candidate: str,
    reference: str | None = None,
) -> JudgeVerdict:
    """Force a structured-output judge call. Raises on malformed responses."""
    user = f"Question:\n{question}\n\nCandidate answer:\n{candidate}"
    if reference:
        user += f"\n\nReference:\n{reference}"
    msg = client.messages.create(
        model=judge_model,
        max_tokens=1024,
        temperature=0.0,
        system=rubric_system,
        tools=[JUDGE_SCHEMA],
        tool_choice={"type": "tool", "name": "judge_response"},
        messages=[{"role": "user", "content": user}],
    )
    if msg.stop_reason != "tool_use" or not msg.tool_uses:
        raise RuntimeError(f"judge did not call the tool (stop={msg.stop_reason!r})")
    data = msg.tool_uses[0].input
    return JudgeVerdict(
        faithfulness=int(data["faithfulness"]),
        completeness=int(data["completeness"]),
        tone=int(data["tone"]),
        violations=list(data.get("violations", [])),
        verdict=data["verdict"],
        rationale=data["rationale"],
    )


# --------------------------------------------------------------------------- #
# Statistical tests                                                            #
# --------------------------------------------------------------------------- #


def cohens_kappa(rater_a: list[Any], rater_b: list[Any]) -> float:
    """Cohen's kappa for two raters on the same items.

    Returns kappa ∈ [-1, 1]. Higher = better agreement. By convention,
    if observed == expected (no disagreement variance), returns 1.0.
    """
    if len(rater_a) != len(rater_b):
        raise ValueError("rater lists must be the same length")
    n = len(rater_a)
    if n == 0:
        raise ValueError("at least one observation required")

    categories = sorted(set(rater_a) | set(rater_b))
    # Observed agreement.
    agree = sum(1 for a, b in zip(rater_a, rater_b) if a == b)
    p_o = agree / n

    # Expected agreement by chance.
    p_e = 0.0
    for c in categories:
        pa = sum(1 for x in rater_a if x == c) / n
        pb = sum(1 for x in rater_b if x == c) / n
        p_e += pa * pb

    if p_e >= 1.0:    # perfect chance agreement; all same category
        return 1.0 if p_o >= 1.0 else 0.0
    return (p_o - p_e) / (1.0 - p_e)


def kappa_quality(k: float) -> str:
    if k < 0.20:
        return "slight"
    if k < 0.40:
        return "fair"
    if k < 0.60:
        return "moderate"
    if k < 0.80:
        return "substantial"
    return "almost_perfect"


@dataclass
class McNemarResult:
    b: int            # v1 pass, v2 fail
    c: int            # v1 fail, v2 pass
    chi_square: float
    significant_at_05: bool
    direction: Literal["v2_better", "v1_better", "tie"]
    note: str = ""


def mcnemar_paired(
    v1_passed: list[bool], v2_passed: list[bool]
) -> McNemarResult:
    """McNemar's test for paired binary outcomes.

    Returns chi-square, whether p < 0.05 (chi² > 3.84 with df=1), and
    which version was better.
    """
    if len(v1_passed) != len(v2_passed):
        raise ValueError("lists must be the same length")
    b = sum(1 for a, b_ in zip(v1_passed, v2_passed) if a and not b_)
    c = sum(1 for a, b_ in zip(v1_passed, v2_passed) if not a and b_)

    if b + c == 0:
        return McNemarResult(b=b, c=c, chi_square=0.0,
                              significant_at_05=False, direction="tie",
                              note="no disagreements")
    if b + c < 25:
        # Use continuity-corrected form for small samples.
        chi2 = ((abs(b - c) - 1) ** 2) / (b + c)
        note = "continuity-corrected (b+c<25)"
    else:
        chi2 = ((b - c) ** 2) / (b + c)
        note = "standard"

    sig = chi2 > 3.84
    if not sig:
        direction = "tie"
    else:
        direction = "v2_better" if c > b else "v1_better"
    return McNemarResult(b=b, c=c, chi_square=chi2,
                          significant_at_05=sig, direction=direction,
                          note=note)


# --------------------------------------------------------------------------- #
# Helpers for tests / examples                                                 #
# --------------------------------------------------------------------------- #


def make_judge_response(
    *,
    faithfulness: int = 5,
    completeness: int = 5,
    tone: int = 5,
    verdict: Literal["pass", "fail"] = "pass",
    violations: list[str] | None = None,
    rationale: str = "looks fine",
) -> ScriptedResponse:
    """Build a `ScriptedResponse` that emits a JUDGE_SCHEMA tool call."""
    return ScriptedResponse(
        content=[
            ToolUseBlock(
                id="judge-1",
                name="judge_response",
                input={
                    "faithfulness": faithfulness,
                    "completeness": completeness,
                    "tone": tone,
                    "violations": violations or [],
                    "verdict": verdict,
                    "rationale": rationale,
                },
            )
        ]
    )
