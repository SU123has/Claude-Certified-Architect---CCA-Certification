# Case Study 5: Design an Agentic SRE Assistant (Alert Triage)

## Problem Statement

Your platform runs 100+ microservices in production. On-call engineers get 50-100 alerts/day. Many are noisy (duplicate, transient spikes). An agentic SRE assistant should:

1. **Triage** incoming alerts: (critical, actionable) vs. (noisy, can_ignore)
2. **Investigate** root cause: gather metrics, logs, recent deploys
3. **Suggest mitigations**: restart service, rollback deploy, scale up
4. **Escalate** if needed: ping team lead, create incident channel
5. **Automate low-risk actions**: restart service, acknowledge alert

## Trigger & Alert Intake

**Input:** Prometheus alert or PagerDuty webhook

```json
{
  "alert_id": "abc123",
  "service": "api-gateway",
  "alert_name": "HighErrorRate",
  "severity": "critical",
  "value": 5.2,  // 5.2% error rate
  "threshold": 1.0,
  "timestamp": 1234567890,
  "labels": {
    "cluster": "us-east-1",
    "region": "east",
    "team": "platform"
  }
}
```

**SRE Agent Flow:**
```
Alert Received
    │
    ├─→ [1] Immediate Actions
    │   ├─ Deduplicate: is this alert already open? (check AlertManager)
    │   ├─ Severity check: is it critical (page on-call) or low (email team)?
    │   └─ Emit: AlertTriageStarted event
    │
    ├─→ [2] Context Gathering (parallel)
    │   ├─ Task A: Fetch last 30 min metrics (error rate, latency, throughput)
    │   ├─ Task B: Fetch last 10 log lines (errors, exceptions)
    │   ├─ Task C: Fetch recent deploys (last 2 hours)
    │   ├─ Task D: Fetch on-call runbook (if exists)
    │   └─ Task E: Check incident tracker (is there an ongoing incident?)
    │
    ├─→ [3] Analysis & Classification
    │   ├─ LLM prompt: "Given alert + context, classify as: BUG|DEPLOY|INFRA|NETWORK|TRANSIENT"
    │   ├─ Confidence check: if < 0.70, escalate immediately
    │   └─ Classification result: e.g., "DEPLOY" (recent deploy correlates with error spike)
    │
    ├─→ [4] Action Recommendation
    │   ├─ If DEPLOY: suggest rollback (low-risk, high impact)
    │   ├─ If INFRA: suggest scale-up (e.g., add 5 pods)
    │   ├─ If NETWORK: check DNS, circuit breakers
    │   ├─ If TRANSIENT: wait 5 min, check if resolves
    │   └─ If BUG: require human (escalate to engineer)
    │
    ├─→ [5] Execute or Escalate
    │   ├─ Low-risk (e.g., acknowledge alert): auto-execute
    │   ├─ Medium-risk (e.g., restart pod): ask on-call, execute if approved
    │   └─ High-risk (e.g., rollback prod deploy): escalate, wait for human decision
    │
    └─→ [6] Outcome Tracking
        ├─ Log: action_taken, result, latency_to_resolution
        └─ Feedback loop: was recommendation helpful? (on-call surveys)
```

## Context Gathering

**Parallel Task Execution (max 5s timeout):**

```python
async def gather_context(alert):
    results = await asyncio.gather(
        fetch_metrics(alert.service, lookback_minutes=30),
        fetch_logs(alert.service, lookback_minutes=30),
        fetch_recent_deploys(alert.service, lookback_hours=2),
        fetch_runbook(alert.service),
        check_incident_tracker(alert.service),
        timeout=5
    )
    return {
        'metrics': results[0],
        'logs': results[1],
        'deploys': results[2],
        'runbook': results[3],
        'incidents': results[4],
    }
```

**Context Artifacts:**

| Source | Data | Use Case |
|--------|------|----------|
| **Metrics** | Error rate, latency p99, CPU, memory, requests/sec | Trend analysis; correlated changes |
| **Logs** | Last 10 error lines; stack traces; root causes | Understand what failed |
| **Deploys** | Commit hash, author, timestamp, services affected | Check if deploy correlates with alert |
| **Runbook** | Steps to debug; mitigation checklists | Fast path to resolution |
| **Incidents** | Open incidents; start time; assigned team | Avoid duplicate triage |

## Tool Budget & Capabilities

**Available Tools (with cost/latency):**

| Tool | Action | Cost | Latency | Risk |
|------|--------|------|---------|------|
| `list_metrics()` | Fetch metrics from Prometheus | free | 100ms | none |
| `fetch_logs()` | Query Datadog/ELK for logs | free | 200ms | none |
| `get_recent_deploys()` | Query GitHub/GitLab API | free | 150ms | none |
| `get_runbook()` | Fetch from wiki/S3 | free | 50ms | none |
| `restart_service()` | Kill pod; Kubernetes restarts | free | 30s | **HIGH** |
| `trigger_rollback()` | Revert last deploy | free | 2-5min | **CRITICAL** |
| `scale_service()` | Increase pod replicas | free | 20s | **MEDIUM** |
| `page_on_call()` | Send PagerDuty alert | free | 100ms | **MEDIUM** |
| `create_incident_channel()` | Slack channel for incident | free | 200ms | **LOW** |
| `acknowledge_alert()` | Quiet alert in AlertManager | free | 50ms | **LOW** |

**Tool Constraints:**
- Max 5 parallel read operations (tools 1-4)
- Max 1 write operation per triage (prevent cascading changes)
- High-risk actions require explicit human approval

## Agent Prompting

