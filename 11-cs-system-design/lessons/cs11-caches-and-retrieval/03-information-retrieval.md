# CS11.3 — Information retrieval primer (TF-IDF, BM25, dense)

> _"The fundamental problem of IR: most documents in your corpus
> are irrelevant to most queries."_

If you're going to build a RAG-powered agent, you can't treat
retrieval as a black box. The choice between BM25, dense, and
hybrid is not a stylistic preference — it determines what your
system _can_ and _cannot_ answer.

## The fundamental task

Given a query $q$ and a corpus $D = \{d_1, ..., d_N\}$, return
the top-$k$ documents ranked by relevance to $q$.

Three families of relevance:

1. **Lexical** — does the document contain the query terms?
2. **Semantic** — does the document mean the same thing as the
   query?
3. **Structural** — is the document well-cited / authoritative /
   recent?

Production systems combine all three.

## TF-IDF (the baseline that won't die)

For term $t$ in document $d$ within corpus $D$:

$$
\text{tfidf}(t, d, D) = \underbrace{\frac{f_{t,d}}{|d|}}_{\text{term frequency}} \cdot \underbrace{\log \frac{N}{n_t}}_{\text{inverse document frequency}}
$$

Where $f_{t,d}$ is the count of $t$ in $d$, $|d|$ is document
length, $N$ is corpus size, $n_t$ is the number of documents
containing $t$.

**Intuition.** "Rare-in-corpus, common-in-this-doc" → high score.
A document mentioning "Anthropic" five times outscores one
mentioning "the" five times.

**Weakness.** No saturation: a 1000-occurrence keyword scores
1000× a 1-occurrence one. Real relevance saturates: the
second-fifth occurrence matters; the 500th doesn't.

## BM25 (TF-IDF with saturation and length norm)

The "Best Match 25" function from the Okapi project (Robertson,
1994):

$$
\text{BM25}(q, d) = \sum_{t \in q} \text{IDF}(t) \cdot \frac{f_{t,d}(k_1 + 1)}{f_{t,d} + k_1(1 - b + b \cdot \frac{|d|}{\text{avgdl}})}
$$

Three changes from TF-IDF:

1. **Saturation.** Term frequency contribution is bounded by
   $k_1 + 1$. Sensible defaults: $k_1 = 1.2$ to $2.0$.
2. **Length normalization.** A 10K-word document doesn't get to
   outscore a 100-word document just by mentioning the query term
   more times. $b = 0.75$ is the standard.
3. **Robust IDF.** The IDF term uses a smoothed log to handle
   common terms cleanly.

**This is what production lexical search uses.** Elasticsearch,
OpenSearch, Lucene — all BM25 by default. Forget what you read
elsewhere about TF-IDF being "the standard"; it hasn't been since 2000.

## Dense retrieval (vectors)

Encode the query and each document into a fixed-dimensional vector
(typically 384-1536 dims) via a learned encoder. Score by
cosine similarity:

$$
\text{score}(q, d) = \frac{\vec{q} \cdot \vec{d}}{\|\vec{q}\| \, \|\vec{d}\|}
$$

**Strengths.**

- _Vocabulary mismatch_ — "auto" matches "car"; "MI" matches "myocardial infarction."
- _Paraphrase_ — "How do I cancel?" matches "Procedure for terminating service."
- _Cross-lingual_ — query in English, results in French (with a multilingual encoder).

**Weaknesses.**

- _Term-specific queries fail._ "Error code E-5832" hits zero
  semantic matches unless the encoder happened to see it.
- _Numeric / identifier queries._ "Invoice #INV-2024-58392" is a
  literal lookup, not a semantic one.
- _Out-of-domain._ Encoder trained on web text underperforms on
  legal/medical/code.

## Hybrid (the right default)

$$
\text{score}_{\text{hybrid}}(q, d) = \alpha \cdot \text{BM25}(q, d) + (1 - \alpha) \cdot \text{cosine}(\vec{q}, \vec{d})
$$

In practice you don't simply add scores (different scales); you
**rank-fuse** with **Reciprocal Rank Fusion (RRF)**:

$$
\text{RRF}(d) = \sum_{r \in \{\text{BM25}, \text{dense}\}} \frac{1}{k + \text{rank}_r(d)}
$$

with $k \approx 60$. RRF is parameter-light and beats most tuned
$\alpha$-blends.

**Rule of thumb.** Hybrid retrieval is almost always within ~2%
of the best of {BM25, dense} on any given query, and often beats
either alone on heterogeneous workloads. Use hybrid unless you
have a strong reason not to.

## Reranking

After retrieval, take the top-$N$ (say 50) and run a **cross-
encoder** that takes (query, document) jointly and outputs a
relevance score. This is too expensive to do over the whole
corpus, but cheap over 50 candidates. Lifts precision by 5-15
points typically.

Pipeline:

```
query ──► dense  ──► top-50 ─┐
        └► BM25   ──► top-50 ┘──► RRF ──► reranker ──► top-k
```

## What this means for your agent

Most "RAG hallucinations" are **retrieval failures**, not
generation failures:

- The model wasn't given the right context.
- It was given lots of _similar-looking_ context that didn't
  contain the answer.
- It hallucinated to fill the gap.

Diagnostic ordering when "the model said something wrong":

1. **Was the answer in the corpus at all?** (If no → not a retrieval
   problem; need source augmentation.)
2. **Was it in the top-$k$ retrieved?** (If no → retrieval problem;
   tune ranker / chunking.)
3. **Did the model see it?** (If yes but ignored → context-
   positioning problem; see M06.)
4. **Did the model paraphrase incorrectly?** (If yes →
   generation/synthesis problem; see provenance.)

Most teams skip steps 1-3 and tune prompts. **Don't.**

## Chunking matters more than the encoder

The single most overlooked parameter: **chunk size and overlap**.

| Chunk size | Symptom                                                 |
| ---------- | ------------------------------------------------------- |
| Too small  | Loses surrounding context; hits irrelevant snippets.    |
| Too large  | Top-$k$ slots burned on padding; lost-in-the-middle.    |
| Mismatched | "Question fits in 50 tokens but doc was chunked at 2K." |

Defaults that work: **400-800 token chunks, 50-100 token overlap.**
Tune per corpus.

## What to memorize

- BM25 beats TF-IDF; TF-IDF is a historical baseline.
- Dense retrieval handles paraphrase; lexical handles identifiers and numerics.
- Hybrid + RRF is the right default.
- Reranking with a cross-encoder lifts precision substantially.
- Most "hallucinations" are retrieval failures one layer up.
- Chunk size affects retrieval quality more than encoder choice.

## Reading

- Manning, Raghavan, Schütze, _Introduction to Information Retrieval_ (free online).
- Robertson, _Understanding Inverse Document Frequency_ (2004).
- Cormack, Clarke, Buettcher, _Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods_ (SIGIR 2009).
- Reimers & Gurevych, _Sentence-BERT_ (2019).
