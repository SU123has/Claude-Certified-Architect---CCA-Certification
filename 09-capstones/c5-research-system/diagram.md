# C5 — Multi-Agent Research System — Architecture

```mermaid
flowchart TD
    Q[research question]
    Q --> L1[LEAD · plan<br/>opus · structured ResearchPlan]
    L1 --> SQ[SubQuestion list]
    SQ --> SAs

    subgraph SAs[parallel SUBAGENTS]
        direction TB
        SA1[subagent 1<br/>sonnet · tool-use loop]
        SA2[subagent 2<br/>sonnet · tool-use loop]
        SAN[subagent N<br/>sonnet · tool-use loop]
    end

    subgraph TOOLS[subagent tools]
        direction LR
        WS[web_search]
        FD[fetch_document]
        RF[record_finding]
    end
    SAs <--> TOOLS

    SAs --> F[Findings index<br/>url-keyed]
    F --> L2[LEAD · synthesize<br/>opus · structured report]
    L2 --> CC[CITATION CHECK<br/>deterministic gate]
    CC -- ok --> OUT[ResearchReport]
    CC -- fail --> VIO[outcome=citation_violation]
```

## Invariants

- **Findings are content-addressed by URL.** Two subagents that find
  the same URL produce one finding; citations dedupe naturally.
- **Lead writes, subagents read.** Lead emits the plan + the final
  report. Subagents only emit findings.
- **Citation closure.** Every URL in the final report must exist in
  the findings index. Enforced by `citations.verify()`.
