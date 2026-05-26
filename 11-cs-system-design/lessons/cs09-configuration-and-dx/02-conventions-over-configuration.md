# CS9.2 — Conventions over configuration

> _"You're not a beautiful and unique snowflake."_
> — Fight Club (and every framework author since 2005)

**Convention over configuration (CoC)** says: pick sensible
defaults; require explicit configuration only when the user
deviates. It's a _position_ on the configuration cascade — that the
default layer should carry most of the weight.

## The argument for CoC

1. **Fewer decisions** → faster onboarding, less bikeshedding.
2. **Recognizable layouts** → easier code review, easier handoff.
3. **Less config to debug** → fewer cascade failures.
4. **Composability** → tools assume the convention; integrations work.

Rails (2004), Convention over Configuration as a movement → Maven,
Spring Boot, Next.js, Django, Phoenix. All built on the same idea:
"if you do it the normal way, you write nothing."

## The argument against (or: where it bites)

1. **Magic.** "Why does this work?" → "Convention." → "Where is
   that convention?" → "In the framework." → 3 hours of source-
   diving.
2. **Lock-in.** Diverging from the convention later becomes
   expensive because the framework didn't expect you to.
3. **Discoverability.** Defaults that aren't written down don't
   exist for new hires. They get re-invented as bugs.
4. **Multi-team scale.** Conventions assume _one_ dominant culture.
   At 50+ engineers across 5 squads, "everyone knows" stops being
   true.

## The compromise: explicit defaults

The mature framework move is **explicit defaults**: ship the
convention, but make it _visible_ and _overridable_:

- `next.config.js` exists even when empty.
- Spring Boot's `application.yml` has comments describing every
  default.
- Rails `config/application.rb` is _the_ docs for what's on.
- `tsc --showConfig` prints the _effective_ config including all
  defaults.

The principle is **inspection over assumption**. The convention is
the default, but a user can ask the system "what _is_ the effective
config?" and get a complete answer.

## CoC and Claude Code

`CLAUDE.md` is a _convention file_. The convention is:

- This is where team rules live.
- The path is standard.
- The layers are standard.
- The import syntax is standard.

But Claude Code doesn't (yet) provide `claude config --show-effective`.
That's a missing layer. **Build it for your team.** A 50-line script
that walks the cascade and prints what the model would see, with
each line tagged by source file — that's the inspection-over-
assumption tool you need for any non-trivial deployment.

## Skills as inverted CoC

Skills flip the model:

- **Default:** the agent has _no_ extra capability.
- **Convention:** any directory under `.claude/skills/<name>/` with
  a `SKILL.md` becomes a candidate capability.
- **Activation:** the agent decides at runtime based on
  `description`.

The convention is the _layout_; the _activation_ is per-task. That
hybrid is actually the cleanest answer to "how do we add lots of
optional capabilities without bloating every prompt?".

## When CoC fails

CoC fails when the **dominant convention doesn't fit your case**.
Symptoms:

- You're fighting the framework on every change.
- Your config file has more lines than your application code.
- You override the same default in every project.

Fixes (in order of preference):

1. **Change the convention** (PR upstream).
2. **Pick a different framework** whose convention fits.
3. **Live with explicit configuration** for the parts that don't fit.

Don't: hack around the convention silently, leaving a trail of
landmines for the next maintainer.

## Key takeaways

- CoC = defaults carry most weight; deviations are explicit.
- Magic + lock-in + multi-team scale are the recurring failures.
- The mature compromise is **explicit, inspectable defaults**.
- `CLAUDE.md` is convention; skills are CoC inverted (layout
  convention, runtime activation).
- Build a "what's my effective config?" tool for any non-trivial
  Claude Code deployment.
