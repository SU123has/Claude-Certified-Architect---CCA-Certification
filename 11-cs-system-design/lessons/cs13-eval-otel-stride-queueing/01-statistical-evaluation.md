# CS13.1 — Statistical evaluation: kappa, McNemar, sample size

> Companion to M07-L7.1. The exam will ask you to reason about
> "is this difference real," "how many samples do I need," and
> "is my judge calibrated." Those are _statistical_ questions and
> you can't bluff them with vibes.

The whole point of an eval framework is to convert
"prompt v2 felt better" into a defensible _yes_ or _no_. The
trickle of statistics below is the smallest competent answer.

---

## 1. Inter-rater reliability: Cohen's kappa

### Why "raw agreement %" is misleading

Imagine two graders independently labeling 100 customer messages
as _spam_ / _not spam_. Each grades 95% as not-spam. They will
agree on roughly 90% of items **even if they're labeling
randomly.** Raw agreement (`p_o`) is mostly background.

**Cohen's kappa** strips out chance agreement:

$$
\kappa = \frac{p_o - p_e}{1 - p_e}
$$

- $p_o$: observed agreement = (matching items) / total
- $p_e$: expected agreement by chance = $\sum_k p^A_k \cdot p^B_k$
  for each category $k$, where $p^A_k$, $p^B_k$ are the marginal
  rates of rater A and B picking category $k$.

### Bench scale (Landis & Koch, 1977)

| κ           | Interpretation |
| ----------- | -------------- |
| < 0.20      | Slight         |
| 0.20 – 0.40 | Fair           |
| 0.40 – 0.60 | Moderate       |
| 0.60 – 0.80 | Substantial    |
| 0.80 – 1.00 | Almost perfect |

For LLM judges: **κ ≥ 0.6 vs human ground truth** is the
minimum usable bar. If human-vs-human is already < 0.7, the
rubric is the problem — fix that first.

### Variants

- **Weighted kappa** for ordinal outcomes (5-star scoring):
  partial credit for being close.
- **Fleiss' kappa** for ≥ 3 raters.
- **Krippendorff's alpha** for missing data and mixed scales.

---

## 2. Comparing two versions: McNemar's test

McNemar applies when:

- **Same examples** scored by **two systems**.
- **Binary outcome** per example (pass/fail, correct/incorrect).
- The outcomes are **paired** (you observe both systems on each
  example).

### Building the contingency table

|             | v2 pass | v2 fail |
| ----------- | ------- | ------- |
| **v1 pass** | a       | b       |
| **v1 fail** | c       | d       |

We discard `a` and `d` — those examples agree, they tell us
nothing about which version is better. We focus on disagreement:

- `b` = v1 won (v2 regressed).
- `c` = v2 won (v2 improved).

### The statistic

$$
\chi^2 = \frac{(b - c)^2}{b + c}, \quad df = 1
$$

Significant at α = 0.05 when **χ² > 3.84**. Direction: v2 better
if `c > b`.

**Continuity correction** for small samples (b+c < 25):

$$
\chi^2 = \frac{(|b - c| - 1)^2}{b + c}
$$

### Why exactly this test, exactly here

Most generalist developers reach for an A/B-style two-proportion
z-test. That **ignores pairing.** Pairing has huge power — you
control for the difficulty of each example. McNemar is to paired
binary outcomes what the paired t-test is to paired continuous
outcomes.

---

## 3. Power & sample size

You can also misread results from **too few samples.** Rough
guide for detecting absolute lift Δ at α = 0.05, power 0.8, in
McNemar-style paired binary comparisons:

| Δ to detect | ~Paired examples needed |
| ----------- | ----------------------- |
| 10%         | 80                      |
| 5%          | 300                     |
| 3%          | 500-700                 |
| 1%          | 4,000+                  |

Numbers depend on the rate of disagreement; if v1 and v2 mostly
agree, you need _more_ data because b+c stays small.

**Rule of thumb:** if your golden set is < 200 examples, you can
detect only large effects (≥ 10%). Anything smaller is noise.

### Wilson confidence intervals for a single proportion

Reporting "v2 is 87% accurate" without a CI is sloppy. For
accuracy $\hat p$ on $n$ examples:

$$
\text{Wilson CI} = \frac{\hat p + \frac{z^2}{2n}}{1 + \frac{z^2}{n}} \pm \frac{z}{1 + \frac{z^2}{n}} \sqrt{\frac{\hat p (1 - \hat p)}{n} + \frac{z^2}{4n^2}}
$$

With $z = 1.96$ for 95%. Wilson is much better than the naive
"normal approximation" at small n or extreme p.

---

## 4. The paired bootstrap (the practical alternative)

When you have a continuous score (e.g., judge mean) rather than
binary pass/fail, the bootstrap is the no-assumptions tool:

1. Compute observed difference $\bar d = \bar s_{v2} - \bar s_{v1}$.
2. Resample N example-pairs with replacement; recompute $\bar d^*$.
3. Repeat 10,000×.
4. 95% CI = 2.5th and 97.5th percentile of the bootstrap distribution.
5. p-value ≈ fraction of bootstrap differences with opposite sign.

This handles ordinal rubric scores, distributions with outliers,
and non-binary metrics. **When in doubt, bootstrap.**

---

## 5. Multiple comparisons

If you slice by 10 sub-populations and look for _any_ significant
regression, at α = 0.05 you'll find a "significant" regression
with probability ~ 1 − 0.95¹⁰ ≈ 40% **even if v2 is identical to
v1.**

Fix one of:

- **Bonferroni:** divide α by number of comparisons.
  Conservative.
- **Holm-Bonferroni:** less conservative, sorted p-values.
- **Benjamini-Hochberg FDR:** controls false discovery rate, not
  family-wise error. Better when you have many slices and care
  about _which_ slices regressed, not just whether any did.

The exam will not ask you to compute these, but it will ask
**you to know they exist** when you slice many ways.

---

## Worked example: end-to-end

You build a customer-intent classifier. v1 baseline → v2 with a
new prompt. Run both on the same 600-example golden set:

|             | v2 pass | v2 fail |
| ----------- | ------- | ------- |
| **v1 pass** | 478     | 12      |
| **v1 fail** | 34      | 76      |

- Disagreements: b = 12, c = 34, b + c = 46.
- $\chi^2 = (34-12)^2 / 46 = 484 / 46 ≈ 10.52$. **Significant**
  (> 3.84). Direction: v2 better.
- v1 accuracy: 490/600 = 81.7%. v2 accuracy: 512/600 = 85.3%.
- Wilson 95% CI for difference (3.6 ppts): roughly ± 1.7 ppts.

**Ship decision:** ship v2 — significant improvement, CI
excludes 0. Then run **per-slice McNemar** for each intent
category (with Bonferroni adjustment over 5 intents → α/5 =
0.01) to confirm no slice regressed silently.

That's a competent eval write-up. Anything shorter is hand-waving.

---

## Key takeaways

1. **Raw agreement % is misleading; use kappa.** Kappa target for
   LLM judges: ≥ 0.6 vs human.
2. **Paired comparisons use McNemar.** χ² > 3.84 for p < 0.05.
   Continuity correction below b+c < 25.
3. **Below ~300 paired examples**, you can only detect large
   effects (~ 5%+).
4. **Always report CIs** (Wilson for proportions; bootstrap for
   means).
5. **Slicing → multiple comparisons → adjust** (Bonferroni or BH).

→ This is the math behind every "we shipped v2" decision.
