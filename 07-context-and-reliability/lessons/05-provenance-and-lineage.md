# Lesson 6.5 — Provenance: claim-to-source mapping & contested facts

**Sub-lesson folded in:** 6.8 (provenance: claim-source mapping,
well-established vs contested).

> **Scenario (predict before reading).** You build a research
> assistant that synthesizes information from 20 sources for each
> query. A user reads the answer, takes action on it, and discovers
> two of the cited facts were invented (sources don't say that)
> and one was contested (5 sources disagree, the assistant picked
> one without noting the disagreement). What architectural changes
> prevent the next three incidents? _Answer at the bottom._

---

## 1. Provenance is the LLM equivalent of a citation system

Every claim a research assistant emits should be **traceable to a
specific source** (or marked as a model-internal claim, which is
itself a category). The discipline is older than computing —
academic citation, legal precedent, journalism's "attributed
quote" — and the failure mode is the same: **claims floating free
of sources are how falsehoods propagate at scale**.

For LLM systems, two more pressures make provenance non-optional:

1. **Hallucination risk.** Models confidently produce text that
   is not in any source. Provenance tracking detects this — if
   the claim has no source, it shouldn't be in the output.
2. **Contested facts.** Real-world sources disagree. A research
   assistant that picks one side without noting disagreement is
   _misleading_, even if its picked side is correct.

## 2. The claim-to-source data model

Treat the answer as a list of **claims**, each with **sources**:

```python
@dataclass
class Source:
    id: str                         # e.g., "src-acme-2024-q3.pdf"
    title: str
    url: str | None
    published_date: str | None
    relevance: Literal["high", "medium", "low"]

@dataclass
class Claim:
    text: str
    sources: list[str]              # Source ids
    status: Literal["well_established", "contested", "model_inference"]
    contradicting_sources: list[str] = field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "medium"
```

Three claim statuses, three rendering policies:

- **`well_established`** — multiple independent sources agree.
  Render with citation; no caveat needed.
- **`contested`** — sources disagree. Render _both_ positions
  with sources for each. Never silently pick a side.
- **`model_inference`** — the model is connecting dots beyond
  any single source. Render with explicit "Based on the above…"
  framing, and never present as fact.

## 3. The synthesis pipeline

A defensible synthesis pipeline has four stages:

```mermaid
graph LR
    A[Query] --> B[Retrieve N sources]
    B --> C[Extract per-source claims]
    C --> D[Cluster claims across sources]
    D --> E[Classify: established/contested/inference]
    E --> F[Render answer with citations]
```

The key insight: **don't ask the model to "synthesize". Ask it
to do each step explicitly.**

### Stage 1: Retrieve N sources

Standard IR (CS11.4 — TF-IDF / BM25 / dense embeddings). Output:
ranked list of `Source` objects with full text.

### Stage 2: Extract per-source claims

Per source, the model extracts atomic claims with verbatim
support:

```json
{
  "source_id": "src-acme-2024-q3.pdf",
  "claims": [
    {
      "text": "Acme Q3 revenue was $4.2B",
      "supporting_quote": "Total revenue in the third quarter was $4.2 billion."
    },
    {
      "text": "Acme cut R&D by 12%",
      "supporting_quote": "Research and development spending decreased 12% year-over-year."
    }
  ]
}
```

The `supporting_quote` is the **anchor**. If the model can't
produce a verbatim quote that supports the claim, the claim is
invalid and gets dropped.

### Stage 3: Cluster claims across sources

Group claims that make the same factual assertion. Two claims
"Acme Q3 revenue was $4.2B" and "Acme reported $4.2 billion in
Q3 sales" are the same factual assertion. Clustering is the hard
part — use embedding similarity + an LLM verification pass.

For each cluster, you now have N sources that _should_ agree on
this fact.

### Stage 4: Classify

Per cluster:

- All N sources agree → **well_established**.
- Sources split → **contested**, record which-side-which.
- Cluster of size 1 from a low-relevance source →
  **model_inference** (treat as weak evidence).

### Stage 5: Render

Render only what survived the pipeline, with citations:

```
Acme's Q3 revenue was $4.2B [1, 2, 4]. Operating margin
expanded to 22% [1, 4], though one industry analyst reports
21% [3] — the difference may reflect a different treatment of
restructuring charges. R&D spending decreased 12% YoY [1].

Sources:
[1] Acme Q3 2024 10-Q (acme.com/investors)
[2] Reuters, Oct 24 2024 (...)
[3] MarketWatch, Oct 25 2024 (...)
[4] Acme Q3 earnings call transcript (...)
```

Notice: the _contested_ claim about operating margin is rendered
**with both numbers and the source of disagreement**, not
silently picked.

## 4. Detecting fabricated citations

The most insidious LLM failure mode: the model _confidently
cites a source that doesn't support the claim_ (or doesn't
exist at all). Two countermeasures:

