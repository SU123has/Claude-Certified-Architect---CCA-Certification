# Lesson 5.3 — Plan mode & iterative refinement (TDD with Claude)

**Sub-lessons folded in:** 5.5 (plan mode vs direct execution),
5.6 (iterative refinement / TDD with Claude in the loop).

> **Scenario (predict before reading).** A developer asks Claude
> Code to "refactor `auth.py` to use the new session manager." The
> change touches 12 files. In direct-execution mode, Claude would
> just _do it_. What does plan mode change, and when is the
> overhead of plan mode wasted? _Answer at the bottom._

---

## 1. Plan mode — what it is

Plan mode is a Claude Code execution mode where the agent:

1. **Reads** the relevant files (allowed).
2. **Proposes** a plan: list of files to modify, with rationale.
3. **Stops.** Does NOT make any modifications.
4. **Asks** the user to approve, edit, or reject the plan.
5. Only on approval does it execute.

It's a **two-phase commit** for code modifications. The first phase
(plan) is read-only and side-effect-free. The second phase (exec)
applies the plan.

Compare:

| Mode   | Reads | Writes          | Pauses for approval |
| ------ | ----- | --------------- | ------------------- |
| Direct | ✅    | ✅              | ❌                  |
| Plan   | ✅    | ❌ (in phase 1) | ✅ (between phases) |

CS analogy: it's a **dry run**. `terraform plan` before `terraform
apply`. `git rebase --interactive` before commit. `make -n`. The
software industry has converged on "preview before mutating" for
high-stakes operations; plan mode is that pattern for code edits.

---

## 2. When to use plan mode

**Use plan mode when:**

- The change touches many files (3+).
- The change is hard to revert (DB migrations, infra, package.json
  major updates).
- You're not sure the agent has the full picture.
- The blast radius is wide (cross-service, shared libraries).
- A junior dev is in the loop and wants to learn what's about to
  happen.

**Don't use plan mode when:**

- Single-file, mechanical changes (rename, formatting).
- You're iterating fast (TDD cycle); the overhead is wasted.
- The change is read-only / investigative.
- You'd reject any plan that doesn't match what you expected anyway
  (then just write it yourself).

**Anti-pattern:** plan-mode-by-default for everything. The cognitive
overhead is real. Reserve it for changes that _deserve_ the pause.

---

## 3. What a _good_ plan looks like

The plan output the agent produces is itself a prompt — for the
user, and for the next phase of execution. A good plan has:

1. **List of files to be created/modified/deleted**, with a one-line
   rationale per file.
2. **Order** of operations (which file depends on which).
3. **Identified risks** ("this will break callers of `oldFn()`;
   I'll update them in step 4").
4. **Acceptance criteria** ("tests under `tests/auth/` should still
   pass; new tests added for the new path").
5. **Anything I'm uncertain about** ("not sure whether to keep
   `legacy_login()` as a deprecated shim or remove it; preference?").

If the agent's plan doesn't have these, ask for them. They aren't
optional.

A _bad_ plan:

```
I'll refactor auth.py to use the new session manager.
```

A _good_ plan:

```
1. CREATE  app/auth/session_adapter.py  — bridge old SessionStore → new SessionManager.
2. MODIFY  app/auth/login.py            — replace SessionStore.create() with adapter.create_session().
3. MODIFY  app/auth/logout.py           — replace SessionStore.destroy() with adapter.end_session().
4. MODIFY  tests/auth/test_login.py     — update mocks to expect new adapter calls.
5. MODIFY  tests/auth/test_logout.py    — same.
   ...
12. DELETE app/auth/session_store.py    — replaced by adapter; check no other callers (grep done, none found).

Risks:
- `app/auth/middleware.py` imports SessionStore directly. I'll add it
  to the diff (step 6) but flag it: it touches the request hot path.
- `tests/integration/test_full_login_flow.py` may need fixture updates;
  marked TODO in step 8.

Uncertainties:
- Should `legacy_login()` (deprecated) be removed too? It has no
  callers in this repo but may be referenced externally. Default:
  keep with a deprecation warning.
```

That's a plan. That's reviewable.

---

## 4. The iterative refinement loop (TDD with Claude)

Plan mode is the macro-level "preview." TDD with Claude is the
_micro_-level "preview." The cycle:

```
1. RED — Tell Claude what behavior you want; ask it to write a
   failing test FIRST. Run it; confirm it fails.
2. GREEN — Ask Claude to implement the simplest code that makes the
   test pass. Run; confirm it passes.
3. REFACTOR — Ask Claude to clean up: extract helpers, remove
   duplication, improve names. Re-run the tests.
4. NEXT — One slice up: edge case, error case, new behavior.
   Back to RED.
