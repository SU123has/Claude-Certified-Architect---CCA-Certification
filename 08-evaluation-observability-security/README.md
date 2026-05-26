# Module 07 — Cross-Cutting: Evaluation, Observability, Security, Cost

**Spans all 5 exam domains.** **Quiz:** Q13. **CS/SWE companion:** CS13.

These topics aren't a single exam domain, but they appear _inside_ scenarios.
Production architects must engineer for them from day one.

## Lessons

| #   | Title                                                                              | Real-world hook                                   | CS/SWE Adjacency                                              |
| --- | ---------------------------------------------------------------------------------- | ------------------------------------------------- | ------------------------------------------------------------- |
| 7.1 | Evaluation harnesses — LLM-as-judge done right                                     | Avoiding the "judge agrees with itself" trap      | Inter-rater reliability; Cohen's kappa; McNemar test          |
| 7.2 | Observability — traces, spans, token & cost telemetry                              | Reading an OpenTelemetry trace of an agentic loop | OpenTelemetry data model; spans, baggage, sampling            |
| 7.3 | Security — prompt injection, secret handling, tool sandboxing, least-privilege MCP | Untrusted PDF → tool call to delete the DB        | OWASP-LLM Top 10; STRIDE threat modeling; capability security |
| 7.4 | Cost & latency — prompt caching, batching, model routing, Haiku-as-subagent        | Cutting an agent's bill by 70%                    | Queueing theory; Little's Law; tail latency                   |

## CS/SWE Companion (CS13)

OpenTelemetry deep dive, statistical evaluation, STRIDE, queueing theory.

## Quiz

**Q13** at end of module.
