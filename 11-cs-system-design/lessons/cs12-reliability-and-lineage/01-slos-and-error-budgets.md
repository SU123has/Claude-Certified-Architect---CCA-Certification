# CS12.1 — SLOs, SLIs, SLAs, error budgets

> _"Hope is not a strategy."_ — Google SRE Book.

Every production system has a reliability target — implicit or
explicit. Making it explicit is what separates "we want it to
work" from "we have a contract with ourselves about how much it's
allowed to be broken."

## The triplet

**SLI — Service Level Indicator.** A _measurement_. "Fraction of
HTTP requests that returned a 2xx in <500ms."

**SLO — Service Level Objective.** A _target_ on an SLI. "99.9%
of requests over a 30-day window return 2xx in <500ms."

**SLA — Service Level Agreement.** A _contract_ with users that
includes consequences for missing the SLO. "If we breach the SLO
two months in a row, customers get a 10% credit."

The mistake everyone makes is conflating these. **You set SLOs
for yourself; you write SLAs for customers.** SLOs are
_aspirational + binding_; SLAs are _legal + commercial_.

## Choosing SLIs (the four golden signals)

For a request-response service:

| Signal     | What it measures            | Example SLI                           |
| ---------- | --------------------------- | ------------------------------------- |
| Latency    | How long requests take      | p99 latency under 500ms               |
| Traffic    | How much demand             | Requests per second                   |
| Errors     | Fraction of failed requests | Fraction with 5xx or invalid response |
| Saturation | How "full" the service is   | CPU %, queue depth, connection pool   |

(Google SRE: "the four golden signals.")

For an agent system, add three:

- **Tool-call success rate.** Fraction of tool calls returning Ok.
- **Hallucination rate.** Fraction of factual claims that fail
  provenance check.
- **Escalation rate.** Fraction of conversations correctly routed
  to humans (sampled).

## The 9s table you must memorize

| SLO     | Allowed downtime per 30 days | Allowed downtime per year |
| ------- | ---------------------------- | ------------------------- |
| 99%     | 7h 12m                       | 3d 15h 36m                |
| 99.5%   | 3h 36m                       | 1d 19h 48m                |
| 99.9%   | 43m 12s                      | 8h 45m 36s                |
| 99.95%  | 21m 36s                      | 4h 22m 48s                |
| 99.99%  | 4m 19s                       | 52m 36s                   |
| 99.999% | 26s                          | 5m 16s                    |

**Each additional 9 is 10× harder.** The cost is also ~10× higher
(more replicas, more on-call, more sophisticated failover, more
testing).

Almost no internal-facing system needs more than 99.9%. Almost no
customer-facing system needs more than 99.95% on the application
tier (the network and DNS are bigger contributors to user-
perceived downtime).

## Error budgets

If your SLO is 99.9%, your **error budget** is 0.1%. Over a
30-day month that's ~43 minutes of "allowed" downtime.

**Why this matters.** It converts reliability from an
_aspiration_ into a _resource_ you can spend:

- "We've used 60% of this month's error budget; pause risky
  deploys until next month's reset."
- "We have a long tail of users on bad mobile networks; their
  failures consume budget. Either fix them or accept they're not
  in scope."
- "The new feature is unstable. The team owes the SRE org X
  minutes of error budget before they can ship the next risky
  thing."

The point is **codified tradeoffs** between reliability and
velocity. Without an error budget, every outage feels like a
crisis; with one, you have an accounting that lets you decide.

## Why "100% uptime" is wrong

Two reasons:

1. **It's not free.** The cost curve of nines is roughly geometric;
   100% is infinite cost.
2. **It's not testable.** A system that has never failed has never
   been pushed against its failure modes. You don't know whether
   your runbooks work, whether your alerts fire, whether your on-
   call can be paged.

Netflix famously injects failure deliberately (Chaos Monkey). The
modern interpretation: **deliberately spend some error budget on
fire drills**. Practice the recovery so the recovery works.

## The agent twist

For LLM systems, "uptime" is the wrong frame. You want SLOs over
_correctness_, not just _availability_:

| SLI                        | Example SLO                                                 |
| -------------------------- | ----------------------------------------------------------- |
| Citation-validity rate     | ≥98% of cited quotes verified verbatim                      |
| Routing accuracy (sampled) | ≥95% of routed conversations matched human triage decision  |
| Tool-call success rate     | ≥99% of tool calls return Ok or a typed Err (no exceptions) |
| Hallucination escape rate  | ≤0.5% of facts in user-visible output that fail post-check  |
| Time-to-first-token (p99)  | ≤1.5s                                                       |
| End-to-end p99 latency     | ≤8s                                                         |

These are SLIs _for the LLM behavior itself_, not for the
infrastructure under it. M07 (evals) is how you measure them
defensively; this lesson is how you commit to numbers.

## What to memorize

- SLI = measurement, SLO = target, SLA = contract.
- The 9s table; each 9 ≈ 10× cost.
- Error budget = 1 - SLO; spend it deliberately.
- Four golden signals: latency, traffic, errors, saturation.
- For agents, add: tool-success, hallucination rate, escalation accuracy.
- "100% uptime" is unaffordable and untested.

## Reading

- Google SRE book, ch. 4 — _Service Level Objectives_.
- Beyer et al., _Site Reliability Engineering_ (2016) — the foundational text.
- _The Site Reliability Workbook_ (2018) — applied chapters on SLO design.
- Casey Rosenthal & Nora Jones, _Chaos Engineering_ (2020).
