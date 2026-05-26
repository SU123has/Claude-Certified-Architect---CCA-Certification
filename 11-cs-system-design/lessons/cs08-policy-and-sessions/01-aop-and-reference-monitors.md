# CS8 — Aspect-oriented programming, policy-as-code, reference monitors

**Maps to Module 04 lesson 4.5 (hooks).**

Hooks are not a novel invention; they are a re-discovery of three
established patterns. Knowing the names lets you defend the design
on the exam and in security reviews.

## 1. Aspect-oriented programming (AOP)

Kiczales et al., _Aspect-Oriented Programming_ (ECOOP 1997).

Problem AOP solves: **cross-cutting concerns** (logging, security,
caching, transactions) that, if implemented inline, scatter and
tangle through every function.

Vocabulary:

- **Join point.** A location in program execution where behavior can
  be augmented (a function call, a method entry, an exception).
- **Pointcut.** A _predicate_ matching a set of join points
  ("every call to `request_refund`").
- **Advice.** Code that runs at matched join points (`before`,
  `after`, `around`).
- **Aspect.** A bundle of pointcuts + advice as a unit.

Hooks map directly:

| AOP concept | Agent equivalent                                 |
| ----------- | ------------------------------------------------ |
| Join point  | Tool call, prompt submission, session start      |
| Pointcut    | Tool name match (`pre.register("refund", …)`)    |
| Advice      | The hook function                                |
| Aspect      | A bundle of related hooks (refund policy aspect) |
| `before`    | `PreToolUse`                                     |
| `after`     | `PostToolUse`                                    |
| `around`    | A hook that can both modify args and result      |

Production AOP frameworks: AspectJ (Java), Spring AOP, PostSharp
(C#). The _idea_ is identical to hooks. The _value_ is identical:
**enforce cross-cutting policy without scattering it through the
code (or the prompt).**

## 2. Reference monitor (Anderson, 1972)

A _reference monitor_ is the security-theory abstraction for "the
thing that checks every access." Three properties (from the original
Anderson Report):

1. **Always invoked.** No access bypasses it. (Hooks: registered
   centrally; the agent host cannot skip them.)
2. **Tamper-proof.** Cannot be modified by the subject it controls.
   (Hooks: managed out-of-band from the agent; the model cannot edit
   hook code.)
3. **Verifiable.** Small and simple enough to audit. (Hooks: each
   is a short, testable function with a structured decision.)

Concrete examples through history:

- The OS kernel's permission check on every syscall.
- A web framework's auth middleware.
- A network firewall's per-packet ACL check.
- **An agent hook.**

If your "security control" lacks one of these three properties, it
isn't a reference monitor — it's a suggestion.

**This is why prompts cannot enforce policy.** A prompt is not
"always invoked" (it's advisory), nor "tamper-proof" (injection
defeats it), nor "verifiable" (you cannot prove what a prompt does
without exhaustively testing the model). It fails on all three.

## 3. Policy-as-code (OPA, Rego)

The 2010s pattern of expressing security/business rules in a dedicated
declarative language, version-controlled, evaluated by a sidecar.

Examples:

- **Open Policy Agent (OPA) / Rego.** Generic policy language;
  Kubernetes admission controllers; service mesh ACLs.
- **AWS IAM policies (JSON).** Declarative; evaluated on every API
  call.
- **Sentinel (HashiCorp).** Terraform plan-time policy enforcement.

Common shape:

```rego
package agent.refund

deny[reason] {
  input.tool == "request_refund"
  input.args.amount > 5000
  reason := "Refunds >$5000 require human approval"
}

allow {
  count(deny) == 0
}
```

Agent hooks are a _programmatic_ version of the same idea. The trade-
off:

- **Code hooks**: full language; can do arbitrary computation; harder
  to formally verify; tests are the verification layer.
- **Declarative policy**: smaller surface; easier to verify; less
  expressive (sometimes fine, sometimes a blocker).

A production agent often uses **both**: declarative for the simple
rules (caps, allow-lists), code for the rules that need to look up
external state.

## 4. Middleware

Web frameworks (Django, Express, Rack, ASP.NET) all converged on the
_middleware_ pattern: a request flows through a stack of layers; each
layer can pre-process, post-process, short-circuit. Hooks are
middleware for tool calls.

```
request → auth_mw → ratelimit_mw → routing → handler → response_mw → response
tool_call → pre_hooks → tool_impl → post_hooks → result
```

Same shape, same composition rules:

- **Order matters.** Auth before rate-limit (or vice versa) gives
  different semantics.
- **Each layer is small and single-purpose.**
- **A layer can short-circuit** (auth fails → return immediately;
  hook blocks → don't call the tool).

## 5. Hook design checklist

For each new hook, answer:

1. **Event:** `PreToolUse` / `PostToolUse` / `UserPromptSubmit` /
   `SessionStart` / etc.
2. **Pointcut:** which tool(s) does it apply to?
3. **Decision shape:** allow / block / modify.
4. **Reason text:** clear, actionable, so the model can recover.
5. **Audit log:** what's recorded (input, decision, reason, latency)?
6. **Testability:** is it pure enough to unit-test in isolation?
7. **Ordering:** does it depend on / conflict with other hooks?
8. **Failure mode:** what happens if the hook itself crashes?
   (Recommendation: fail-closed for security hooks, fail-open for
   non-critical hooks; the policy must be explicit either way.)

## 6. Anti-patterns

- **Putting business logic in hooks** that should live in the tool.
  Hooks are policy; tools are mechanism.
- **Mutating tool args in unexpected ways** (silently substituting
  values without surfacing the modification in `reason`).
- **Hooks that depend on other hooks running first.** Brittle ordering
  invariants. Make hooks independent.
- **Logging PII in hook audit logs.** Hooks see raw args/results;
  redact in the _audit emitter_, not in the hook decision.
- **Treating hooks as documentation.** They're code; they need tests
  and reviews.

## 7. Connection to organizational compliance

Hooks fit naturally into a compliance posture:

- **Discoverable.** All policies live in code; you can grep them.
- **Reviewable.** Pull requests; security team can be required
  reviewers on hook changes.
- **Auditable.** Each hook decision is logged; SOC2 / HIPAA / PCI
  controls map to specific hook IDs.
- **Provable.** Coverage tests demonstrate the hook _fires_ on every
  policy-relevant input.

Compare to "we asked the model nicely in the system prompt." That
isn't a control; it isn't reviewable; it isn't provable. Auditors
will reject it.

## Further reading

- Anderson, _Computer Security Technology Planning Study_ (1972)
- Kiczales et al., _Aspect-Oriented Programming_ (ECOOP 1997)
- Sandhu, _Role-Based Access Control Models_ (1996)
- OPA documentation & Rego tutorials
- Anthropic, _Hooks reference_ (the docs you just studied)
