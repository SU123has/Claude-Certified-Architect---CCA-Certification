# Lesson 5.2 — Commands vs Skills

**Sub-lessons folded in:** 5.3 (commands vs skills), 5.4 (SKILL.md
frontmatter, `context: fork`, `allowed-tools`, `argument-hint`).

> **Scenario (predict before reading).** A developer types
> `/refactor-tests` and the agent restructures the test suite to
> mirror the source tree. A week later, another dev types
> `please refactor my tests like our convention` and the agent does
> the same thing. Both worked. Which mechanism should be **which**?
> _Answer at the bottom._

---

## 1. The two extension surfaces

Claude Code lets users add capabilities via two file-system surfaces:

| Mechanism    | Location                         | Invoked by                                                |
| ------------ | -------------------------------- | --------------------------------------------------------- |
| **Commands** | `.claude/commands/<name>.md`     | User types `/<name> [args]`                               |
| **Skills**   | `.claude/skills/<name>/SKILL.md` | Agent _autonomously_ decides to load when context matches |

They look similar (both are Markdown files with frontmatter), but
they serve **completely different roles** and the exam tests this.

### Commands are macros

A command is a **user-invoked shortcut**. When the user types
`/lint-fix`, Claude Code expands the command file's body into the
prompt as if the user had typed it. Think shell aliases or text-
expander snippets. The body can include `$ARGUMENTS` (or similar)
to capture the args.

```markdown
---
description: Run the linter and fix all auto-fixable issues
---

Run `pnpm lint --fix`. If there are remaining issues, explain each and
suggest manual fixes. Do not modify any non-source files.
```

Properties of commands:

- **Explicit.** User invokes deliberately.
- **Discoverable.** `/help` lists them.
- **One-off.** Each invocation is independent; no state between calls.
- **Cheap to add.** A 5-line .md file. Low ceremony.
- **No autonomy.** The agent does not decide to "run a command";
  the user does.

### Skills are autonomous capabilities

A skill is a **named capability** the agent loads **on its own**
when the context matches the skill's `description`. Think of skills
as **plugins the agent installs at runtime**.

```
.claude/skills/refactor-tests/
├── SKILL.md          ← frontmatter + instructions
├── conventions.md    ← supporting docs the skill references
└── examples/
    └── before-after.py
```

`SKILL.md` frontmatter:

```yaml
---
name: refactor-tests
description: |
  Refactor pytest test files to mirror the source tree (foo.py ↔
  test_foo.py), enforce arrange/act/assert blocks, and migrate
  legacy unittest classes to pytest functions. USE WHEN: user
  asks to clean up tests, reorganize tests, or "make tests follow
  our convention." DO NOT USE for new test writing.
context: fork
allowed-tools: [Read, Edit, Bash(pytest:*), Glob, Grep]
argument-hint: Optional path scope (default = repo root)
---
```

Key concepts:

- **`description`** (most important). The agent reads all skill
  descriptions and decides whether to load this skill. **Write the
  description for an LLM, not a human** — be explicit about _when to
  use_ and _when not to use_. A vague description means the skill
  is never picked or picked at the wrong time.
- **`context: fork`** (or `inherit`). `fork` means a **fresh
  subagent context** is created for this skill — the parent's
  conversation is _not_ leaked. `inherit` means the skill runs in
  the parent's context (rare; only when continuity is essential).
  **Default to `fork`.**
- **`allowed-tools`** — a **capability token** (M03 L3.5 vocabulary).
  Restricts what tools this skill can call. Use the narrowest
  possible set. `Bash(pytest:*)` allows `pytest` invocations only,
  not arbitrary shell.
- **`argument-hint`** — UX text shown to the user when the skill is
  selected; helps them know what to pass.

Properties of skills:

- **Autonomous.** Agent decides when to invoke.
- **Reusable.** Across sessions, projects, machines (when shared).
- **Restricted.** `allowed-tools` is the security boundary.
- **Contextual.** `context: fork` keeps the parent clean.
- **Heavier to design.** Needs a good description, careful tool
  scoping, supporting docs.

---

## 2. When to use which

Decision matrix:

