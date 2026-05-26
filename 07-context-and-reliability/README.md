# Module 06 — Context Management & Reliability

**Exam domain:** 5 (~15%). **Quizzes:** Q11, Q12. **CS/SWE companion:** CS11, CS12.

## Why this module

Production agents fail not in single-call demos but in long-running,
multi-source, multi-day workflows. This module makes you fluent in context
positioning, escalation, error propagation, recovery, human review, and
provenance — i.e., the SRE side of LLM systems.

## Lessons

| #   | Title                                                           | Real-world hook                                                | CS/SWE Adjacency                                  |
| --- | --------------------------------------------------------------- | -------------------------------------------------------------- | ------------------------------------------------- |
| 6.1 | Progressive summarization risks & "lost in the middle"          | Critical clause summarized away in a 50-page contract          | Lossy vs lossless compression; working-set theory |
| 6.2 | Context positioning, "case facts" blocks, trimming tool outputs | Verbatim core, summarized periphery                            | Cache hierarchy; locality                         |
| 6.3 | Escalation: complexity & policy gaps (NOT sentiment)            | Calm novel question vs angry simple refund                     | Decision theory; cost of wrong escalation         |
| 6.4 | Error propagation: structured vs generic                        | Subagent says "couldn't find data" — what does coordinator do? | Result/Either monads; panic vs handled            |
| 6.5 | Context degradation in long sessions, scratchpads, `/compact`   | 4-hour research quality cliff                                  | Working set, page replacement                     |
| 6.6 | Crash recovery manifests                                        | Resume from step 17 of 22                                      | Write-ahead logs; checkpointing                   |
| 6.7 | Human review: stratified sampling, field-level confidence       | QA budget allocation                                           | Sampling theory; cost-aware QA                    |
| 6.8 | Provenance: claim-source mapping, well-established vs contested | Synthesizing 20 sources without hallucination                  | Data lineage; bibliographic systems               |

## CS/SWE Companion (CS11 · CS12)

LRU/LFU/ARC caches, working-set theory, Result/Either error models, IR
(TF-IDF/BM25/dense embeddings), SLO/SLI/SLA & error budgets, checkpoints &
WAL, sampling theory, lineage systems.

## Quizzes

- **Q11** after L6.4 — context optimization & escalation
- **Q12** after L6.8 — reliability, provenance, human review

## Capstone

**Capstone 5 — Multi-Agent Research System** (Scenario 3) is built across this
module.
