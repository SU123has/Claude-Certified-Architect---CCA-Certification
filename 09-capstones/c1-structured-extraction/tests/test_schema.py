"""Tests for the InvoiceRecord schema."""

from __future__ import annotations

import pytest

from schema import (
    ALLOWED_CURRENCIES,
    DOCUMENT_TYPES,
    EXTRACT_INVOICE_TOOL,
    InvoiceRecord,
    LineItem,
    TOOL_NAME,
)


def _good_record(**overrides) -> InvoiceRecord:
    base = dict(
        vendor="Acme Co",
        invoice_number="INV-001",
        invoice_date="2026-01-10",
        due_date="2026-02-09",
        currency="USD",
        line_items=[
            LineItem("Widgets", 10.0, 9.99, 99.90),
            LineItem("Shipping", 1.0, 10.10, 10.10),
        ],
        subtotal=110.00,
        tax=8.80,
        total=118.80,
    )
    base.update(overrides)
    return InvoiceRecord(**base)


def test_valid_record_has_no_errors() -> None:
    assert _good_record().validate() == []


def test_currency_must_be_allowed() -> None:
    rec = _good_record(currency="ZZZ")
    errs = rec.validate()
    assert any("currency" in e for e in errs)


def test_due_date_before_invoice_date_is_error() -> None:
    rec = _good_record(invoice_date="2026-02-10", due_date="2026-01-10")
    errs = rec.validate()
    assert any("before invoice_date" in e for e in errs)


def test_line_items_must_sum_to_subtotal() -> None:
    rec = _good_record(subtotal=200.00)   # actual sum is 110.00
    errs = rec.validate()
    assert any("line items sum" in e for e in errs)


def test_subtotal_plus_tax_must_equal_total() -> None:
    rec = _good_record(total=999.99)
    errs = rec.validate()
    assert any("!= total" in e for e in errs)


def test_negative_tax_rejected() -> None:
    rec = _good_record(tax=-5.0, total=110.00 - 5.0)
    errs = rec.validate()
    assert any("tax must be non-negative" in e for e in errs)


def test_discount_line_item_allowed() -> None:
    rec = _good_record(
        line_items=[
            LineItem("Widgets", 10.0, 12.00, 120.00),
            LineItem("Loyalty discount", 1.0, -10.00, -10.00),
        ],
        subtotal=110.00,
        tax=8.80,
        total=118.80,
    )
    assert rec.validate() == []


def test_iso_date_strict() -> None:
    rec = _good_record(invoice_date="01/10/2026")
    errs = rec.validate()
    assert any("invoice_date: not ISO" in e for e in errs)


def test_tolerance_handles_rounding() -> None:
    # Floats inevitable; tolerance 0.01 should pass.
    rec = _good_record(subtotal=110.005, tax=8.80, total=118.805)
    assert rec.validate() == []


def test_from_tool_input_round_trip() -> None:
    data = {
        "vendor": "Acme",
        "invoice_number": "X-1",
        "invoice_date": "2026-01-10",
        "due_date": "2026-02-09",
        "currency": "USD",
        "line_items": [
            {"description": "A", "quantity": 2, "unit_price": 5.0, "amount": 10.0},
        ],
        "subtotal": 10.0,
        "tax": 1.0,
        "total": 11.0,
    }
    rec = InvoiceRecord.from_tool_input(data)
    assert rec.vendor == "Acme"
    assert rec.line_items[0].amount == 10.0
    assert rec.validate() == []


def test_tool_schema_is_well_formed() -> None:
    s = EXTRACT_INVOICE_TOOL
    assert s["name"] == TOOL_NAME
    assert s["input_schema"]["additionalProperties"] is False
    # All required fields present in properties.
    props = s["input_schema"]["properties"]
    for f in s["input_schema"]["required"]:
        assert f in props
    # Currency enum is the canonical list.
    assert tuple(props["currency"]["enum"]) == ALLOWED_CURRENCIES


# --------------------------------------------------------------------------- #
# document_type + document_type_detail (the "other" escape hatch)              #
# --------------------------------------------------------------------------- #


def test_default_document_type_is_invoice() -> None:
    rec = _good_record()
    assert rec.document_type == "invoice"
    assert rec.document_type_detail is None
    assert rec.validate() == []


def test_known_document_type_without_detail_succeeds() -> None:
    for dt in ("invoice", "receipt", "purchase_order", "credit_note"):
        rec = _good_record(document_type=dt)
        assert rec.validate() == [], f"failed for {dt}"


def test_other_with_non_empty_detail_succeeds() -> None:
    rec = _good_record(
        document_type="other",
        document_type_detail="proforma invoice with goodwill credit",
    )
    assert rec.validate() == []


def test_other_without_detail_fails_with_specific_reason() -> None:
    rec = _good_record(document_type="other", document_type_detail=None)
    errs = rec.validate()
    assert any(
        "document_type_detail" in e and "other" in e for e in errs
    ), errs


def test_other_with_blank_detail_fails() -> None:
    rec = _good_record(document_type="other", document_type_detail="   ")
    errs = rec.validate()
    assert any("document_type_detail" in e for e in errs)


def test_known_type_with_stray_detail_fails() -> None:
    rec = _good_record(
        document_type="invoice",
        document_type_detail="should not be set",
    )
    errs = rec.validate()
    assert any(
        "document_type_detail" in e and "unless document_type == 'other'" in e
        for e in errs
    )


def test_unknown_document_type_value_rejected() -> None:
    rec = _good_record(document_type="weird")
    errs = rec.validate()
    assert any("document_type" in e and "not in" in e for e in errs)


def test_from_tool_input_handles_other_with_detail() -> None:
    data = {
        "vendor": "Acme", "invoice_number": "X-1",
        "invoice_date": "2026-01-10", "due_date": "2026-02-09",
        "currency": "USD",
        "line_items": [
            {"description": "A", "quantity": 1, "unit_price": 10.0, "amount": 10.0},
        ],
        "subtotal": 10.0, "tax": 1.0, "total": 11.0,
        "document_type": "other",
        "document_type_detail": "statement of account",
    }
    rec = InvoiceRecord.from_tool_input(data)
    assert rec.document_type == "other"
    assert rec.document_type_detail == "statement of account"
    assert rec.validate() == []


def test_from_tool_input_missing_document_type_defaults_to_invoice() -> None:
    # Back-compat: payloads without document_type still parse cleanly.
    data = {
        "vendor": "Acme", "invoice_number": "X-1",
        "invoice_date": "2026-01-10", "due_date": "2026-02-09",
        "currency": "USD", "line_items": [],
        "subtotal": 0.0, "tax": 0.0, "total": 0.0,
    }
    rec = InvoiceRecord.from_tool_input(data)
    assert rec.document_type == "invoice"
    assert rec.document_type_detail is None


def test_tool_schema_exposes_document_type_enum() -> None:
    props = EXTRACT_INVOICE_TOOL["input_schema"]["properties"]
    assert "document_type" in props
    assert "document_type_detail" in props
    assert tuple(props["document_type"]["enum"]) == DOCUMENT_TYPES
    assert "other" in props["document_type"]["enum"]
    # document_type is required at the structural layer too.
    assert "document_type" in EXTRACT_INVOICE_TOOL["input_schema"]["required"]
    # document_type_detail is nullable to encode "must be null unless 'other'".
    assert "null" in props["document_type_detail"]["type"]
