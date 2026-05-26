# Lesson 7.1 — Evaluation harnesses & LLM-as-judge

**Spans exam domains 1–5.** Cross-cutting.

> **Scenario (predict before reading).** You ship a customer-service
> agent. After two months in production, a stakeholder asks: "is the
> new prompt version better than the old one?" You open your eval
> notebook, run both versions on 50 examples, count "looks good" by
> eye, declare the new prompt a 4% win, and ship it. Three days later
> CSAT drops. What did you do wrong, and what should the eval have
> looked like? _Answer at the bottom._

---

## 1. Why "I tested it on a few examples" is not an eval

There are three kinds of "we tested it":

1. **Vibes-based** — you tried a handful of cases and the outputs
   "looked good." Cannot detect regressions; cannot compare
   versions; cannot defend in audit.
2. **Golden-set** — you have a fixed dataset of inputs with
   expected outputs (or pass/fail predicates), and you run every
   change against it. **This is the minimum viable eval.**
3. **Stratified golden + production telemetry + drift monitoring**
   — golden covers known cases; sampled production traffic
   surfaces unknowns; drift metrics catch slow degradation. This
   is what mature systems look like.

The exam tests #2 and #3. Vibes-based is the wrong answer.

## 2. The anatomy of a real eval harness

A minimum eval harness has six parts:

| Part                 | Purpose                                                       |
| -------------------- | ------------------------------------------------------------- |
| **Golden dataset**   | Inputs + ground truth or pass/fail predicates                 |
| **Runner**           | Calls the system under test on each input                     |
| **Scorer**           | Compares output to ground truth; returns 0/1 or a real number |
| **Aggregator**       | Computes overall metrics (accuracy, F1, etc.)                 |
| **Statistical test** | Is the new version's improvement real or noise?               |
| **Report**           | Per-example diffs + summary, archived per run                 |

Half the failures in production AI come from skipping the
**statistical test**. A 4% improvement on 50 examples is
**within noise**. You don't know whether the new prompt is
better.

## 3. Scoring: deterministic checks before LLM-as-judge

The eval-design instinct should always be: **can I write a
deterministic check?**

| Check type           | Use for                                              |
| -------------------- | ---------------------------------------------------- |
| Exact match          | Classification labels, IDs, fixed-vocab answers      |
| Regex / structural   | JSON schema validity, citation tag presence          |
| Numerical comparison | Sums, dates, money fields (with tolerance)           |
| Substring / contains | "Did the answer mention the right policy?"           |
| Set / multi-label F1 | "Did the answer extract the right entities?"         |
| LLM-as-judge         | Open-ended quality (helpfulness, faithfulness, tone) |

LLM-as-judge is the **last resort**, not the first. It's slower,
costlier, and has its own failure modes (next section).

## 4. LLM-as-judge done right

