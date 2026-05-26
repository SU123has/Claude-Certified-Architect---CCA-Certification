"""Tests for the tool handlers (in-memory back-end)."""

from __future__ import annotations

from tools import Backend, ToolContext, HANDLERS


def _ctx() -> ToolContext:
    return ToolContext(backend=Backend().seed())


def test_lookup_customer_found() -> None:
    ctx = _ctx()
    out = HANDLERS["lookup_customer"](ctx, {"customer_id": "C-100"})
    assert out["customer_id"] == "C-100"
    assert out["name"] == "Alex Kim"


def test_lookup_customer_missing_returns_error_dict() -> None:
    ctx = _ctx()
    out = HANDLERS["lookup_customer"](ctx, {"customer_id": "C-404"})
    assert out["error"] == "customer_not_found"


def test_search_orders_filters_by_customer_and_window() -> None:
    ctx = _ctx()
    out = HANDLERS["search_orders"](ctx, {"customer_id": "C-100", "days_back": 90})
    ids = {o["order_id"] for o in out["orders"]}
    # O-1001 and O-1002 are within 90d for C-100. O-9999 is 200d old → excluded.
    assert "O-1001" in ids
    assert "O-1002" in ids
    assert "O-9999" not in ids


def test_search_orders_default_days_back() -> None:
    ctx = _ctx()
    out = HANDLERS["search_orders"](ctx, {"customer_id": "C-100"})
    # Default 90; O-9999 (200d) excluded.
    assert all(o["order_id"] != "O-9999" for o in out["orders"])


def test_issue_refund_immediate() -> None:
    ctx = _ctx()
    out = HANDLERS["issue_refund"](ctx, {
        "order_id": "O-1001", "amount": 30, "reason": "damaged",
    })
    assert out["status"] == "refunded"
    assert out["amount"] == 30
    assert len(ctx.backend.refunds) == 1


def test_issue_refund_queued_when_over_auto_cap() -> None:
    ctx = _ctx()
    out = HANDLERS["issue_refund"](ctx, {
        "order_id": "O-2001", "amount": 800, "reason": "damaged",
    })
    assert out["status"] == "queued_for_approval"
    assert out["queue_reference"].startswith("APPROVAL-")
    assert len(ctx.backend.approval_queue) == 1
    assert len(ctx.backend.refunds) == 0


def test_issue_refund_unknown_order() -> None:
    ctx = _ctx()
    out = HANDLERS["issue_refund"](ctx, {
        "order_id": "O-0", "amount": 30, "reason": "x",
    })
    assert out["error"] == "order_not_found"


def test_issue_refund_old_order_queued() -> None:
    ctx = _ctx()
    out = HANDLERS["issue_refund"](ctx, {
        "order_id": "O-9999", "amount": 10, "reason": "late issue",
    })
    assert out["status"] == "queued_for_approval"


def test_escalate_to_human_appends_record() -> None:
    ctx = _ctx()
    out = HANDLERS["escalate_to_human"](ctx, {
        "reason": "out_of_scope", "summary": "wants address change",
    })
    assert out["status"] == "escalated"
    assert ctx.backend.escalations[0]["reason"] == "out_of_scope"


def test_search_orders_unknown_customer_returns_not_found_error() -> None:
    """An unresolvable customer scope is an error, not an empty hit."""
    ctx = _ctx()
    out = HANDLERS["search_orders"](ctx, {"customer_id": "C-DOES-NOT-EXIST"})
    assert out.get("error") == "customer_not_found"
    assert out.get("customer_id") == "C-DOES-NOT-EXIST"
    # Critically: no ``orders`` key advertising a false-empty result.
    assert "orders" not in out or out.get("orders") == []
    # Must be distinguishable from the empty-but-valid branch.
    assert out.get("status") != "no_matches"


def test_search_orders_valid_customer_no_orders_in_window_marks_no_matches() -> None:
    """Known customer + zero hits in the window → status='no_matches',
    distinguishable from the customer_not_found error."""
    ctx = _ctx()
    # C-100 has O-9999 at 200 days; days_back=1 yields zero hits but the
    # customer scope IS valid.
    out = HANDLERS["search_orders"](ctx, {"customer_id": "C-100", "days_back": 1})
    assert out["orders"] == []
    assert out["count"] == 0
    assert out["status"] == "no_matches"
    assert "error" not in out


def test_search_orders_hits_have_no_status_field() -> None:
    """When there are hits, status is omitted so the shape stays minimal."""
    ctx = _ctx()
    out = HANDLERS["search_orders"](ctx, {"customer_id": "C-100", "days_back": 90})
    assert out["count"] >= 1
    assert "status" not in out
    assert "error" not in out
