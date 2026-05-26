# Lesson 6.4 — Human review: stratified sampling & field-level confidence

**Sub-lesson folded in:** 6.7 (human review: stratified sampling,
field-level confidence).

> **Scenario (predict before reading).** Your team runs a Claude-
> powered document-extraction pipeline: 5,000 invoices per day,
> 14 fields each (vendor, total, tax, due date, line items, …).
> Your QA team can review 200 documents per day. How do you pick
> _which_ 200 — and _which fields per document_ — to maximize the
> chance of catching errors before they reach downstream systems?
> _Answer at the bottom._

---

## 1. Human review is a budget problem

LLM extraction at scale is never 100% accurate. The question is
not "do we review?" but "how do we **allocate scarce review
capacity** to maximize defect detection per dollar?"

QA capacity is fixed (people-hours per day). Document volume is
large (thousands per day). Defect rate varies (1-10% depending on
field). Defect _cost_ varies (a wrong vendor name is a billing
incident; a wrong line-item description is cosmetic). The QA
allocation is an _optimization problem_, not a coin flip.

## 2. Why random sampling under-performs

The obvious approach: pick 200 documents uniformly at random.
Reasoning: "every document gets equal coverage." Wrong.

If 95% of documents are routine (same vendor, same template,
high model confidence), random sampling spends 95% of your QA
capacity on cases that are very unlikely to contain errors. The
5% of cases that matter — novel vendors, unusual layouts, low
model confidence — get only 5% of attention.

The math is unforgiving. With a 1% defect rate in the routine
bucket and 10% in the novel bucket:

- Random 200 samples → ~190 routine (1.9 defects found) + 10
  novel (1 defect found) = **~3 defects/day**.
- Stratified 200 samples (50 routine + 150 novel) → 50 routine
  (0.5 defects) + 150 novel (15 defects) = **~15 defects/day**.

**5× more defects caught for the same QA spend.** That's the
power of stratification.

## 3. Stratified sampling: the basic move

Partition the population into **strata** — disjoint groups
likely to have different defect rates — and sample from each
stratum with a rate proportional to its expected error rate.

```python
strata = {
    "novel_vendor":      {"size": 50,   "sample_rate": 0.50},   # 25 reviewed
    "low_confidence":    {"size": 200,  "sample_rate": 0.30},   # 60 reviewed
    "high_value":        {"size": 100,  "sample_rate": 0.40},   # 40 reviewed
    "routine":           {"size": 4650, "sample_rate": 0.015},  # 70 reviewed
}
# Total reviewed: 195, within budget of 200.
```

Strata that matter for extraction work:

| Stratum                                   | Why it's high-risk                                |
| ----------------------------------------- | ------------------------------------------------- |
| Novel vendor / template                   | First time seeing this layout → model uncertainty |
| Low confidence (any field)                | Model self-signaled doubt                         |
| High-value documents                      | Cost of error is large                            |
| Regulatory / tax fields                   | Compliance risk if wrong                          |
| Documents that triggered any tool failure | Tool retry → potential silent corruption          |
| Documents differing from peers (outliers) | Statistical anomaly                               |

The **routine** stratum is still sampled — at low rate — for two
reasons:

1. **Drift detection.** If the model starts making mistakes on
   routine cases, you want to notice.
2. **Audit defensibility.** "We reviewed at least N% of every
   class" is a policy you can document.

## 4. Field-level confidence (the second optimization)

Now the deeper move. Don't review _whole documents_; review
_specific fields per document_.

Have the extraction emit per-field confidence:

```json
{
  "vendor": { "value": "Acme Corp", "confidence": "high" },
  "total": { "value": "4250.00", "confidence": "high" },
  "tax": { "value": "382.50", "confidence": "medium" },
  "due_date": { "value": "2026-06-15", "confidence": "high" },
  "po_number": { "value": "PO-9182", "confidence": "low" }
}
```

Now your QA queue isn't "200 documents to review" — it's a
**field-level work queue**:

```
Doc-12847 → review fields: [po_number]
Doc-12848 → review fields: [tax]
Doc-12849 → review fields: [vendor, tax]    # high-value + low conf
Doc-12850 → review fields: [tax, po_number]
…
```

Reviewing one field takes ~20 seconds. Reviewing a whole
document takes ~3 minutes. **Field-level review is ~10× more
efficient** at catching defects per QA-minute spent.

## 5. Combining stratum + field

