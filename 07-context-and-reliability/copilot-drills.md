# Module 06 — Copilot drills

Eight drills. Run them against Claude _and_ against Copilot, compare
the answers; where they differ, that's where your knowledge is shaky.

---

### D6-1 · Position-audit a prompt

> _"Here is the full prompt my system sends per turn (paste). It's
> ~6,000 tokens. Audit on five axes: (a) is anything in the
> verbatim core that should be summarized? (b) is anything
> summarized that should be verbatim? (c) is the position policy
> right — top/middle/bottom? (d) are tool outputs trimmed at the
> source? (e) what's the prompt-cache hit shape (stable prefix /
> volatile tail)? Output: a redesigned prompt with one-line
> rationale per section, and a token budget table."_

---

### D6-2 · Summarization risk review

> _"Here is a sample 'compacted' conversation summary from a long
> session (paste). Identify each instance of: (a) detail erasure,
> (b) negation flip, (c) quantifier softening, (d) modality
> collapse, (e) source attribution loss. Rewrite to preserve
> operationally-critical content. Then propose a deterministic
> post-processing check (regex / heuristic) that would have caught
> each issue."_

---

### D6-3 · Triage policy design

> \*"Design a triage policy for a B2B SaaS support agent powered by
> Claude. Required output: (a) the structured-output schema (JSON
> Schema) the model must emit, (b) the deterministic routing
> table that maps verdict→destination, (c) the list of triggers
> for L2 escalation (multi-step reasoning, policy gap, regulatory,
>
> > $X), (d) the list of NON-triggers explicitly excluded
> > (sentiment, length, urgency claims), (e) the multi-sample
> > agreement strategy for the top 5% highest-stakes routes."\*

---

### D6-4 · Result-typed refactor

> _"Here is a Python module that calls three downstream services
> and returns dicts (paste). Refactor to `Result = Ok | Err` with
> an explicit `ErrorCategory` enum. For each upstream exception
> class, map it to a category. For each category, write the
> coordinator's routing rule (handle / retry / escalate / fail).
> Add unit tests that verify the routing table. Bonus: write a
> regex-style lint rule that flags `except Exception:` in tools."_

---

### D6-5 · Scratchpad + manifest design

> _"Design a `.scratch/` directory layout for a multi-week data-
> migration project. List each file: purpose, who writes (agent /
> human / both), update cadence, lifetime. Write the system-prompt
> addendum telling the agent: (a) which files to read before any
> non-trivial action, (b) which to append to when decisions are
> made, (c) which large files to NEVER read into context unless
> explicitly asked. Then write a `manifest.yaml` schema that
> supports: atomic updates, content-addressed artifacts, resume,
> compensating actions for non-idempotent steps."_

---

### D6-6 · Stratified review queue

> _"Here is a CSV summarizing 1 week of LLM extraction output
> (paste head). Columns: `doc_id`, `vendor`, `total`, `tax`,
> `due_date`, and `confidence\__` per field. Design a stratified
> review pipeline: (a) 4-6 strata with rationales, (b) sampling
> rates fitting 200 docs/day budget, (c) field-level selection
> rules, (d) SQL/pandas to produce tomorrow's queue, (e) drift-
> detection metrics from a control sample, (f) feedback loop that
> turns reviewer overrides into eval data (M07 prep)."\*

---

### D6-7 · Provenance pipeline

> _"Design a 5-stage provenance pipeline for a research assistant
> that synthesizes 20 sources per query. For each stage
> (retrieve, per-source extract, cluster, classify, render):
> output the input/output schema, the prompt (where an LLM is
> involved), the deterministic check that follows. Show how the
> renderer handles contested claims with two opposing numbers and
> two sets of sources. Then write the verbatim-quote validator
> with a fuzzy threshold; defend the threshold choice."_

---

### D6-8 · Failure-mode brainstorm

> *"For a Claude-powered customer-research synthesis system,
> enumerate failure modes that could lead to: (a) hallucinated
> facts in user-facing output, (b) contested claims silently
> picked, (c) wrong-vendor refunds (escalation policy hole), (d)
> stale data after a crash mid-job, (e) drift undetected for
> weeks. For each, identify the *layer* (prompt / hook / CI gate
> / human review / post-processor / monitoring) that should
> catch it. Sort by severity × likelihood."*

Run these against Claude _and_ against Copilot. Where the answers
differ, that's where your knowledge is shaky.
