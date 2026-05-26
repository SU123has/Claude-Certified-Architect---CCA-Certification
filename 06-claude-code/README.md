# Module 05 — Claude Code Configuration & Workflows

**Exam domain:** 3 (~20%). **Quizzes:** Q9, Q10. **CS/SWE companion:** CS9, CS10.

## Why this module

Claude Code is the IDE / dev-loop runtime for Claude. The exam tests
`CLAUDE.md` hierarchy, custom commands & skills, plan mode, iterative
refinement (TDD), CI/CD integration, and the Message Batches API. These are
all DevEx and pipeline-design problems wearing Claude clothes.

> **Copilot-only note:** You don't need to install `claude-code` to learn the
> exam concepts. We'll _study_ `CLAUDE.md`, skill, and command file structures
> by writing them in this workspace and validating them with Copilot Chat
> ("would a Claude Code agent interpret this correctly?"). Installing the
> Claude Code CLI is optional and noted where useful.

## Lessons

| #   | Title                                                                      | Real-world hook                                | CS/SWE Adjacency                                |
| --- | -------------------------------------------------------------------------- | ---------------------------------------------- | ----------------------------------------------- |
| 5.1 | `CLAUDE.md` hierarchy — user / project / directory                         | Team-wide vs personal rules                    | Configuration cascades; layered settings        |
| 5.2 | `@import` syntax & `.claude/rules/`                                        | Modular rules per topic                        | Convention over configuration; module systems   |
| 5.3 | Custom slash commands (`.claude/commands/`) vs skills (`.claude/skills/`)  | One-off macro vs reusable capability           | Macros vs libraries; reuse boundary             |
| 5.4 | `SKILL.md` frontmatter — `context: fork`, `allowed-tools`, `argument-hint` | Building a `refactor-tests` skill              | Capability tokens; principle of least privilege |
| 5.5 | Plan mode vs direct execution                                              | Risky refactor: ask first                      | Two-phase commit; dry-runs                      |
| 5.6 | Iterative refinement & TDD with Claude                                     | Red → green → refactor with Claude in the loop | TDD; spec-by-example                            |
| 5.7 | CI/CD — `-p` flag, `--output-format json`, JSON-schema output              | GH Action that runs Claude on each PR          | Pipelines as DAGs; structured outputs in CI     |
| 5.8 | Session isolation: generator vs reviewer                                   | Removing bias from automated review            | Independence of samples; separation of duties   |
| 5.9 | Message Batches API — 50% savings, 24h window                              | Nightly bulk doc-tagging                       | Batch vs stream; Little's Law for queue depth   |

## CS/SWE Companion (CS9 · CS10)

Configuration cascades, conventions, linters as policy, DX as a product,
pipelines as DAGs with caching, GH Actions internals, batch vs stream,
tail-latency engineering.

## Quizzes

- **Q9** after L5.4 — config, commands, skills
- **Q10** after L5.9 — plan mode, CI/CD, batches

## Capstones

- **C3 — Code Generation Team Workflow** (Scenario 2/4)
- **C4 — CI/CD Code Review Pipeline** (Scenario 5)