When the output is open-ended ("did the agent give a helpful,
faithful, well-structured answer?"), you need a model to judge it.
The two traps:

### Trap 1 — Self-preference / self-agreement

A model judging its own output rates itself higher than it rates
others. Even Claude judging Claude is biased. **Use a different
model (or family) as judge from the one being evaluated**, or use
multiple judges and report agreement.

### Trap 2 — Position bias

Given two candidates A and B in a pairwise comparison, the judge
will prefer whichever came first (or last, depending on the
model). **Always randomize order and re-score both orderings;
report the agreement rate.**

### The right pattern: structured judge with calibration

```
1. Judge produces a STRUCTURED verdict (tool call), not free text:
     {
       "rubric_scores": {"faithfulness": 4, "completeness": 3, "tone": 5},
       "violations":    ["unsupported_claim"],
       "verdict":       "fail",
       "rationale":     "..."
     }
2. The rubric is FIXED and version-controlled.
3. Each scoring dimension is a 1-5 ordinal, NOT a free-text label.
4. Calibrate the judge on a small human-labeled set first:
     - Run judge on 50 examples humans have labeled.
     - Compute Cohen's kappa between judge and humans.
     - If kappa < 0.6, your judge prompt isn't reliable yet.
5. Re-calibrate every time you change the rubric.
```

A judge whose human-agreement is unknown is **a number generator,
not a measurement**.

## 5. Inter-rater reliability: Cohen's kappa

When two raters (human-vs-human, human-vs-judge, or judge-vs-judge)
classify the same items, raw agreement isn't enough — random
agreement is non-trivial. **Cohen's kappa** corrects for chance:

$$
\kappa = \frac{p_o - p_e}{1 - p_e}
$$

Where $p_o$ is observed agreement and $p_e$ is expected agreement
by chance. Interpretation:

| κ           | Quality        |
| ----------- | -------------- |
| < 0.20      | Slight / poor  |
| 0.20 – 0.40 | Fair           |
| 0.40 – 0.60 | Moderate       |
| 0.60 – 0.80 | Substantial    |
| 0.80 – 1.00 | Almost perfect |

**Operational rule:** any LLM-judge with κ ≥ 0.6 against a
human-labeled set is usable for relative comparisons. Below that,
fix the rubric or use a different judge model.

> **CS adjacency — measurement theory.** Raw accuracy is the eval
> equivalent of "lines covered" — it doesn't tell you whether the
> measurement itself is **reliable**. Kappa is to inter-rater
> agreement what **test–retest reliability** is to a survey
> instrument and what **flake-rate** is to a CI test suite: a
> meta-measurement that tells you whether the _instrument_ (the
> judge prompt, the rubric, the human labellers) is stable enough
> to trust downstream numbers from. Other related measures you'll
> see in the wild: **Fleiss' kappa** (3+ raters), **Krippendorff's
> alpha** (missing data, ordinal/interval scales), and
> **intraclass correlation** (continuous scores). For binary
> labels with two raters, Cohen's kappa is the right hammer.

> **Exam rule of thumb.** If a question describes an LLM-as-judge
> pipeline without mentioning human calibration or kappa, the
> right answer almost always involves _measuring judge agreement
> first_ — before trusting any score it emits. "Ship the v2
> prompt because the judge says it's better" with κ unknown is
> always a distractor.

## 6. Comparing two versions: McNemar's test

Common mistake: "v2 scored 78%, v1 scored 75%, ship v2." This
ignores **paired sampling** — v1 and v2 ran on the same examples,
so you should compare _per-example_, not aggregate.

**McNemar's test** is the right statistic for paired binary
outcomes:

$$
\chi^2 = \frac{(b - c)^2}{b + c}
$$

Where:

- $b$ = examples where v1 passed but v2 failed
- $c$ = examples where v2 passed but v1 failed

(Cells where both pass or both fail don't contribute.)

If $\chi^2 > 3.84$, the difference is significant at $p < 0.05$.
For small samples ($b + c < 25$), use the binomial exact form.

**Rule of thumb:** if $b + c < 10$, you don't have enough
disagreements to declare a winner. Collect more eval data.

## 7. The eval dataset itself is a product

Five rules:

1. **Version control it.** Eval data is code; it gets PRs.
2. **Stratify it.** Common cases + rare cases + adversarial cases
   in separate slices. Report metrics per slice.
3. **Grow it from production.** Every novel failure that escapes
   to users becomes a regression test next week.
4. **Don't leak it into training.** If you fine-tune later, the
   eval set must remain held-out.
5. **Maintain a "frozen golden" alongside a "living golden."**
   The frozen one is the same dataset month-over-month for trend
   detection; the living one absorbs new cases.

Skipping (3) is the biggest organizational failure. Every
escaped incident is free, high-signal eval data.

## 8. Putting it together: the eval loop

```mermaid
graph LR
    A[Golden dataset<br/>stratified] --> B[Runner]
    B --> C[Deterministic scorer<br/>where possible]
    B --> D[LLM judge<br/>with calibration]
    C --> E[Per-example results]
    D --> E
    E --> F[Aggregator]
    F --> G[McNemar vs baseline]
    G --> H{p < 0.05<br/>and slice-wins?}
    H -- yes --> I[Promote]
    H -- no --> J[Iterate or collect more data]
    K[Production telemetry] --> A
```

Every promotion goes through this loop. Every "the new prompt
feels better" claim that doesn't is **vibes-driven engineering**.

---

> **Mini-exercise (do before reading on).** Open [exercises/README.md](../exercises/README.md#e71) and try E7.1.

> **Copilot drill.** Ask Copilot: _"I want to A/B-test two prompt
> versions for a classification agent. Walk me through the
> statistical procedure: sample size, paired vs unpaired test,
> what to report. Include the answer for when the per-example
> output is open-ended text rather than a label."_ Compare its
> answer to McNemar (paired binary) and to mean-difference
> bootstrap (paired continuous). Where Copilot hand-waves, you
> should be specific.

> **Scenario answer.** The mistakes: (1) no statistical test — a
> 4% delta on 50 examples is well within noise; (2) "looks good
> by eye" is not a metric; (3) no production telemetry to detect
> the regression before stakeholders complained; (4) no slice
> reporting — the new prompt may have improved easy cases while
> degrading the hard ones that drive CSAT. The fix: a stratified
> golden set, deterministic scorers where possible + calibrated
> LLM-judge where not, McNemar's test on paired results, and a
> drift dashboard fed by production sampling.

## Key takeaways

- Vibes-based testing is not an eval. Build a golden set, score
  it, archive every run.
- Prefer deterministic scorers; use LLM-as-judge only when you
  must, and **calibrate it against humans** (target κ ≥ 0.6).
- Self-preference and position bias are real; mitigate with
  different judge model + order randomization.
- McNemar's test is the right statistic for paired binary
  comparisons; don't ship based on aggregate-only deltas.
- Stratify your golden set; grow it from production escapes;
  freeze a "trend" subset alongside the living one.
