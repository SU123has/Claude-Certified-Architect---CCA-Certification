# Case Study 1: Design a ChatGPT-like Product

## Requirements & Capacity Estimation

**User Requirements:**
- Support 10M registered users; concurrent active users: 100k during peak
- Real-time chat (streaming responses)
- Conversation history (store 10k messages per user)
- Latency SLA: 99th percentile < 2 seconds (time-to-first-token for streaming)
- Multi-tenant isolation; pay-as-you-go pricing (token-based)

**Capacity Estimation (using Little's Law: L = λ × W):**
- Peak concurrency: 100k users (each with ~1 active conversation)
- Assume average session duration: 10 minutes
- Throughput: 100k users × (1 session / 10 min) = ~167 requests/sec peak
- Average response time (W): 5 seconds (time for model to generate + network)
- Queue depth: L = 167 × 5 ≈ 835 concurrent requests in flight
- Model throughput needed: ~200 tokens/sec per GPU (H100 equivalent)
- GPU instances needed: (167 req/sec × 500 tokens/req avg) / 200 tokens/sec ≈ 417 GPUs

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ Load Balancer (geo-distributed)                             │
│ + Rate Limiting (per tenant, per IP)                         │
└────────┬────────────────────────────────────────────────────┘
         │
    ┌────┴────────┬──────────────┬─────────────┐
    ▼             ▼              ▼             ▼
 US-EAST      US-WEST       EUROPE       ASIA-PACIFIC
 (Primary)    (Replica)     (Replica)    (Replica)
    │             │              │             │
    ├──────────────┴──────────────┴─────────────┘
                   │
    ┌──────────────┴──────────────┐
    ▼                             ▼
┌─────────────────┐        ┌──────────────┐
│ API Gateway     │        │ Auth Service │
│ (gRPC/REST)     │        │ (OAuth2)     │
│ + Idempotency   │        └──────────────┘
│   Keys (Redis)  │
└────────┬────────┘
         │
    ┌────┴────────────────┬──────────────┐
    ▼                     ▼              ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ Chat Service │  │ Embedding    │  │ RAG Index    │
│ + Tokenizer  │  │ Service      │  │ (Vector DB)  │
│ + LLM Router │  │              │  │              │
└──────┬───────┘  └──────────────┘  └──────────────┘
       │
    ┌──┴──────────────────┐
    ▼                     ▼
┌─────────────┐     ┌─────────────┐
│ Model Pool  │     │ Prompt Cache│
│ (100+ GPUs) │     │ (Redis)     │
│             │     │             │
└─────────────┘     └─────────────┘
    │                     │
    ├─────────────┬───────┘
    ▼             ▼
┌─────────────────────────────────────┐
│ Data Persistence Layer              │
├─────────────────────────────────────┤
│ - PostgreSQL (conversations)        │
│ - S3 (message archive, > 30d)      │
│ - Vector DB (embeddings)            │
└─────────────────────────────────────┘
```

## Data Model

**Primary Entities:**

```sql
CREATE TABLE conversations (
  conversation_id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  user_id UUID NOT NULL,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  metadata JSONB,
  model_version VARCHAR,
  total_tokens_used INT,
  cost_cents INT
);

CREATE TABLE messages (
  message_id UUID PRIMARY KEY,
  conversation_id UUID REFERENCES conversations,
  role ENUM ('user', 'assistant'),
  content TEXT,
  tokens_in INT,
  tokens_out INT,
  model_version VARCHAR,
  created_at TIMESTAMP,
  embedding VECTOR(1536) -- for hybrid search
);

CREATE INDEX idx_conv_tenant_user ON conversations(tenant_id, user_id, created_at DESC);
CREATE INDEX idx_msg_conversation ON messages(conversation_id, created_at DESC);
```

## Scaling Bottlenecks & Solutions

1. **Token-to-First-Token (TTFT) Latency:**
   - Bottleneck: GPU scheduling, context window fitting
   - Solution: Implement speculative decoding (GPT-4o style); use prompt caching for repeated prompts; prioritize active conversations

2. **Conversation History Size:**
   - Bottleneck: Full history in context window; retrieval slow
   - Solution: Summarize old messages via LLM; store only recent 20 messages; use RAG to retrieve relevant historical context

3. **Token Billing Accuracy:**
   - Bottleneck: Token counts must match Claude's tokenizer exactly
   - Solution: Import Claude's reference tokenizer as library dependency (versioned); compute tokens at ingestion time; store in database

4. **Model Capacity & Cost:**
   - Bottleneck: 417 GPUs is expensive; models saturate during peak
   - Solution: Implement request queuing (10s timeout); route to cheaper models (Haiku) when saturated; offer pricing tier trade-offs (faster/cheaper)

5. **Prompt Caching Collisions:**
   - Bottleneck: Different tenants' data mixed in cache; privacy risk
   - Solution: Include `tenant_id` in cache key; use namespace isolation

## Trade-offs

| Aspect | Choice | Rationale |
|--------|--------|-----------|
| **Model Selection** | Haiku (cheap) for simple queries; Opus (expensive) on-demand | Cost optimization; latency SLA met with Haiku 95% of time |
| **Conversation Storage** | PostgreSQL (hot) + S3 archive (> 30 days) | Hot data in fast DB; archive is cheaper, latency acceptable |
| **Embedding Index** | Pinecone (managed) vs. Self-hosted Weaviate | Pinecone: operational simplicity (scale managed); Weaviate: cost control |
| **Streaming** | Server-Sent Events (SSE) over HTTP/2 | WebSocket overhead not worth it for text (SSE simpler, proxies understand) |
| **Auth** | OAuth2 + JWT + per-request validation | Standard; integrates with enterprise SSO |

---