```

Why this works _better_ with Claude than without:

- **Spec by example.** The test is the spec. Less natural-language
  ambiguity; the test passes or it doesn't.
- **Detectable regressions.** Refactor breaks something → tests fail
  → Claude sees the failure → fixes it. The loop is automatic.
- **Bounded blast radius.** Each cycle is small. Reverting is easy.
- **Forces explicit acceptance criteria.** The test you wrote is the
  acceptance criterion. No "looks good to me."
- **Avoids the "200-line dump."** Claude (or any LLM) tends to over-
  generate. TDD restrains it: write only enough code to make _this_
  test pass.

### How to drive the loop

Give Claude:

1. **The behavior you want, in one sentence.** ("Refunds > $5000
   should require a manager-approval token.")
2. **An example input/output.** A concrete case beats a thousand
   abstractions.
3. **The smallest acceptable test.** Don't ask for "comprehensive
   coverage" yet. Ask for one failing test that pins this case.

Then iterate. Two failures and Claude is on it; six failures means
you need to step back, simplify the test, and re-anchor.

### Anti-patterns

- **Skipping RED.** "Implement this; we'll write tests later." LLMs
  will produce plausible-looking code with no behavioral pin. Tests
  later = tests never.
- **Tests as decorations.** Tests should _fail_ before the change
  and _pass_ after. If a test passes before any code is written, it
  isn't testing the new behavior.
- **One big test for the whole feature.** Slice. Three small tests
  catch more than one huge test.
- **Mocking everything.** Mocks are scaffolding; tests of pure
  functions are gold. Don't mock what you can call directly.
- **Treating Claude's output as final.** It's a _draft_. Refactor
  it. Rename badly-chosen identifiers. Cut dead code. Your repo, your
  taste.

---

## 5. Plan mode + TDD = the production loop

Combine them:

```
[USER]      We need to add the manager-approval workflow for refunds > $5k.
[CLAUDE]    (plan mode) Plan:
              1. New test: tests/refunds/test_high_value_approval.py
              2. New module: app/refunds/approval.py
              3. Modify: app/api/refunds.py to call the approval flow
              4. Modify: app/hooks/refund_cap.py to defer to approval
              ...
[USER]      Approve. But: move the approval logic into app/approvals/, not refunds/.
[CLAUDE]    (executes the plan with that change)
            -- RED: writes failing test
            -- GREEN: implements approval; test passes
            -- REFACTOR: extracts ApprovalRequest dataclass
[USER]      Add a test for "approval already used" — token replay protection.
[CLAUDE]    (RED → GREEN → REFACTOR)
[USER]      Looks good. Open PR.
```

Plan mode anchors the macro structure; TDD anchors the micro
correctness. You retain control at both levels. The agent never
goes off-piste because the loop's _invariants_ (failing test, plan
approval, file scope) are enforced by the harness, not by hope.

---

## 6. Two-phase commit (CS lens)

Plan mode is a _two-phase commit_: prepare (plan) → commit (execute).
The classic 2PC properties apply:

- **Idempotent prepare.** Asking for a plan twice should yield
  equivalent plans (modulo model nondeterminism).
- **Coordinator role.** _You_ are the coordinator. You decide commit
  or abort. The agent is the participant.
- **Abort path.** If you reject the plan, no state has changed.
  Read-only phase 1 is the basis of this guarantee.
- **No retry without prepare.** Don't bypass the plan to "save time."
  That defeats the purpose.

The exam may ask "what is the equivalent of plan mode in distributed
systems?" → two-phase commit / dry-run.

---

## 7. Scenario answer

"Refactor `auth.py`" touching 12 files → **use plan mode**.

- Multi-file scope.
- Touches authentication (high blast radius).
- Likely involves removing or modifying public APIs (other callers
  affected).
- You want to see the full diff _before_ it's applied so you can
  approve / push back.

Plan mode would be **wasted** if the request were "rename `loginUser`
to `login_user` in `auth.py`" — single file, mechanical, trivially
revertible. Direct-execution there, plan mode for the refactor.

---

## Mini-exercise

→ [E5.3 — Plan or no plan?](../exercises/README.md#e53)

## Copilot drill

> _"Here is a 14-step plan Claude produced for refactoring our
> billing pipeline (paste). Audit it against the 'good plan'
> checklist (file list with rationale, order, risks, acceptance,
> uncertainties). Identify the three weakest steps and rewrite them.
> Identify the missing step (hint: think about deployment /
> migration). Output the corrected plan."_

## Key takeaways

- **Plan mode = two-phase commit.** Phase 1 read-only; phase 2
  applies only after user approval.
- Use plan mode for **multi-file**, **hard-to-revert**, **wide-
  blast-radius** changes. Skip it for one-line edits and tight TDD
  iteration.
- **Good plans** have file lists with rationale, order, risks,
  acceptance criteria, and explicit uncertainties.
- **TDD with Claude (RED → GREEN → REFACTOR)** is the production
  micro-loop. The failing test is the spec.
- Plan mode + TDD = the production loop: macro structure +
  micro correctness.
- Two-phase commit, dry runs, `terraform plan`, `make -n` — same
  pattern across the industry.
