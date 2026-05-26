# `CLAUDE.md` hierarchy — v1

Claude Code reads three layers of `CLAUDE.md` config, in this
precedence order (most specific wins):

| Layer | Path | Scope | Versioned? | Who sees it |
| ----- | ---- | ----- | ---------- | ----------- |
| **Project** | `<repo>/.claude/CLAUDE.md` | The whole repo / capstone | ✅ yes | Whole team |
| **Directory** | `<repo>/<subdir>/.claude/CLAUDE.md` (or `CLAUDE.md` in the subdir) | One subtree (e.g. `src/server/`) | ✅ yes | Anyone touching that subtree |
| **User** | `~/.claude/CLAUDE.md` | Every Claude Code session for this OS user | ❌ no (local only) | Just you |

## When to use which

- **Project-level**: team coding standards, schema rules, workflow
  ordering, "do not commit secrets", lint config. Anything every
  contributor must follow.
- **Directory-scoped**: rules that only apply to a subtree — e.g.
  `src/server/` says "use FastAPI patterns", `src/cli/` says "use
  Click". Lets you encode local idioms without polluting the root.
- **User-level**: _personal_ preferences. Editor shortcuts, preferred
  commit-message phrasing, "always show me diffs as unified". Things
  no teammate needs to know.

## Anti-patterns

1. **Team standards in `~/.claude/CLAUDE.md`** — silently invisible to
   everyone else. PRs from other engineers will violate "your" rules
   and you'll keep re-explaining them in review.
2. **Personal style nits in `.claude/CLAUDE.md` (project)** — pollutes
   the team config. If only you care, keep it user-level.
3. **Standards as inline code comments** instead of `CLAUDE.md` —
   Claude will not generalise from scattered comments. Codify rules
   in `CLAUDE.md` so every new session inherits them.
4. **One giant root `CLAUDE.md`** for a polyglot repo — split by
   directory so the FE rules don't bleed into the BE prompt context.

## Mental model

`CLAUDE.md` is _persistent system prompt context_. Treat it the way
you'd treat a system prompt: scope it as tightly as you can, version
the team-relevant parts, and keep personal noise out of shared files.