The full review-allocation algorithm:

```python
def build_review_queue(documents, qa_capacity_minutes):
    candidates = []
    for doc in documents:
        # 1. Document-level stratum decides INCLUSION priority.
        stratum_score = stratum_priority(doc)

        # 2. Field-level confidence decides WHICH fields per doc.
        fields_to_review = [
            f for f in doc.fields
            if f.confidence == "low"
            or (f.confidence == "medium" and is_high_stakes(f))
        ]
        if not fields_to_review:
            continue

        candidates.append({
            "doc_id": doc.id,
            "fields": fields_to_review,
            "priority": stratum_score * sum(field_risk(f) for f in fields_to_review),
            "estimated_minutes": 0.3 * len(fields_to_review),
        })

    # 3. Greedy knapsack: sort by priority/cost, take until budget exhausted.
    candidates.sort(key=lambda c: c["priority"] / c["estimated_minutes"], reverse=True)
    queue, used = [], 0
    for c in candidates:
        if used + c["estimated_minutes"] > qa_capacity_minutes:
            continue
        queue.append(c)
        used += c["estimated_minutes"]
    return queue
```

The output is a prioritized work-queue that **fits within the QA
budget** and **maximizes expected defect detection**.

## 6. Pitfalls

| Pitfall                                                     | Mitigation                                                    |
| ----------------------------------------------------------- | ------------------------------------------------------------- |
| Self-reported model confidence is uncalibrated              | Calibrate via held-out labeled data; map raw to high/med/low. |
| QA only sees flagged cases → can't measure overall accuracy | Add a small random sample as a control group.                 |
| Stratum definitions never updated                           | Quarterly review of strata; defect-rate per stratum tracked.  |
| Field-level reviewers see only one field, miss correlations | Add doc-level "spot check" pass for a fraction of cases.      |
| Reviewers' decisions don't flow back to improve the system  | Capture overrides as training signal for eval (M07).          |

## 7. Tie-in to eval (M07)

The stratified QA pipeline is also your **eval data factory**.
Every human override is a labeled example. After 6 months you
have:

- A _labeled, hard-case-weighted_ eval set.
- A per-field, per-stratum **error rate dashboard**.
- The ability to A/B new models against this set with statistical
  confidence (CS13.2: McNemar's test).

This is one of the highest-leverage operational investments in
any LLM extraction pipeline.

## 8. Mini-exercise

You have 100 QA-minutes/day for an invoice pipeline processing
2,000 invoices/day across 12 fields. Vendor mismatch costs $500
on average; date errors cost $50; line-item errors cost $5. Sketch
your stratum definitions and sampling rates. Compare with
[exercises/README.md → E6.4](../exercises/README.md#e64).

## 9. Copilot drill

> _"Here is a CSV summarizing 1 week of extraction output (paste
> head). Columns include `doc_id`, `vendor`, `total`, `tax`,
> `due_date`, and a `confidence\__` column per field. Design a
> stratified review pipeline: (a) define 4-6 strata with
> rationales, (b) propose sampling rates that fit a 200-doc/day
> budget, (c) generate the SQL or pandas to produce tomorrow's
> review queue, (d) describe how you'll measure whether the
> stratification is actually working (drift, ROC, defect-per-hour)."\*

## 10. Scenario answer

For 5,000 invoices/day × 14 fields with 200 docs of QA capacity:

1. **Don't review 200 whole documents** (~600 min). Instead,
   build a **field-level queue** (~3,000 field-checks at 20s
   each, but you can't afford all 70K fields/day either).
2. **Stratify:** novel-vendor (high sampling), low-confidence
   fields (universal review), high-value docs (40-50% review),
   regulatory fields (universal review), routine (1-2% sample).
3. **Per-document, per-field** confidence; only review fields
   that are low or medium+high-stakes.
4. Net: cover ~150-200 _documents_ but only 800-1000 _field
   checks_. Catches ~5-10× more defects than random uniform
   review of 200 whole docs.
5. Every override flows back into your eval set (M07).

## 11. Key takeaways

- Human review is a **budget allocation problem**.
- **Random uniform sampling is the wrong default** at scale.
- **Stratify** by novelty, model confidence, stakes, and
  regulatory exposure.
- Review at **field level**, not document level — ~10× more
  efficient.
- Keep a **random control stratum** for drift detection.
- Every reviewer decision is **training signal** for the eval
  set (M07).
