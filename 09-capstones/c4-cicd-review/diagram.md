# C4 — CI/CD Code Review Pipeline — Architecture

```mermaid
flowchart TD
    PR[Pull Request<br/>files + metadata]
    PR --> V[validate_pr<br/>size + path safety]
    V --> S1
    subgraph S1[STAGE 1 · TRIAGE]
        direction TB
        T1[file 1 · haiku]
        T2[file 2 · haiku]
        T3[file N · haiku]
    end
    S1 --> S2
    subgraph S2[STAGE 2 · LINT REVIEW]
        direction TB
        R1[file 1 · sonnet]
        R2[file 2 · sonnet]
        R3[file N · sonnet]
    end
    S2 --> ROUTE{risk >= floor?}
    ROUTE -- yes --> S3
    ROUTE -- no  --> AGG
    subgraph S3[STAGE 3 · SECURITY SCAN]
        direction TB
        SC1[risky file · sonnet]
        SC2[risky file · sonnet]
    end
    S3 --> AGG
    AGG[STAGE 4 · AGGREGATE + DEDUPE] --> GATE[STAGE 5 · GATE · opus]
    GATE --> RPT[PullRequestReport<br/>verdict + findings + audit]
```

## Key invariants

- **Single verdict source.** Only the gate stage emits the verdict.
- **Findings are append-only.** Stages 2 and 3 contribute findings;
  stage 4 dedupes; stage 5 reads but does not edit them.
- **Order-stable output.** Findings sorted by (severity_rank,
  file_path, line) so identical inputs yield identical reports.
- **Cost gate between stages.** Pipeline checks token + USD budgets
  before each stage; trips abort cleanly with `outcome=budget_exceeded`.
