# Lesson 5.1 — Configuration cascade: `CLAUDE.md`, `@import`, `.claude/rules/`

**Sub-lessons folded in:** 5.1 (hierarchy), 5.2 (`@import` + `.claude/rules/`).

> **Scenario (predict before reading).** Your team uses Claude Code on a
> 300-file repo. Alice wants the agent to follow her personal "no
> emojis in commit messages" preference. Bob (tech lead) wants
> repo-wide "always run `pnpm typecheck` before declaring success."
> The platform team mandates "never write to `prod/secrets/`."
> Three people, three rules, three lifetimes. Where does each rule
> live, and what happens when they conflict? _Answer at the bottom._

---

## 1. Three lifetimes, three locations

Claude Code reads `CLAUDE.md` files from **multiple locations** and
_concatenates them in a specific order_. This is the configuration
cascade — identical in spirit to `.gitconfig` (system/global/local),
`tsconfig.json` (extends), and Kubernetes' kustomize overlays.

| Scope                     | File path                                                                       | Lifetime / who owns it                                               |
| ------------------------- | ------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| **User**                  | `~/.claude/CLAUDE.md`                                                           | You. Your machine. Personal preferences.                             |
| **Project**               | `<repo>/CLAUDE.md`                                                              | The repo. Team-wide. Source-controlled.                              |
| **Directory**             | `<repo>/<subdir>/CLAUDE.md`                                                     | Per-subtree. e.g. `backend/CLAUDE.md` with backend-only conventions. |
| **Enterprise** (optional) | `/etc/claude-code/managed-settings/CLAUDE.md` (or platform-mandated equivalent) | Platform/security team. Cannot be overridden by users.               |

**Order of application** (most-general → most-specific, _then_ enterprise
overlay last on top):

```
user → project (repo root) → directory (cwd) → ENTERPRISE
```

Each layer **appends** to the system context. There is no single
"winning" rule — they all reach the model. Conflicts are resolved by
the model, which (a) follows the most specific layer if it's clearly
the most specific, and (b) follows the enterprise overlay when it
explicitly forbids something a lower layer permits.

**Mental model:** think of it like CSS specificity — multiple rules
apply; the most specific selector wins per-property; but unlike CSS,
the model is interpreting, so be **explicit** to remove ambiguity.

### Anti-pattern: relying on conflict resolution

If `~/.claude/CLAUDE.md` says "use 2-space indent" and
`<repo>/CLAUDE.md` says "use 4-space indent", you have a bug.
Conflict-resolution heuristics are not a substitute for **non-
overlapping rules** at non-overlapping scopes. User config = personal
_preferences_; project config = repo _conventions_; the two should
rarely touch the same axis.

---

## 2. The right thing in each layer

