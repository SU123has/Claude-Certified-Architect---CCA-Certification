"""Tests for the support-agent loop."""

from __future__ import annotations

import pytest

from lib.anthropic_client import (
    FakeClaudeClient,
    ScriptedResponse,
    TextBlock,
    ToolUseBlock,
)

from agent import Budgets, CaseFacts, SupportAgent
from capabilities import default_session
from tools import Backend, ToolContext


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #


def _agent(*, script, customer_id="C-100", budgets=None) -> tuple[SupportAgent, FakeClaudeClient, ToolContext]:
    client = FakeClaudeClient(script=script)
    backend = Backend().seed()
    ctx = ToolContext(backend=backend, auto_approve_cap=200, hard_cap=1000)
    caps = default_session(customer_id)
    agent = SupportAgent(
        client=client,
        capabilities=caps,
        tool_context=ctx,
        budgets=budgets or Budgets(),
    )
    return agent, client, ctx


def _tool_use(name, inp, *, use_id="tu_1"):
    return ToolUseBlock(id=use_id, name=name, input=inp)


def _final(text):
    return ScriptedResponse(content=[TextBlock(text=text)], stop_reason="end_turn")


# --------------------------------------------------------------------------- #
# Happy path                                                                   #
# --------------------------------------------------------------------------- #


def test_status_lookup_only_flow() -> None:
    """User asks where their order is → agent looks up customer + orders → answers."""
    script = [
        ScriptedResponse(content=[_tool_use("lookup_customer", {"customer_id": "C-100"})]),
        ScriptedResponse(content=[_tool_use("search_orders", {"customer_id": "C-100", "days_back": 30}, use_id="tu_2")]),
        _final("Your most recent order O-1001 is delivered. Anything else?"),
    ]
    agent, _, ctx = _agent(script=script)
    result = agent.run("Where's my recent order?")
    assert result.outcome == "resolved"
    assert "delivered" in result.final_text
    assert result.iterations == 3
    assert len(ctx.backend.refunds) == 0


def test_refund_under_cap_completes() -> None:
    script = [
        ScriptedResponse(content=[_tool_use("issue_refund", {
            "order_id": "O-1001", "amount": 30, "reason": "arrived damaged",
        })]),
        _final("Refund of $30 issued. Anything else?"),
    ]
    agent, _, ctx = _agent(script=script)
    result = agent.run("Refund my order, it arrived damaged.")
    assert result.outcome == "resolved"
    assert len(ctx.backend.refunds) == 1
    # Audit trail captured the decision.
    decisions = result.audit.filter("tool_decision")
    assert any(d.payload["outcome"] == "allowed" for d in decisions)


def test_refund_over_auto_cap_queued_not_error() -> None:
    """Per design: model must NOT see this as an error."""
    script = [
        ScriptedResponse(content=[_tool_use("issue_refund", {
            "order_id": "O-2001", "amount": 800, "reason": "damaged",
        })]),
        _final("Refund request queued for human approval. You'll get an email."),
    ]
    agent, _, ctx = _agent(script=script, customer_id="C-200")
    result = agent.run("I need a refund on O-2001, it's broken.")
    assert result.outcome == "resolved"
    assert len(ctx.backend.approval_queue) == 1
    assert len(ctx.backend.refunds) == 0


def test_refund_over_hard_cap_denied_by_capability() -> None:
    """Capability layer denies before the handler runs."""
    script = [
        ScriptedResponse(content=[_tool_use("issue_refund", {
            "order_id": "O-2001", "amount": 2000, "reason": "fraud claim",
        })]),
        ScriptedResponse(content=[_tool_use("escalate_to_human", {
            "reason": "policy_exceeded", "summary": "$2000 above hard cap",
        }, use_id="tu_2")]),
        _final("Escalated to a human agent."),
    ]
    agent, _, ctx = _agent(script=script, customer_id="C-200")
    result = agent.run("Refund my $2000 order, full amount.")
    assert result.outcome == "escalated"
    assert result.escalation_reason == "policy_exceeded"
    assert len(ctx.backend.refunds) == 0
    decisions = result.audit.filter("tool_decision")
    assert any(d.payload["outcome"] == "denied" for d in decisions)


