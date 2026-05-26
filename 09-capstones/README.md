# Module 08 — Capstones

End-to-end projects that map to each of the 6 official exam scenarios. Every capstone is built with tests, ≥80% coverage, a one-page architecture diagram, and a postmortem-style README.

| #   | Project                                     | Exam Scenario(s) | Built during |
| --- | ------------------------------------------- | ---------------- | ------------ |
| C1  | Structured Data Extraction Pipeline         | 6                | Module 02–03 |
| C2  | Customer Support Resolution Agent           | 1                | Module 04    |
| C3  | Code Generation Team Workflow (Claude Code) | 2, 4             | Module 05    |
| C4  | CI/CD Code Review Pipeline                  | 5                | Module 05    |
| C5  | Multi-Agent Research System                 | 3                | Module 06    |

Each capstone folder will hold:

```
cN-project-name/
  README.md           ← Problem, architecture, decisions, postmortem
  diagram.md          ← Mermaid architecture diagram
  src/                ← Production code
  tests/              ← Tests (>=80% coverage)
  evals/              ← Evaluation harness + results
  prompts/            ← Versioned prompts
  .env.example
```

## Exit criteria for capstones (collectively)

- [ ] All capstones tested green with coverage ≥80%.
- [ ] Each has a Mermaid diagram and a 1-page postmortem.
- [ ] You can explain each architecture out loud in <5 minutes.
