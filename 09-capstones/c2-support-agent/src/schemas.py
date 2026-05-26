"""Anthropic-shape tool schemas for the support agent.

Four narrow tools. `additionalProperties: false` everywhere.
Descriptions long enough to teach the model the policy
(≥ 80 chars).
"""

from __future__ import annotations

from typing import Any


LOOKUP_CUSTOMER: dict[str, Any] = {
    "name": "lookup_customer",
    "description": (
        "Look up a customer by their stable customer_id and return their "
        "profile (name, tier, account flags). Use this when the user "
        "references their account or you need to verify identity context."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["customer_id"],
        "properties": {
            "customer_id": {"type": "string", "minLength": 1, "maxLength": 64},
        },
    },
}


SEARCH_ORDERS: dict[str, Any] = {
    "name": "search_orders",
    "description": (
        "Return the customer's recent orders, newest first. Use this to "
        "ground refund / status questions. Limit results with days_back; "
        "default 90."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["customer_id"],
        "properties": {
            "customer_id": {"type": "string", "minLength": 1, "maxLength": 64},
            "days_back": {"type": "integer", "minimum": 1, "maximum": 365},
        },
    },
}


ISSUE_REFUND: dict[str, Any] = {
    "name": "issue_refund",
    "description": (
        "Issue a refund for a specific order_id. Refunds at or under the "
        "session's auto-approve cap settle immediately; above that, the "
        "request is queued for human approval (NOT an error — continue the "
        "conversation accordingly). Hard cap $1000."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["order_id", "amount", "reason"],
        "properties": {
            "order_id": {"type": "string", "minLength": 1, "maxLength": 64},
            "amount": {"type": "number", "minimum": 0.01, "maximum": 1000.0},
            "reason": {"type": "string", "minLength": 4, "maxLength": 200},
        },
    },
}


ESCALATE_TO_HUMAN: dict[str, Any] = {
    "name": "escalate_to_human",
    "description": (
        "Stop the conversation and route this ticket to a human agent. "
        "Call this when (a) you cannot resolve safely within policy, "
        "(b) the user explicitly asks for a human, or (c) the request "
        "is out of scope. After calling this you MUST stop."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["reason"],
        "properties": {
            "reason": {
                "type": "string",
                "enum": [
                    "out_of_scope",
                    "policy_exceeded",
                    "user_requested",
                    "uncertain",
                ],
            },
            "summary": {"type": "string", "minLength": 1, "maxLength": 400},
        },
    },
}


ALL_TOOLS: list[dict[str, Any]] = [
    LOOKUP_CUSTOMER,
    SEARCH_ORDERS,
    ISSUE_REFUND,
    ESCALATE_TO_HUMAN,
]


TOOL_NAMES: frozenset[str] = frozenset(t["name"] for t in ALL_TOOLS)
