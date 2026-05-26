# Claude Code skill pattern — v1

A **skill** is a reusable, scoped capability invoked by Claude Code
inside a forked sub-context. A **command** is a simple macro that runs
in the main session. The exam (and the field) reward skills when the
work is _exploratory_ or _tool-heavy_; commands when it's a one-shot
deterministic action.

## Canonical skill frontmatter

```markdown
---
name: refactor-module
description: |
  Explore a Python module, propose a refactor plan, and emit a unified
  diff. Use when the user asks for "refactor <path>" or similar.
context: fork            # isolates exploration; main session not polluted
allowed-tools:           # explicit allowlist — least privilege
  - read_file
  - grep_search
  - file_search
  - run_in_terminal:pytest   # narrow even within a tool
---

# Body of the skill prompt — instructions, examples, schemas …
```

### Why `context: fork`

A forked context is a **child session** that inherits the user's task
but has its own message history. Exploration noise (file dumps, grep
hits, half-formed hypotheses) stays in the fork and never enters the
parent. The parent gets only the skill's final structured output.

Contrast: a plain command runs in the main session. Every file the
command reads inflates the parent's context window forever — a common
cause of late-session quality decay.

### Why `allowed-tools`

Least privilege. A refactor skill needs to read code and run tests;
it does **not** need to push to git or call an external API. The
allowlist makes that explicit and auditable. Skills without an
allowlist inherit every tool the parent has — easy way to leak shell
access into a "harmless" helper.

## When to pick which

| Need | Skill (`context: fork` + allowed-tools) | Command (main session) |
| ---- | --------------------------------------- | ---------------------- |
| Multi-step exploration | ✅ | ❌ pollutes context |
| Calls many tools | ✅ | ❌ noisy |
| Deterministic one-liner | ❌ overkill | ✅ |
| Long-lived stateful work | ❌ fork dies | ✅ |
| Untrusted / risky tool needs | ✅ allowlist gates | ❌ inherits everything |

## Anti-patterns

1. **Using a simple command that runs in the main session context,
   polluting it with exploration noise.** Every file the command opens
   is now part of your context budget — quality drops in later turns.
2. **Skill without `allowed-tools`** — inherits every parent tool,
   including `git push`. A code-reading skill should not be able to
   ship code.
3. **Skill without `context: fork`** — defeats the point; you've
   written a command with extra ceremony.
4. **One mega-skill** that does plan + implement + test + push. Split
   by role (see C3 workflow): each skill has one job and one
   allowlist.

## Cross-ref

- Project standards live in `.claude/CLAUDE.md` (see
  `prompts/claude_md_hierarchy_v1.md`).
- The C3 workflow itself is _not_ a skill — it's a deterministic
  host-side orchestrator. Skills are the right abstraction one level
  up, when the user asks Claude Code "do X" and X needs structured
  exploration.