| Property                                     | Command                   | Skill                |
| -------------------------------------------- | ------------------------- | -------------------- |
| User must invoke explicitly                  | ✅                        | ❌                   |
| Agent invokes when context matches           | ❌                        | ✅                   |
| Need to restrict tool roster                 | ❌ (uses session's tools) | ✅ (`allowed-tools`) |
| Need fresh context (no parent leak)          | ❌                        | ✅ (`context: fork`) |
| Reuse across multiple sessions               | ✅                        | ✅                   |
| Multi-file (with supporting docs / examples) | ❌ (single file)          | ✅                   |
| Need to be discoverable via `/help`          | ✅                        | ❌                   |
| Has parameters / arguments                   | ✅ (`$ARGUMENTS`)         | ✅ (`argument-hint`) |

**Rule of thumb (memorize for the exam):**

- "I want a quick way to fire off this prompt I keep retyping" →
  **command**.
- "I want the agent to _know_ it can do X and _do it on its own_
  when X applies" → **skill**.

### Concrete examples

| Task                                                             | Command or skill?                                                                        |
| ---------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| "Generate a conventional-commit message for staged changes"      | Command (`/commit-msg`). Quick, user-driven.                                             |
| "Refactor tests to follow our convention"                        | **Skill.** Agent should know this is a capability and invoke when the user asks vaguely. |
| "Open a PR with this template"                                   | Command (`/open-pr`). User-driven; one-shot.                                             |
| "Migrate the codebase from `unittest` to `pytest`"               | **Skill.** Multi-step, context-sensitive, needs restricted tools.                        |
| "Find a flaky test by re-running tests in random order"          | **Skill.** Investigative; agent decides when to apply.                                   |
| "Bump dependency X and run tests"                                | Command (`/bump x`). Explicit, parametric.                                               |
| "Lint and fix"                                                   | Command (`/lint-fix`).                                                                   |
| "Audit the codebase for security issues following our standards" | **Skill** (long-running, needs specific tools, may fork).                                |

A pattern: **commands are imperatives**; **skills are nouns** (named
capabilities the agent has).

---

## 3. `description` writing — the most important skill skill

A skill is invoked iff the model decides "this skill applies." That
decision rides on `description`. Two failure modes:

1. **Under-triggers.** Description is vague; the model never picks
   it; skill is dead code.
2. **Over-triggers.** Description is too broad; the model invokes
   it inappropriately, sometimes destructively.

A good `description` answers, in order:

1. **What does this skill DO?** (One sentence, concrete.)
2. **WHEN should the agent use it?** ("USE WHEN…")
3. **WHEN should the agent NOT use it?** ("DO NOT USE for…")

The "USE WHEN / DO NOT USE" pair is the single highest-leverage
pattern. It calibrates the agent's classifier.

**Bad description:**

```yaml
description: Helps with testing.
```

Will it ever match? Maybe. Will it match the right things? Unknown.

**Good description:**

```yaml
description: |
  Refactor existing pytest test files to (a) mirror the source tree
  (foo.py ↔ test_foo.py), (b) enforce arrange/act/assert blocks,
  (c) migrate unittest.TestCase classes to pytest functions, and
  (d) add type hints to fixtures. USE WHEN: user asks to clean up,
  reorganize, or "fix" tests, or asks for tests to "follow our
  convention." DO NOT USE: for new test writing (use `/new-test`
  command); for non-pytest test frameworks; for tests under
  `legacy/` (those are frozen).
```

You will spend more time writing a skill's description than its body.
That is correct.

---

## 4. `allowed-tools` — least privilege for skills

A skill that can `Bash(*)` can do anything the agent can do — it has
escaped the sandbox you carefully built in M03/M04. `allowed-tools`
is the **capability token** that pins each skill to the minimum tool
set it needs.

Examples of well-scoped tool lists:

```yaml
# A read-only investigation skill
allowed-tools: [Read, Grep, Glob]

# A skill that writes code but cannot run arbitrary shell
allowed-tools: [Read, Edit, Glob, Grep]

# A skill that runs tests but nothing else
allowed-tools: [Read, Bash(pytest:*), Bash(coverage:*)]

# A skill that opens PRs but can't push to main
allowed-tools: [Read, Bash(gh pr:*), Bash(git status:*), Bash(git diff:*)]
```

Glob patterns inside `Bash(...:*)` matter. `Bash(*)` is a footgun.
`Bash(pytest:*)` is OK. `Bash(git:*)` is too broad if the skill only
needs `git status` and `git diff` — write `Bash(git status:*),
Bash(git diff:*)`.

**Combine with hooks.** `allowed-tools` is the _first_ line of
defense (Claude Code refuses to even call disallowed tools). A
`PreToolUse` hook is the _second_ (catches policy violations within
allowed tools). The MCP server / shell is the _third_ (path
confinement, etc.). Stack layers.

---

## 5. `context: fork` vs `inherit`

This is the same fork/inherit choice from M04 (lesson 4.4) but at the
_skill_ layer.

- **`context: fork`** (default; correct in 95% of cases). The skill
  runs in its own subagent context. The parent agent gets only the
  skill's return value. No conversation contamination. No leaking of
  prior PII into the skill. No leaking of skill internals into the
  parent.
- **`context: inherit`**. The skill runs in the parent's context.
  Use only when the skill is essentially a "phase" of the same
  conversation (e.g., a planning skill that the user explicitly
  expects to continue from where they are).

When in doubt: `fork`. Anyone telling you "inherit by default" is
optimizing wrong.

---

## 6. Skill anatomy beyond `SKILL.md`

A skill is a **directory**, not a single file. Convention:

```
.claude/skills/refactor-tests/
├── SKILL.md            ← entry point with frontmatter
├── conventions.md      ← long-form rules referenced by SKILL.md
├── examples/
│   ├── before.py
│   └── after.py
└── checks.sh           ← optional helper script invoked from SKILL.md
```

`SKILL.md` body can reference siblings via relative paths. The agent
_reads_ these on demand. **Don't inline 500 lines of examples into
`SKILL.md`** — split them into companion files and reference them.
The skill's "load cost" is then just `SKILL.md` itself.

---

## 7. Distribution & sharing

- **Per-repo skills** live in `<repo>/.claude/skills/` and are
  source-controlled.
- **Per-user skills** live in `~/.claude/skills/` and are personal.
- **Marketplace skills** (Anthropic's skill marketplace, when
  available, or git submodules) — pinned by version; review before
  trusting; treat like any third-party package.

Treat skills like libraries: version, document, test (yes, you can
write evals for skills — see M07).

---

## 8. Scenario answer

- `/refactor-tests` (slash command) — fine if you want **explicit**
  user invocation. But it's a poor fit: refactoring tests is a
  multi-step, context-heavy task; a 5-line command file won't do it
  justice.
- "please refactor my tests like our convention" → the agent **should
  notice** this and reach for a skill named `refactor-tests`.

→ **Skill is the better fit.** Add a `/refactor-tests` command too
(thin wrapper that says "load the refactor-tests skill") if you want
discoverability via `/help`. But the substance lives in the skill.

---

## Mini-exercise

→ [E5.2 — Command-or-skill triage](../exercises/README.md#e52)

## Copilot drill

> _"Here are 8 capability descriptions (paste). For each, decide:
> command or skill (or both)? Justify in one sentence. For the ones
> that should be skills, draft the `SKILL.md` frontmatter:
> `description` (with USE WHEN / DO NOT USE), `context`,
> `allowed-tools`, `argument-hint`. Score yourself against my key."_

## Key takeaways

- **Commands = imperatives** (`/lint-fix`). User-invoked,
  explicit, single-shot, single-file.
- **Skills = nouns** (`refactor-tests`). Agent-invoked when context
  matches, restricted tools, often forked context, multi-file.
- `description` is the most important line in any skill. Write
  **USE WHEN / DO NOT USE** explicitly. The model is your reader.
- `allowed-tools` is a capability token. Least privilege.
  `Bash(*)` is a footgun.
- `context: fork` is the safe default. Use `inherit` only when
  continuity is essential.
- Skills are _directories_, not files. Reference companion docs;
  don't inline.
