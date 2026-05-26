# CS9.1 — Configuration cascades

> _"Conventions are configuration with social pressure."_
> _(adapted from David Heinemeier Hansson, Rails)_

A **configuration cascade** is what happens when a system reads
settings from multiple ordered sources and folds them into one
effective config. Every serious tool has one. Understanding the
_shape_ — the layers, the merge rules, the conflict semantics —
is what lets you reason about behavior without crawling code.

## The pattern

A cascade has four ingredients:

1. **Layers** — discrete sources of config (file, env, flag, ...).
2. **Discovery order** — how each layer is located.
3. **Application order** — which layer wins when they overlap.
4. **Merge semantics** — replace, deep-merge, append, or shadow.

The interesting design choices are (3) and (4). Get them right and
users have no surprises. Get them wrong and your tool is a footgun.

## Worked examples

### `git config` (4 layers)

| Layer    | Path                          | Scope      |
| -------- | ----------------------------- | ---------- |
| System   | `/etc/gitconfig`              | Machine    |
| Global   | `~/.gitconfig`                | User       |
| Local    | `<repo>/.git/config`          | Repository |
| Worktree | `<repo>/.git/config.worktree` | Worktree   |

**Application:** system → global → local → worktree. Later overrides
earlier. `git config --show-origin <key>` tells you which layer
actually decided. (That's a design lesson on its own: **always
expose `--show-origin`** so users can debug.)

### `tsconfig.json` (extends graph)

`extends: "./tsconfig.base.json"` builds a DAG of configs. The
_derived_ config wins per-key with `compilerOptions` deep-merged.
Arrays usually replace, not append. Path resolution is **relative
to the file doing the extending** — exactly like `CLAUDE.md`'s
`@import`.

### Kubernetes Kustomize (overlays)

Base + patches by overlay. Each overlay merges or strategically-
patches the base. **Strategic merge** uses JSON Patch semantics for
arrays (`add`, `replace`, `remove` by key). Conflicts are
diagnosed at `kustomize build` time, not runtime — _shifting the
error left_.

### Webpack / Vite / Rollup

Defaults → config file → plugins → CLI flags → env. Plugins can
inject anywhere in the chain. The plugin API is the cascade's
extension point.

### `CLAUDE.md` (this course)

User → project → directory → enterprise. Conflicts → the _model_
resolves them. That's an unusual choice: **soft-merge semantics**
mediated by an LLM. It works because each layer is meant to be
mostly orthogonal; when they aren't, you get inconsistency.

## Design principles for cascade layers

1. **Each layer has a clear owner.** User config = the user.
   Project config = the team. Enterprise config = the platform.
   Mixing owners (e.g. personal preferences in project config) is
   the #1 source of cascade pain.
2. **Application order is _application order_, not authority.**
   Just because enterprise applies last doesn't mean it has the
   _highest_ authority — that depends on merge semantics. Be
   explicit about both.
3. **Diagnosability is a feature, not a luxury.** `git config
--show-origin`, `kubectl explain`, `tsc --showConfig`. If a
   user can't ask "where did this setting come from?", your tool
   is broken.
4. **Schema validation per layer.** A bad value in any layer
   should fail fast at load time with file + line.
5. **Layer paths should be standard.** Reinventing where to put
   user config is hostile (looking at you, `XDG_CONFIG_HOME` vs
   `~/.<app>` vs `~/Library/Application Support/...`).

## The CS / CCA bridge

**M05 L5.1 = CS9.1 with an LLM in the merge step.** Every design
decision Claude Code made is a position on these axes:

| Axis              | Claude Code's choice                                      |
| ----------------- | --------------------------------------------------------- |
| Layers            | 4 (user / project / directory / enterprise)               |
| Discovery         | Filesystem walk + standard paths                          |
| Application order | User → project → directory → enterprise                   |
| Merge semantics   | Concatenation + LLM-mediated conflict                     |
| Diagnosability    | Output is debuggable; _the prompt is the source of truth_ |

When you understand it as "yet another cascade", **you stop seeing
`CLAUDE.md` as magic** and start asking the right questions:
"where did this rule come from?", "what's its scope?", "how is the
conflict resolved?".

## Key takeaways

- Cascades have **layers, discovery, application order, merge semantics**.
- Owners differ per layer; mixing owners is the #1 footgun.
- Diagnosability (`--show-origin`-style introspection) is essential.
- Claude Code's cascade is a normal cascade with **LLM-mediated soft merge**.
