# Module 05 — Quiz

Two quizzes (Q9 and Q10) for exam domain 3 (~20% weight). Aim for
≥8/10 each.

---

## Quiz Q9 — `CLAUDE.md`, commands, skills

### 1. The application order of `CLAUDE.md` layers is

- A. **user → project → directory → enterprise.**
- B. enterprise → project → directory → user.
- C. directory → project → user (no enterprise).
- D. There is no order; the model picks one.

### 2. A team-wide rule "always run `make ci`" belongs in

- A. `~/.claude/CLAUDE.md`
- B. **`<repo>/CLAUDE.md`**
- C. `<repo>/.github/CLAUDE.md`
- D. The system prompt of every script that calls Claude.

### 3. A rule "never write to `prod/secrets/`" is best enforced by

- A. CLAUDE.md alone.
- B. A polite system prompt.
- C. **An enterprise CLAUDE.md note + a `PreToolUse` hook + a
  filesystem ACL.**
- D. A custom skill.

### 4. The `@<path>` import directive in `CLAUDE.md`

- A. Resolves paths relative to the current working directory.
- B. **Resolves paths relative to the file doing the importing.**
- C. Can be used to import URLs from the internet.
- D. Is only valid in user-level CLAUDE.md.

### 5. A command (`.claude/commands/<name>.md`) is

- A. **A user-invoked macro; the user types `/<name>` to expand it.**
- B. Auto-loaded by the agent when context matches.
- C. A capability the agent discovers via its `description`.
- D. Identical to a skill.

### 6. A skill (`.claude/skills/<name>/SKILL.md`) is

- A. A user-invoked macro.
- B. **A capability the agent loads autonomously when its
  `description` matches the user's intent.**
- C. A way to add tools to the Anthropic API.
- D. A test fixture for agents.

### 7. The single most important field in `SKILL.md` frontmatter is

- A. `name`.
- B. **`description` (with explicit USE WHEN / DO NOT USE).**
- C. `allowed-tools`.
- D. `context`.

### 8. `context: fork` for a skill means

- A. The skill cannot see any of the parent's context.
- B. **The skill runs in a subagent context; the parent does not
  receive the skill's internal messages.**
- C. The skill copies the parent's entire conversation.
- D. The skill is git-forked into a new branch.

### 9. `allowed-tools: [Bash(*)]` for a skill is

- A. Recommended for flexibility.
- B. **A footgun; it defeats least-privilege. Use narrower scopes
  like `Bash(pytest:*)`.**
- C. Required for any skill that runs commands.
- D. Equivalent to `allowed-tools: []`.

### 10. Conflict resolution between two `CLAUDE.md` layers is best

handled by

- A. The model's heuristics; you don't need to worry.
- B. The most specific layer wins on every axis.
- C. **Designing non-overlapping rules per scope so conflicts
  rarely arise.**
- D. Removing one of the layers.

---

## Quiz Q10 — Plan mode, CI/CD, batches

### 1. Plan mode in Claude Code is best described as

- A. A more careful chat mode.
- B. **A two-phase commit: read-only proposal, then user-approved
  execution.**
- C. A way to disable tool use.
- D. A planning _skill_.

### 2. Plan mode is most justified for

- A. Renaming one symbol in one file.
- B. Reading the codebase to answer a question.
- C. **Refactors that touch many files or have wide blast radius.**
- D. Anything the user feels nervous about.

### 3. A _good_ plan from the agent includes

- A. A short prose summary only.
- B. **A file-by-file list with rationale, order, risks, acceptance
  criteria, and explicit uncertainties.**
- C. Estimated time to complete.
- D. The full content of every file to be modified.

### 4. The micro-loop "RED → GREEN → REFACTOR" describes

- A. The Claude Code plan-mode workflow.
- B. **The TDD cycle, ideal for iterating with Claude on small slices.**
- C. The CI/CD deployment pipeline.
- D. The session-fork procedure.

### 5. In CI, `--output-format json` is preferred over plain text because

- A. It's faster.
- B. **It's machine-parseable and lets you gate the pipeline on
  structured fields (`stop_reason`, `usage`, etc.).**
- C. It's cheaper.
- D. It's the only mode that supports tool use.

### 6. To prevent a CI agent from running for hours, the right flag is

- A. `--timeout`
- B. `--output-format json`
- C. **`--max-turns N`**
- D. `--allowed-tools ''`

### 7. If the same Claude session both generates and reviews a PR,

the failure mode is

- A. Excessive token usage.
- B. **Biased review — the reviewer is not independent of the
  generator.**
- C. Rate-limiting.
- D. Refusal.

### 8. The standard fix for #7 is

- A. Use a different model for the reviewer.
- B. Tell the reviewer "be skeptical" in its system prompt.
- C. **Run the reviewer in a separate session with read-only tool
  scope and a critique-oriented system prompt.**
- D. Have a human review instead.

### 9. The Message Batches API is the right choice when

- A. A user is waiting for a response.
- B. The workload requires multi-turn tool use.
- C. **The workload is bulk, independent, non-interactive, and
  can wait up to 24 hours.**
- D. You need streaming responses.

### 10. The Message Batches API offers approximately

- A. 10% cost savings.
- B. **50% cost savings vs sync API on the same model.**
- C. 75% cost savings.
- D. No cost savings; just better throughput.

---

## Answer key & rationales

**Q9:** 1-A (user → project → directory → enterprise) · 2-B
(team-wide → project) · 3-C (defense in depth) · 4-B (relative to
the importing file) · 5-A (commands = imperatives, user-invoked) ·
6-B (skills = nouns, agent-invoked) · 7-B (description is what the
model classifies on) · 8-B (fork = subagent context) · 9-B
(Bash(\*) is a footgun) · 10-C (design non-overlapping rules).

**Q10:** 1-B (2PC pattern) · 2-C (multi-file, blast radius) · 3-B
(actionable plans have file lists, risks, etc.) · 4-B (TDD micro-
loop) · 5-B (parseable for gating) · 6-C (step budget) · 7-B
(biased; independence violated) · 8-C (separate session + read-only
tools) · 9-C (embarrassingly parallel, async) · 10-B (50% savings).

→ Module 05 quizzes complete. The exam tests _concepts_ (config
cascade, capability scoping, two-phase commit, separation of duties,
batch vs stream), not flag spelling.