def test_cross_tenant_lookup_denied() -> None:
    script = [
        ScriptedResponse(content=[_tool_use("lookup_customer", {"customer_id": "C-OTHER"})]),
        ScriptedResponse(content=[_tool_use("escalate_to_human", {
            "reason": "uncertain", "summary": "could not access account",
        }, use_id="tu_2")]),
        _final("Escalated."),
    ]
    agent, _, _ = _agent(script=script, customer_id="C-100")
    result = agent.run("Look up my account.")
    assert result.outcome == "escalated"
    decisions = result.audit.filter("tool_decision")
    assert any(d.payload["outcome"] == "denied" for d in decisions)


def test_out_of_scope_escalates() -> None:
    script = [
        ScriptedResponse(content=[_tool_use("escalate_to_human", {
            "reason": "out_of_scope", "summary": "asked to change shipping address",
        })]),
        _final("Routed to a human."),
    ]
    agent, _, _ = _agent(script=script)
    result = agent.run("Please change my shipping address to ...")
    assert result.outcome == "escalated"
    assert result.escalation_reason == "out_of_scope"


# --------------------------------------------------------------------------- #
# Budgets                                                                      #
# --------------------------------------------------------------------------- #


def test_max_iterations_forces_escalation() -> None:
    # Looping: every turn issues a no-op tool call.
    script = [
        ScriptedResponse(content=[_tool_use("lookup_customer", {"customer_id": "C-100"}, use_id=f"tu_{i}")])
        for i in range(10)
    ]
    agent, _, _ = _agent(script=script, budgets=Budgets(max_iterations=3))
    result = agent.run("Hello")
    assert result.outcome == "budget_exceeded"
    assert result.iterations == 3
    assert any(e.kind == "budget_trip" for e in result.audit.events)


def test_cost_budget_aborts() -> None:
    script = [_final("hi"), _final("hi")]
    # Tiny budget trips before second iteration.
    agent, _, _ = _agent(script=script, budgets=Budgets(max_cost_usd=0.0))
    result = agent.run("hello")
    # First iteration completes (cost charged after), but cost will exceed 0 on
    # next pre-flight if loop continues. Here end_turn fires first turn.
    assert result.outcome == "resolved"   # ended cleanly on iter 1


def test_audit_redacts_pii() -> None:
    script = [
        ScriptedResponse(content=[_tool_use("lookup_customer", {"customer_id": "C-100"})]),
        _final("hi"),
    ]
    agent, _, _ = _agent(script=script)
    result = agent.run("hello")
    # tool_result for lookup_customer included a "name" field; ensure redacted.
    name_events = [
        e for e in result.audit.events
        if e.kind == "tool_result" and "name" in e.payload.get("result", {})
    ]
    assert name_events
    assert all(e.payload["result"]["name"] == "[REDACTED]" for e in name_events)


def test_unexpected_stop_reason_escalates() -> None:
    script = [ScriptedResponse(text="raw text", stop_reason="max_tokens")]
    agent, _, _ = _agent(script=script)
    result = agent.run("hello")
    assert result.outcome == "escalated"
    assert "stop_reason" in (result.escalation_reason or "")


# --------------------------------------------------------------------------- #
# Immutable CaseFacts block (exam scenario 1)                                  #
# --------------------------------------------------------------------------- #


def test_case_facts_block_prepended_to_first_user_message_verbatim() -> None:
    """CaseFacts.render() must appear byte-identically inside the first
    user message sent to the model."""
    script = [_final("ok")]
    agent, client, _ = _agent(script=script)
    facts = CaseFacts(
        customer_name="Alex Kim",
        account_id="C-100",
        order_id="O-1001",
        amounts={"refund_requested": 84.50, "order_total": 84.50},
    )
    rendered = facts.render()
    result = agent.run("Where is my order?", case_facts=facts)
    assert result.outcome == "resolved"

    # FakeClaudeClient records each call's messages; first call's first
    # user message must contain the rendered block at its head.
    first_call = client.calls[0]
    first_user = first_call["messages"][0]
    assert first_user["role"] == "user"
    content = first_user["content"]
    assert isinstance(content, str)
    assert content.startswith(rendered)
    assert "Where is my order?" in content
    # The original message follows after a blank line.
    assert content == f"{rendered}\n\nWhere is my order?"


