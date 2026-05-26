# CS9.3 — Linters as policy; DX as a product

> _"If the tool didn't catch it, the rule doesn't exist."_

The previous lessons argued for _inspectable_ defaults and
non-overlapping cascade layers. This one argues the punchline:
**rules are real only when they're enforced by tools, not by
documentation**. And the _quality_ of that enforcement is what we
call **developer experience (DX)** — and DX is a product.

## Linters as policy enforcement

A linter encodes a rule as code that runs in CI and at edit time.
Each rule has the same anatomy:

1. **Statement.** "No `console.log` in production code."
2. **Detector.** AST pattern that finds it.
3. **Fix.** Optional autofix (ESLint `--fix`, ruff `--fix`).
4. **Severity.** Error / warning / info.
5. **Scope.** Which files / paths.
6. **Bypass.** Inline disable comment with required justification.

This is the same skeleton as a security policy, a code review
guideline, a `CLAUDE.md` rule. **Any rule you write down should be
checked at this granularity** or it isn't a rule.

### Mapping for Claude Code rules

| Rule in `CLAUDE.md`                                 | Enforce with                                    |
| --------------------------------------------------- | ----------------------------------------------- |
| "Conventional commits."                             | `commitlint` in CI + `husky` hook.              |
| "Type hints on public functions."                   | `mypy --strict` on `src/`.                      |
| "No direct `requests`; use `clients/llm.py`."       | Custom lint rule + `PreToolUse` hook + CI grep. |
| "All PRs reference a JIRA ticket."                  | PR template + GH Action that fails on missing.  |
| "Tests for `feature/*` get `@pytest.mark.feature`." | Custom pytest collector + lint warning.         |
| "No emojis in PR titles."                           | Regex check in PR Action.                       |

The pattern: **CLAUDE.md tells the agent; the linter/CI tells the
human (and any other agent). Both are required.**

## DX as a product

**Developer experience is a product** — with users (engineers),
features (commands, errors, autocomplete), metrics, and a
roadmap. Treat it that way.

### DX metrics that matter

1. **Time to first commit.** New hire → merged PR.
2. **Friction events.** Times an engineer was blocked by tooling
   per week.
3. **Local-CI parity.** % of CI failures reproducible locally in
   one command.
4. **Mean lint-error helpfulness.** "Error: invalid identifier"
   vs "Error: did you mean `user_id`?" Massive difference.
5. **Time-to-green** for a routine change (rename, add field).
6. **Build / test cache hit rate.** Below 60% means devs wait for
   stuff they shouldn't.
7. **`npm install` (or equivalent) time.** First-time and warm.

DX as a product means **measuring these**, owning a roadmap to
improve them, and treating regressions as bugs.

### Friction budget

Every rule, hook, lint, and test has a _cost_ in friction. The
**friction budget** is your team's tolerance: roughly, how much
delay/annoyance per dev-day before they start working around the
rules.

Rules to follow:

1. **Every rule must justify its friction.** If a rule costs more
   than it saves, kill it.
2. **Local feedback is cheaper than CI feedback.** A 50ms editor
   underline costs 1% of what a 12-minute CI failure costs.
3. **Autofix every rule you can.** "Error: missing trailing
   comma — fixed automatically" is approximately zero friction.
4. **Tier your enforcement.** Editor lint → pre-commit hook → CI
   gate → review checklist. Catch as early as possible.
5. **Make bypass possible, but auditable.** `# noqa: ABC123 — reason: …`
   forces the author to _write_ the reason.

### Apply to Claude Code

The whole point of the M05 cascade + commands + skills + hooks
machinery is to give your team an **inspectable, tier-able,
auditable DX surface for AI-augmented coding**.

Concrete moves:

- A `claude doctor` command that validates the cascade.
- A `claude show-effective` command that prints the resolved prompt.
- A pre-commit hook that lints any `CLAUDE.md` change.
- A CI job that fails if a `SKILL.md` description lacks USE WHEN.
- A dashboard of `tokens_per_PR`, `refusals_per_week`, `hook_blocks_per_day`.
- A retro every 4 weeks: which rules are paying their friction?

You won't be tested on this for the CCA — but you will be tested
on whether you _think_ like this. The exam asks "design X"; your
answer should always include the question "and how do you know
it's working?"

## Key takeaways

- A rule is real only when **enforced by tools**.
- A linter rule has 6 parts: statement, detector, fix, severity,
  scope, bypass.
- **DX is a product** with metrics: time-to-first-commit, friction
  events, local-CI parity, error helpfulness, time-to-green, cache
  hit rate, install time.
- Use a **friction budget**: every rule must justify its cost.
- Tier enforcement: editor → pre-commit → CI → review.
- Apply the same product mindset to your Claude Code surface area.
