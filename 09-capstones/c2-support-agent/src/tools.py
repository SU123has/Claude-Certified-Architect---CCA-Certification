"""In-memory back-end + tool handlers.

The handlers are the *executable* side of the schemas. They are
pure-Python deterministic stubs in this capstone; in production
they'd be CRM API calls.

Each handler:

- Takes a validated payload dict.
- Returns a JSON-serializable dict that becomes the
  `tool_result` content.
- Never raises; structural failure modes are returned as
  `{"error": ..., "code": ...}` results so the model can react.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from policy import decide_refund


# --------------------------------------------------------------------------- #
# In-memory back-end                                                           #
# --------------------------------------------------------------------------- #


@dataclass
class _Customer:
    customer_id: str
    name: str
    tier: str        # "standard" | "vip"
    flags: list[str] = field(default_factory=list)


@dataclass
class _Order:
    order_id: str
    customer_id: str
    total: float
    status: str       # "delivered" | "in_transit" | "cancelled"
    placed_at: date


@dataclass
class Backend:
    """Mockable customer + order store, plus refund + escalation queues."""
    customers: dict[str, _Customer] = field(default_factory=dict)
    orders: dict[str, _Order] = field(default_factory=dict)
    refunds: list[dict[str, Any]] = field(default_factory=list)
    approval_queue: list[dict[str, Any]] = field(default_factory=list)
    escalations: list[dict[str, Any]] = field(default_factory=list)
    today: date = field(default_factory=lambda: date(2026, 5, 26))

    def seed(self) -> "Backend":
        self.customers["C-100"] = _Customer("C-100", "Alex Kim", "standard")
        self.customers["C-200"] = _Customer("C-200", "Jordan Lee", "vip")
        self.orders["O-1001"] = _Order("O-1001", "C-100", 84.50, "delivered",
                                        self.today - timedelta(days=8))
        self.orders["O-1002"] = _Order("O-1002", "C-100", 320.00, "delivered",
                                        self.today - timedelta(days=30))
        self.orders["O-2001"] = _Order("O-2001", "C-200", 1200.00, "delivered",
                                        self.today - timedelta(days=5))
        self.orders["O-9999"] = _Order("O-9999", "C-100", 50.00, "delivered",
                                        self.today - timedelta(days=200))
        return self


# --------------------------------------------------------------------------- #
# Tool handlers                                                                #
# --------------------------------------------------------------------------- #


@dataclass
class ToolContext:
    backend: Backend
    auto_approve_cap: float = 200.0
    hard_cap: float = 1000.0


def handle_lookup_customer(ctx: ToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    cid = payload["customer_id"]
    cust = ctx.backend.customers.get(cid)
    if cust is None:
        return {"error": "customer_not_found", "customer_id": cid}
    return {
        "customer_id": cust.customer_id,
        "name": cust.name,
        "tier": cust.tier,
        "flags": list(cust.flags),
    }


def handle_search_orders(ctx: ToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    cid = payload["customer_id"]
    # Resolve customer scope first; an unknown customer is a NOT_FOUND
    # error, not an empty result. The two must be distinguishable so the
    # model can react differently (escalate vs. ask follow-up).
    if cid not in ctx.backend.customers:
        return {"error": "customer_not_found", "customer_id": cid}
    days_back = int(payload.get("days_back", 90))
    cutoff = ctx.backend.today - timedelta(days=days_back)
    rows = [
        {
            "order_id": o.order_id,
            "total": o.total,
            "status": o.status,
            "placed_at": o.placed_at.isoformat(),
            "age_days": (ctx.backend.today - o.placed_at).days,
        }
        for o in ctx.backend.orders.values()
        if o.customer_id == cid and o.placed_at >= cutoff
    ]
    rows.sort(key=lambda r: r["placed_at"], reverse=True)
    if not rows:
        return {"orders": [], "count": 0, "status": "no_matches"}
    return {"orders": rows, "count": len(rows)}


def handle_issue_refund(ctx: ToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    order_id = payload["order_id"]
    amount = float(payload["amount"])
    reason = payload["reason"]
    order = ctx.backend.orders.get(order_id)
    if order is None:
        return {"error": "order_not_found", "order_id": order_id}
    age = (ctx.backend.today - order.placed_at).days
    decision = decide_refund(
        amount=amount,
        auto_approve_cap=ctx.auto_approve_cap,
        hard_cap=ctx.hard_cap,
        order_age_days=age,
        order_value=order.total,
    )
    record = {
        "order_id": order_id,
        "amount": amount,
        "reason": reason,
        "tier": decision.tier,
        "rationale": decision.rationale,
        "queue_reference": decision.queue_reference,
    }
    if decision.tier == "immediate":
        ctx.backend.refunds.append(record)
        return {
            "status": "refunded",
            "amount": decision.settled_amount,
            "order_id": order_id,
            "rationale": decision.rationale,
        }
    if decision.tier == "queued_for_approval":
        ctx.backend.approval_queue.append(record)
        return {
            "status": "queued_for_approval",
            "queue_reference": decision.queue_reference,
            "rationale": decision.rationale,
        }
    return {
        "status": "denied",
        "rationale": decision.rationale,
    }


def handle_escalate_to_human(ctx: ToolContext, payload: dict[str, Any]) -> dict[str, Any]:
    record = {
        "reason": payload["reason"],
        "summary": payload.get("summary", ""),
    }
    ctx.backend.escalations.append(record)
    return {"status": "escalated", "reason": payload["reason"]}


HANDLERS = {
    "lookup_customer": handle_lookup_customer,
    "search_orders": handle_search_orders,
    "issue_refund": handle_issue_refund,
    "escalate_to_human": handle_escalate_to_human,
}
