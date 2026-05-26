# Scenario 3 — Multi-Agent Research System

**Capstone:** [C5](../../09-capstones/c5-research-system/)
**Domains tested:** D1 (hub-and-spoke, context isolation) · D5 (provenance, error propagation)

## Architecture

```mermaid
flowchart TD
    Q[Research question] --> Lead[Coordinator/Lead<br/>Opus]
    Lead --> Plan[Plan: sub-questions]
    Plan --> S1[Subagent 1<br/>Sonnet · isolated context]
    Plan --> S2[Subagent 2<br/>Sonnet · isolated context]
    Plan --> S3[Subagent N<br/>Sonnet · isolated context]

    S1 --> F1[Findings + provenance<br/>url · confidence · source]
    S2 --> F2[Findings + provenance]
    S3 --> F3[Findings + provenance]

    F1 --> Conflict{Conflict gate<br/>same sub_question?}
    F2 --> Conflict
    F3 --> Conflict

    Conflict -->|no conflict| Synth[Synthesis<br/>Opus]
    Conflict -->|resolved by confidence/url| Synth
    Conflict -->|truly tied| EscConflict[CONFLICT_UNRESOLVED]

    Synth --> Citation{Citation gate<br/>every claim has known URL?}
    Citation -->|pass| Report[Research report]
    Citation -->|fail| EscCite[citation_violation]
```

## Key architectural decisions

| Decision                       | ✅ Correct                                                       | ❌ Anti-pattern                                    |
| ------------------------------ | ---------------------------------------------------------------- | -------------------------------------------------- |
| Parallel research architecture | Hub-and-spoke: coordinator → isolated subagents                  | Flat (peers calling peers, shared global state)    |
| Context to subagents           | Only the context relevant to each subagent's task                | Full coordinator conversation history              |
| Conflicting findings           | Provenance → confidence → URL tiebreak (deterministic)           | Arbitrary pick or averaging without provenance     |
| Subagent failure               | Structured: attempted action + error type + access-fail vs empty | Silent empty results or generic "operation failed" |
| Synthesis                      | Citation closure: every URL in report must trace to a finding    | Trust the model to cite correctly                  |
