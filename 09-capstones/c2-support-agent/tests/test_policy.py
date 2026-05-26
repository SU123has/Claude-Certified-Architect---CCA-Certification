"""Tests for the refund policy decision function."""

from __future__ import annotations

from policy import decide_refund


def _dec(amount, age=10, value=500):
    return decide_refund(
        amount=amount,
        auto_approve_cap=200,
        hard_cap=1000,
        order_age_days=age,
        order_value=value,
    )


def test_small_recent_refund_settles_immediately() -> None:
    d = _dec(amount=50)
    assert d.tier == "immediate"
    assert d.settled_amount == 50


def test_over_auto_cap_queues_for_approval() -> None:
    d = _dec(amount=300)
    assert d.tier == "queued_for_approval"
    assert d.queue_reference is not None
    assert d.settled_amount == 0


def test_over_hard_cap_denied() -> None:
    d = _dec(amount=2000, value=2500)
    assert d.tier == "denied"
    assert "hard cap" in d.rationale


def test_amount_above_order_value_denied() -> None:
    d = _dec(amount=600, value=500)
    assert d.tier == "denied"
    assert "exceeds order value" in d.rationale


def test_old_order_queued_even_if_small() -> None:
    d = _dec(amount=10, age=200)
    assert d.tier == "queued_for_approval"
    assert "90-day" in d.rationale


def test_non_positive_amount_denied() -> None:
    d = _dec(amount=0)
    assert d.tier == "denied"