This is one of the most reliable exam-question shapes ("where should
this rule live?"). Use this decision table:

| Rule kind                                         | Lives in                                                             |
| ------------------------------------------------- | -------------------------------------------------------------------- |
| "Use 2-space indent"                              | Personal style → **user**                                            |
| "Always write tests"                              | Repo convention → **project**                                        |
| "Backend uses Python 3.11; frontend uses Node 20" | Per-area → **directory** (`backend/CLAUDE.md`, `frontend/CLAUDE.md`) |
| "Never run `terraform apply` against prod"        | Hard policy → **enterprise** (also a hook; see L5.2 + M04)           |
| "Add a JIRA ticket reference to every PR"         | Repo convention → **project**                                        |
| "Use my preferred commit format"                  | Personal → **user**                                                  |
| "Don't commit anything in `vendored/`"            | Repo convention → **project**                                        |
| "Mask all PII before logging"                     | Security → **enterprise** + hook                                     |

**Tests that the rule is in the right place:**

1. _Would a new contributor benefit?_ → project.
2. _Would the team override it for one developer?_ → user.
3. _Would a regulator be upset if it were violated?_ → enterprise + hook.
4. _Does it apply to a sub-area only?_ → directory.

---

## 3. The "advisory vs enforced" line

Module 04 hammered this home: **prompts are advisory**, hooks are
enforced. Same here, with a wrinkle: `CLAUDE.md` _is_ part of the
prompt. It is not a security boundary.

| If you write in `CLAUDE.md`…                      | What actually happens                                                                                          |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| "Never delete files in `vendor/`"                 | Usually followed; jail-break-able. Not a security control.                                                     |
| "Use `pnpm`, not `npm`"                           | Followed reliably; low stakes.                                                                                 |
| "Never read files in `secrets/`"                  | **Insufficient.** Combine with a `PreToolUse` hook OR a tool whose path-resolver refuses; OR a filesystem ACL. |
| "Always run `pytest -q` before declaring success" | Usually followed; pair with a CI check (M05.4).                                                                |

**Rule of thumb:** if violating the line costs money, leaks data, or
breaks compliance, it doesn't belong only in `CLAUDE.md`. It belongs
in `CLAUDE.md` **and** a hook **and** a CI check.

---

## 4. `@import` — modular rules

A `CLAUDE.md` can include other files via `@<relative-path>`:

```markdown
# Project conventions

@.claude/rules/python.md
@.claude/rules/git.md
@.claude/rules/security.md

## Project-specific

We use FastAPI 0.110+; see `app/api/` for examples.
```

Why imports matter:

- **Modularity.** One topic per file; easy to review in isolation.
- **Reuse.** Share `.claude/rules/python.md` across repos via a
  submodule or copy-paste.
- **Diffability.** Reviewers can read a 50-line `git.md` patch
  rather than a 700-line `CLAUDE.md` diff.
- **Per-topic ownership.** Security team owns `.claude/rules/security.md`;
  backend team owns `.claude/rules/python.md`; CODEOWNERS enforces.

**Conventional location:** `.claude/rules/`. (It's _convention_; the
import path is what matters.)

### Import resolution rules

- Paths are **relative to the file doing the importing**, not the
  cwd.
- Imports are **transitive** — an imported file can itself import
  others (keep depth ≤ 3 for sanity).
- **Cycles are errors.** A → B → A should fail at parse time, not
  loop.
- Missing imports should **fail loudly** (with a clear error), not
  silently skip.
- The same file imported multiple times should be deduplicated.

You'll implement a resolver with these properties in example
[01](../examples/01_claude_md_resolver.py).

---

## 5. Patterns and anti-patterns

**Good `CLAUDE.md`:**

```markdown
# Project: payments-api

@.claude/rules/python.md
@.claude/rules/git.md

## Architecture

- FastAPI + SQLAlchemy 2.0 + Alembic.
- All endpoints in `app/api/v1/`.
- Database access only through `app/db/repositories/`.

## Conventions

- All public functions have type hints and docstrings.
- Tests live next to code: `foo.py` ↔ `test_foo.py`.
- No direct ORM access from endpoint handlers.

## Tooling

- `uv` for env mgmt. `pytest` for tests. `ruff` for lint.
- Before declaring success, run `make check` (lint + typecheck + test).

## Hard rules (also enforced via hooks)

- Never write to `infra/prod/`.
- Never call `requests` library directly — use `app/clients/`.
```

Specific. Pointers to where things live. Actionable. ~30 lines.

**Bad `CLAUDE.md`:**

```markdown
# Welcome to our repo!

This project is super important.

Please write good code.

Try to be helpful.

Don't break things.
```

Decorative. Zero information density. Wastes tokens on every turn.

### Density discipline

Every line in `CLAUDE.md` is paid for _on every turn_ (it's part of
the system context). Treat it like an airline carry-on:

- Cut greetings ("Welcome to…").
- Cut motivational language.
- Cut history ("We migrated from X to Y in 2022…") unless decisions
  hinge on it.
- Use bullets, not paragraphs.
- Link to longer docs (the agent can read them on demand) rather
  than inlining them.

A 200-line `CLAUDE.md` should be a code smell.

---

## 6. Per-directory configs

`<repo>/backend/CLAUDE.md` applies _when the agent's cwd is inside
`backend/`_ (or when files there are being read). It **adds to**, not
replaces, the project-level config.

Use cases:

- Monorepos with multiple languages (`backend/` Python, `frontend/`
  TypeScript, `infra/` Terraform).
- Different testing conventions per package.
- Different sensitivity levels (`prod-configs/CLAUDE.md` is very
  restrictive).

Don't use directory configs for:

- Personal preferences (those go in `~/.claude/CLAUDE.md`).
- Things every contributor needs (those go in root `CLAUDE.md`).

---

## 7. Discoverability (for humans, not the model)

`CLAUDE.md` is read by the model **and** by humans onboarding to the
repo. Treat it as a **runnable spec**. Some teams put `CLAUDE.md`
_before_ `README.md` for new contributors because the conventions are
denser and clearer there.

- Reference `CLAUDE.md` from `README.md` (one-line link).
- Treat changes to `CLAUDE.md` like changes to architecture docs —
  require review.
- Add a CI step that lints `CLAUDE.md` (no broken imports, length
  cap, no stale references).

---

## 8. Scenario answer

- "No emojis in commit messages" (Alice) → **`~/.claude/CLAUDE.md`**
  (her personal style preference).
- "Always run `pnpm typecheck` before declaring success" (Bob) →
  **`<repo>/CLAUDE.md`** (team convention; everyone benefits).
- "Never write to `prod/secrets/`" (platform team) → **enterprise
  `CLAUDE.md`** _AND_ a `PreToolUse` hook on `Write`/`Edit` that
  blocks the path _AND_ a filesystem ACL. Defense in depth.

Conflict resolution: there is none — these three rules don't overlap.
That's the point.

---

## Mini-exercise

→ [E5.1 — Place the rule](../exercises/README.md#e51)

## Copilot drill

> _"Here is a draft `CLAUDE.md` of 142 lines (paste). Score it on:
> density (LOC per actionable rule), enforcement realism (which rules
> are advisory vs need a hook), and scope correctness (which lines
> belong elsewhere). Output a tightened version ≤ 50 lines, a list
> of rules that should move to `~/.claude/CLAUDE.md`, and a list that
> need hook enforcement."_

## Key takeaways

- **Four layers**, applied in order: user → project → directory →
  enterprise. Each _appends_.
- Put rules where they belong: personal in user, convention in
  project, area-specific in directory, enforced in enterprise +
  hook.
- `CLAUDE.md` is **prompt**, not enforcement. High-stakes rules need
  hooks (M04) and CI checks (L5.4).
- `@import` modularizes by topic. Keep depth ≤ 3; fail loudly on
  missing imports; dedupe.
- **Density discipline:** every line costs tokens every turn. Cut
  pleasantries; bullet > paragraph; link > inline.
- A good `CLAUDE.md` is a runnable spec; treat changes like
  architecture changes.