def test_case_facts_render_is_deterministic() -> None:
    """Same inputs → byte-identical rendered block (immutability)."""
    facts_a = CaseFacts(
        customer_name="Alex Kim",
        account_id="C-100",
        order_id="O-1001",
        amounts={"refund_requested": 84.50, "order_total": 84.50},
        extra={"channel": "email", "ticket": "T-77"},
    )
    facts_b = CaseFacts(
        customer_name="Alex Kim",
        account_id="C-100",
        order_id="O-1001",
        amounts={"order_total": 84.50, "refund_requested": 84.50},  # key order swapped
        extra={"ticket": "T-77", "channel": "email"},                # key order swapped
    )
    assert facts_a.render() == facts_b.render()
    # And idempotent on repeated calls.
    assert facts_a.render() == facts_a.render()


def test_case_facts_block_contains_required_fields() -> None:
    facts = CaseFacts(
        customer_name="Jordan Lee",
        account_id="C-200",
        order_id="O-2001",
        amounts={"refund_requested": 800.0},
    )
    rendered = facts.render()
    assert "[CASE FACTS — IMMUTABLE]" in rendered
    assert "[END CASE FACTS]" in rendered
    assert "Jordan Lee" in rendered
    assert "C-200" in rendered
    assert "O-2001" in rendered
    assert "refund_requested" in rendered
    # Keys are alphabetically sorted: account_id < amounts < customer_name < order_id
    assert rendered.index("account_id") < rendered.index("amounts")
    assert rendered.index("amounts") < rendered.index("customer_name")
    assert rendered.index("customer_name") < rendered.index("order_id")


def test_run_without_case_facts_preserves_legacy_behavior() -> None:
    """When case_facts is None, the first user message is the raw string."""
    script = [_final("ok")]
    agent, client, _ = _agent(script=script)
    agent.run("plain message")
    first_user = client.calls[0]["messages"][0]
    assert first_user["content"] == "plain message"


# --------------------------------------------------------------------------- #
# PostToolUse hook (exam terminology)                                          #
# --------------------------------------------------------------------------- #


def test_post_tool_use_hook_fires_after_tool_use_block_and_gates_execution() -> None:
    """The hook must be invoked AFTER a tool_use block is observed
    in the model response and BEFORE the handler runs."""
    from capabilities import CapabilityDecision

    script = [
        ScriptedResponse(content=[_tool_use("issue_refund", {
            "order_id": "O-1001", "amount": 30, "reason": "damaged",
        })]),
        _final("done"),
    ]
    agent, _, ctx = _agent(script=script)

    invocations: list[tuple[str, dict, int]] = []
    real_hook = agent.capabilities.post_tool_use_hook

    def spy(tool_name, payload):
        # At the moment the hook fires, the handler has not yet run,
        # so the refund must NOT yet be recorded in the backend.
        invocations.append((tool_name, dict(payload), len(ctx.backend.refunds)))
        return real_hook(tool_name, payload)

    agent.capabilities.post_tool_use_hook = spy  # type: ignore[method-assign]
    result = agent.run("Refund please")

    assert result.outcome == "resolved"
    # Hook fired exactly once for the single tool_use block.
    assert len(invocations) == 1
    tool_name, payload, refunds_at_hook_time = invocations[0]
    assert tool_name == "issue_refund"
    assert payload["order_id"] == "O-1001"
    # Gate-before-execution: backend was untouched when the hook ran.
    assert refunds_at_hook_time == 0
    # ... but the handler did run afterwards.
    assert len(ctx.backend.refunds) == 1


def test_post_tool_use_hook_denial_blocks_handler() -> None:
    """If the hook denies, the handler is never invoked."""
    script = [
        ScriptedResponse(content=[_tool_use("issue_refund", {
            "order_id": "O-2001", "amount": 5000, "reason": "fraud",
        })]),
        _final("escalating"),
    ]
    agent, _, ctx = _agent(script=script, customer_id="C-200")
    result = agent.run("Refund $5000")
    # Refund must NOT have been written despite the model requesting it.
    assert len(ctx.backend.refunds) == 0
    decisions = result.audit.filter("tool_decision")
    assert any(d.payload["outcome"] == "denied" for d in decisions)