### a) Verbatim quote validation

Every claim must have a `supporting_quote` that **literally
appears** in the named source. Validate with string match (or
a fuzzy match with a high threshold). Claims that fail this
check are dropped.

```python
def validate_claim(claim: dict, sources: dict[str, str]) -> bool:
    source_text = sources.get(claim["source_id"])
    if source_text is None:
        return False
    quote = claim["supporting_quote"].strip()
    return quote in source_text  # or fuzzy match
```

This single check eliminates ~90% of fabricated citations.

### b) Closed-world check

For a research task, the model is told: "You may cite **only**
the N sources provided. Any citation to a source not in this
list is invalid." Then post-process: any unknown source_id →
reject the claim.

## 5. Lineage in tool-rich workflows

For agentic systems with tools, the same discipline extends:
every tool result that contributes to the final answer is a
"source" with provenance.

```python
@dataclass
class ToolProvenance:
    tool_name: str
    invocation_id: str
    input: dict
    output_hash: str          # content-addressed
    timestamp: str

@dataclass
class AnswerWithLineage:
    text: str
    claims: list[Claim]
    tool_lineage: list[ToolProvenance]
```

Now an auditor can answer "where did this number come from?" by
walking the lineage: text → claim → source / tool result → tool
input. This is the LLM analog of **data lineage** (CS12.4).

## 6. Anti-patterns

| Anti-pattern                                              | Why it fails                                               |
| --------------------------------------------------------- | ---------------------------------------------------------- |
| "Synthesize the sources into an answer."                  | One big LLM call; no per-claim provenance; hallucinations. |
| Citations as parenthetical numbers, no underlying mapping | The numbers can drift from the actual sources.             |
| No `supporting_quote` requirement                         | Fabricated citations slip through.                         |
| Silently picking sides on contested facts                 | Misinforms the reader; legal/ethical risk.                 |
| Claims rendered without citations                         | Reader can't verify; trust erodes.                         |

## 7. Mini-exercise

For each, classify as `well_established`, `contested`, or
`model_inference`:

1. "Acme's CEO is Jane Doe." (10 sources agree; she's named on
   the company's own About page.)
2. "Acme's market share is somewhere between 18% and 24%."
   (Three sources cite 18%; two cite 22-24%.)
3. "Acme's strategy this quarter suggests they're preparing for
   an acquisition." (No source says this; the model is
   reasoning from layoffs + cash position.)
4. "Acme's Q3 revenue was $4.2B." (Only the company's own
   release says so; you have no independent confirmation.)

Compare with [exercises/README.md → E6.5](../exercises/README.md#e65).

## 8. Copilot drill

> _"Design a citation-validating post-processor for an LLM
> research assistant. Input: model output (markdown with
> `[N]`-style citations) + a list of source documents.
> Requirements: (a) parse every cited number, (b) ensure each
> citation maps to a real source, (c) for each claim, require a
> verbatim quote from the cited source that supports it (fuzzy
> match ≥85%), (d) flag claims with NO supporting quote, (e)
> flag claims where sources contradict, (f) output a structured
> report: validated claims, invalid citations, contested
> claims. Write the Python skeleton with type hints."_

## 9. Scenario answer

The three incidents (two invented facts, one silently-picked
contested claim) require three architectural changes:

1. **Verbatim quote requirement.** Every claim must have a
   `supporting_quote` validated against the named source. Catches
   invented facts.
2. **Closed-world citation check.** The model can only cite the
   N retrieved sources; unknown citations → reject.
3. **Cross-source clustering with explicit contested handling.**
   When sources disagree, the renderer shows **both** positions
   with sources. Catches silent side-picking.

Plus the discipline of treating model_inference as a _category_,
not as fact: anything not directly supported is rendered with
"Based on the above…" framing.

## 10. Key takeaways

- Every claim must map to a **source** (or be marked
  `model_inference`).
- **Three claim statuses:** well_established, contested,
  model_inference. Each has its own rendering rule.
- The pipeline is **retrieve → per-source extract → cluster →
  classify → render**, not one big "synthesize" call.
- **Verbatim quote validation** eliminates most hallucinated
  citations.
- For contested facts, **render both sides with sources** —
  never silently pick.
- This is **data lineage** for LLM systems (CS12.4) — same
  discipline as bibliographic / journalistic / audit-trail work.
