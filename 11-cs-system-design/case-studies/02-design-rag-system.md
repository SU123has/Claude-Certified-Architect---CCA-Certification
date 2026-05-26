# Case Study 2: Design a RAG System for Enterprise Docs

## Requirements

**Functional:**
- Ingest 50k documents (~500MB total text); re-index monthly
- Support hybrid search: keyword (BM25) + semantic (dense embeddings)
- Return top-5 relevant docs within 500ms (p99)
- Support multi-tenant: each org's docs isolated
- Versioning: track which doc version was returned (for audit)

**Non-Functional:**
- Scalability: handle 10k queries/day across all orgs
- Cost: minimize embedding model API calls (expensive)
- Freshness: 1-hour indexing latency acceptable

## Ingestion Pipeline

```
Source Docs (cloud storage, email, web)
    │
    ├─ Chunking (recursive, overlap=256 tokens)
    │  └─ Document Split (2048 token chunks, 20% overlap)
    │     └─ Metadata Extraction (doc title, author, URL, timestamp)
    │
    ├─ Validation & Deduplication
    │  └─ Hash (content_hash); skip if exists
    │     └─ Incremental indexing (only new/changed docs)
    │
    ├─ Embedding Service (batch processing)
    │  └─ Collect chunks into batches (256 per batch)
    │     └─ Call Claude API: text_embedding_3_large (~1536 dims)
    │        └─ Batch cost optimization: ~$0.02 per 1M tokens (~$1 for 50k docs)
    │
    ├─ Indexing
    │  ├─ Keyword Index: Elasticsearch (BM25 scoring)
    │  │  └─ Store: (doc_id, chunk_id, content, score) → inverted index
    │  │
    │  └─ Vector Index: Pinecone/Weaviate
    │     └─ Store: (embedding, doc_id, chunk_id, metadata)
    │        └─ Use namespace per org (multi-tenant isolation)
    │
    └─ Metadata Store: PostgreSQL
       └─ Document records: (doc_id, org_id, title, version, updated_at, chunk_count)
```

## Retrieval Ranking Strategy

**Hybrid Ranking (BM25 + Dense Embeddings):**

1. **Initial Retrieval** (fast, recall-focused):
   - BM25 query: fetch top-50 from Elasticsearch (keyword match)
   - Vector search: fetch top-50 from Pinecone (semantic sim, cosine distance)
   - Combine: union of top-50 keyword + top-50 semantic (100 candidates)

2. **Re-ranking** (slow, precision-focused):
   - LLM cross-encoder: pass each candidate + query to Claude
   - Prompt: "Rate relevance 1-10: [query] vs [candidate doc]"
   - Sort by LLM score; return top-5

3. **Score Fusion**:
   ```
   final_score = α × (BM25_norm) + β × (vector_norm) + γ × (LLM_norm)
   where α=0.3, β=0.3, γ=0.4
   ```

**Rationale for Hybrid:**
- BM25 handles exact phrases, domain terminology (absent-in-embeddings)
- Dense embeddings handle semantic similarity, synonyms
- LLM re-ranker catches nuance (expensive, so only for top-100)

## Context Budget & Truncation

**Token Accounting:**
- Max context window: 200k tokens
- Reserved for system prompt: 2k
- Reserved for answer: 4k
- Available for docs: 194k

**Truncation Strategy:**
- Return top-5 docs × avg 2048 tokens/doc = 10,240 tokens
- Leaves 183k for future multi-turn, function calls, etc.
- If user asks follow-up, exclude already-shown docs (avoid repetition)

## Evaluation Framework

**Metrics:**
1. **Retrieval Recall@5**: Did top-5 include the "correct" answer?
   - Ground truth: human-annotated pairs (query, best doc)
   - Measure: # correct in top-5 / # queries with correct doc
   - Target: ≥85%

2. **Ranking NDCG@5** (Normalized Discounted Cumulative Gain):
   - Penalizes irrelevant docs ranked high
   - Formula: NDG = (rel_1/log(2) + rel_2/log(3) + ...) / ideal_DCG
   - Target: ≥0.75

3. **User Satisfaction** (online):
   - After user gets answer, prompt: "Was this helpful? Yes/No"
   - Target: ≥80% "Yes"

4. **Cost per Query**:
   - Embedding calls: $0.02 per query (hybrid search)
   - LLM re-ranking: $0.10 per query (5 docs × $0.02 per call)
   - Total: $0.12/query; target margin 2-3x

## Trade-offs

| Aspect | Choice | Rationale |
|--------|--------|-----------|
| **Chunk Size** | 2048 tokens (generous overlap) | Larger chunks = better context; smaller = more precise ranking |
| **Re-ranking** | LLM-based (expensive) vs. TF-IDF (cheap) | LLM is more accurate; worth cost for top-5 only |
| **Vector DB** | Managed (Pinecone) vs. Self-hosted (Weaviate) | Pinecone scales automatically; self-hosted: more control, less ops |
| **Freshness** | 1-hour indexing latency | Batch indexing is cheaper; real-time streaming would 2-3x cost |
| **Multi-tenant** | Namespace-per-org vs. Row-level security | Namespaces: simpler, harder to cross-contaminate; RLS: shared infrastructure, lower cost |

---

