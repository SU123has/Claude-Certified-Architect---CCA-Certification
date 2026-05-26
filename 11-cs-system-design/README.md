# Module 11 — Computer Science & System-Design Companion Track

This track runs **in parallel** with the exam-domain modules. ~15 minutes per
study day. Its goal: make you a strong systems-thinking engineer, not just a
Claude operator. Many of these topics also turn up as _distractors_ on the
exam — knowing the underlying CS makes the answer obvious.

## Structure

- **14 weekly blocks** matched to the exam modules.
- Each block has 3–4 micro-lessons (~15 min each) + a short hands-on.
- **7 CS quizzes** (CSQ-A through CSQ-G).
- **1 CS capstone** (Week 14): design a multi-tenant LLM platform.

## Map (mirrors `00-study-map.md` § 3)

| Block | Theme                                             | Lessons                                                                                                                                                                                     | Paired with      |
| ----- | ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- |
| CS1   | Foundations of LLMs as CS objects                 | 1.1 BPE/WordPiece tokenization · 1.2 Big-O recap · 1.3 Floating-point & numerical stability · 1.4 Information theory: entropy & perplexity                                                  | M01              |
| CS2   | Design by contract & specification                | 2.1 Contracts (preconditions, postconditions, invariants) · 2.2 Property-based testing (Hypothesis) · 2.3 Determinism vs probabilistic systems · 2.4 Specifying behaviour (TLA+-lite intro) | M02a             |
| CS3   | Schemas & data contracts                          | 3.1 Schema evolution (backward / forward compatibility) · 3.2 JSON Schema vs Protobuf vs Avro · 3.3 Parser combinators · 3.4 Robustness principle                                           | M02b · **CSQ-A** |
| CS4   | API design                                        | 4.1 REST vs RPC vs GraphQL · 4.2 Idempotency & exactly-once illusion · 4.3 Error taxonomies (transient vs permanent) · 4.4 Versioning strategies                                            | M03a             |
| CS5   | Protocols & isolation                             | 5.1 JSON-RPC, gRPC, SSE · 5.2 Capability-based security · 5.3 Sandboxing & process isolation · 5.4 Plugin architectures                                                                     | M03b · **CSQ-B** |
| CS6   | Reliability primitives                            | 6.1 Exponential backoff & jitter · 6.2 Circuit breakers · 6.3 Idempotency keys · 6.4 Sagas & compensating actions                                                                           | M04a             |
| CS7   | Distributed orchestration                         | 7.1 Fan-out / fan-in · 7.2 Map-reduce mental model · 7.3 Actor model · 7.4 Leader/follower vs peer-to-peer                                                                                  | M04b             |
| CS8   | Cross-cutting concerns                            | 8.1 Aspect-oriented programming · 8.2 Policy-as-code (OPA-style) · 8.3 Event sourcing & replay · 8.4 Session affinity                                                                       | M04c · **CSQ-C** |
| CS9   | Configuration & DX                                | 9.1 Configuration cascades · 9.2 Conventions over configuration · 9.3 Linters as policy enforcement · 9.4 DX as a product                                                                   | M05a             |
| CS10  | CI/CD & batch systems                             | 10.1 Pipelines as DAGs (with caching) · 10.2 GitHub Actions internals · 10.3 Batch vs stream · 10.4 Tail-latency engineering                                                                | M05b · **CSQ-D** |
| CS11  | Caches & retrieval                                | 11.1 LRU/LFU/ARC · 11.2 Working set theory · 11.3 Error propagation models (panic vs Result) · 11.4 IR basics (TF-IDF, BM25, dense embeddings)                                              | M06a             |
| CS12  | Reliability & lineage                             | 12.1 SLO/SLI/SLA & error budgets · 12.2 Checkpoints & write-ahead logs · 12.3 Sampling theory (stratified, reservoir) · 12.4 Data lineage / provenance systems                              | M06b · **CSQ-E** |
| CS13  | Observability, security, cost                     | 13.1 OpenTelemetry data model · 13.2 Eval statistics (precision/recall/F1, McNemar) · 13.3 STRIDE threat modeling · 13.4 Queueing theory (Little's Law)                                     | M07 · **CSQ-F**  |
| CS14  | **Capstone — design a multi-tenant LLM platform** | Auth, isolation, quotas, rate limits, eval pipelines, observability, cost attribution, multi-region                                                                                         | M09 · **CSQ-G**  |

## CS Capstone (Week 14)

You'll write a system-design doc (`11-cs-system-design/capstone/design.md`)
covering:

- Functional & non-functional requirements
- Tenant isolation model (logical vs physical, noisy-neighbor mitigation)
- Identity, authn/authz, RBAC + ABAC
- Rate limiting, quotas, fair scheduling
- Eval pipelines & guardrails
- Observability (traces, metrics, logs)
- Cost attribution & chargeback
- Multi-region failover & data residency
- Threat model (STRIDE) and OWASP-LLM coverage

This doubles as a strong **senior-engineer interview** artifact.

## Folder layout (will be populated as we go)

```
11-cs-system-design/
  README.md
  lessons/
    cs01-foundations/
    cs02-design-by-contract/
    ...
  exercises/
  quizzes/
    csq-a.md
    csq-b.md
    ...
  case-studies/         ← 5 system-design walkthroughs:
    01-design-chatgpt.md
    02-design-rag-system.md
    03-design-code-review-bot.md
    04-design-multi-tenant-llm-platform.md
    05-design-agentic-sre.md
  capstone/
    design.md
```

## Why these topics, in this order

The order **mirrors** the LLM-side curriculum so each CS concept is
immediately useful:

- Tokenization & numerics → when reading model docs (M01).
- Contracts & property tests → when designing prompts (M02).
- Schemas → when forcing structured output (M02b).
- APIs & protocols → when designing tools and MCP servers (M03).
- Retries / circuit breakers → inside agentic loops (M04).
- Fan-out & actor model → multi-agent orchestration (M04b).
- AOP & policy-as-code → hooks for deterministic enforcement (M04c).
- Config cascades → `CLAUDE.md` hierarchy (M05).
- Caches, IR → context management (M06).
- SLOs, lineage → reliability & provenance (M06b).
- Observability, security, cost → cross-cutting (M07).
- System design → integrates everything (Week 14).