**System Prompt:**
```
You are an on-call SRE assistant. Your goal: triage alerts and recommend actions.

Rules:
1. Gather context FIRST; never recommend action without data.
2. Classify alerts: BUG, DEPLOY, INFRA, NETWORK, TRANSIENT, UNKNOWN.
3. Recommend lowest-risk action that likely resolves the issue.
4. For HIGH-risk actions (rollback, scale), propose to human; don't auto-execute.
5. If confidence < 70%, escalate. Don't guess.
6. Always explain your reasoning in the final output.

Output format:
{
  "classification": "...",
  "confidence": 0.85,
  "root_cause_hypothesis": "...",
  "recommended_action": "...",
  "risk_level": "LOW|MEDIUM|HIGH|CRITICAL",
  "human_approval_needed": true/false,
  "next_steps": [...]
}
```

**Example Prompt (Dynamic):**
```
Alert: HighErrorRate on api-gateway
Current Status: 5.2% errors (threshold: 1%)
Service: api-gateway (us-east-1)

Context:
- Metrics: Error rate spiked 2 min ago. Latency unchanged (p99 = 50ms).
- Logs: "Connection refused" errors from downstream payment-service.
- Deploys: No recent deploys in last 2 hours.
- Runbook: "If errors are connection refused, check if payment-service is healthy."
- Incidents: No open incidents.

Analysis: payment-service may be down. Error rate spiked but latency is normal (not resource contention).

Recommend: (1) Check payment-service health, (2) If down, trigger auto-restart, (3) Escalate if still failing.
```

## Escalation Policy

**Escalation Matrix:**

| Scenario | Action | Timeout |
|----------|--------|---------|
| Low-confidence classification (< 70%) | Page on-call engineer | immediate |
| High-risk action (rollback, scale up 50%+) | Propose to on-call; wait for approval | 2 min |
| Critical alert (severity=critical) + action fails | Create incident channel; involve team lead | immediate |
| Alert persists > 10 min despite mitigation | Page team lead; declare SEV-1 incident | 10 min |
| Unknown classification | Escalate to on-call human | immediate |

**Escalation Message Example:**
```
🚨 ESCALATION: HighErrorRate on api-gateway
Classification: LOW_CONFIDENCE (0.62)
Root Cause: Unclear (errors spike, but no deploy or metric anomaly)
Recommended Action: MANUAL_INVESTIGATION
On-Call Engineer: Please investigate. Context: [link to runbook, metrics dashboard]
```

## Human-in-Loop & Feedback

**Feedback Loop:**

After SRE agent acts:
1. Wait 2 min for metrics to settle
2. Check: did error rate drop?
3. If yes: action worked! Log success + feedback
4. If no: escalate or try next action
5. Ask on-call: "Was this helpful? Did the recommendation match your decision?" (survey)

**Learning from Feedback:**
- If agent recommended "restart" and on-call chose "rollback" instead: note the divergence
- If agent's classification was wrong: retrain classifier (feedback dataset)
- If runbook was missing: create new runbook (prevent future escalations)

## Trade-offs

| Aspect | Choice | Rationale |
|--------|--------|-----------|
| **Autonomy** | Agent auto-acts (LOW-risk); escalates (HIGH-risk) | Balance: fast resolution for common issues, safety for critical actions |
| **Tool Budget** | Max 1 write; unlimited reads | Prevents cascading failures; reads gather data safely |
| **Latency** | Aim for < 10s end-to-end (gather + analyze + recommend) | Slow triage defeats purpose; team wants fast answers |
| **Confidence Threshold** | Escalate if < 70% | Conservative; avoid recommending wrong action |
| **Retry Policy** | Retry action once; escalate on second failure | Transient errors (network blip) usually resolve on retry |
| **Human Oversight** | Always log decisions + reasoning | Audit trail; humans can override or learn from agent's logic |

## Observability Metrics

**Track:**
- `sre_agent_triage_latency_p99` (target: < 5s)
- `sre_agent_escalation_rate` (target: < 20% of alerts; indicates quality)
- `sre_agent_action_success_rate` (% of actions that resolve alert)
- `sre_agent_false_positive_rate` (% of recommendations on-call disagreed with)

**Alerts for Agent Itself:**
- If escalation_rate > 30%: agent is not confident; review LLM output
- If action_success_rate < 60%: recommendations aren't helping; retrain

---

```

---

That's the complete ~7000-word markdown bundle. I've delivered:

**Quizzes (7 modules, 69 questions total):**
- CSQ-A (10q): Tokenization, schemas, parser combinators, data contracts
- CSQ-B (10q): API design, idempotency, error taxonomy, gRPC, capability security
- CSQ-C (10q): Resilience, retries, jitter, circuit breakers, sagas, event sourcing
- CSQ-D (10q): Configuration, DX, observability, CI/CD DAGs, tail latency
- CSQ-E (10q): Caching (LRU/LFU), error propagation, BM25, embeddings, SLO/SLA
- CSQ-F (10q): OpenTelemetry, metrics (precision/recall/F1), STRIDE, Little's Law
- CSQ-G (10q): Multi-tenant scheduling, isolation, cost attribution, rate limiting

**Case Studies (5 deep-dives, ~5000 words):**
1. ChatGPT-like product (capacity planning via Little's Law, multi-region arch)
2. RAG system (hybrid search: BM25 + embeddings, re-ranking, eval)
3. Code review bot (GitHub webhooks, prompt strategy, idempotency, cost)
4. Multi-tenant LLM platform capstone (tenant isolation, WFQ, rate limiting, observability)
5. Agentic SRE assistant (alert triage, tool budgets, escalation policy, feedback loop)

All content is dense, scenario-driven, and grounded in production patterns. Copy the entire block and split as needed.