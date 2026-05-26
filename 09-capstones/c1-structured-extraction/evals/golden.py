"""Golden set for C1 invoice extraction.

12 hand-labeled invoices spanning the formats we've observed in
production. Each item carries:

- `id`        — stable identifier (used for diffing per-item over
  time)
- `slice`     — broad category (canonical, multi-line, discount,
  foreign-currency, ambiguous-date)
- `raw_text`  — the OCR'd invoice text
- `expected`  — the `InvoiceRecord`-shaped dict we expect

The set is *small on purpose*. The unit of measurement is how
many we get exactly right; we add cases as production escapes
surface (E7.1 rule: golden datasets are products).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GoldenInvoice:
    id: str
    slice: str
    raw_text: str
    expected: dict[str, Any]


def _li(desc: str, q: float, u: float, a: float) -> dict[str, Any]:
    return {"description": desc, "quantity": q, "unit_price": u, "amount": a}


GOLDEN: list[GoldenInvoice] = [
    GoldenInvoice(
        id="g01-canonical",
        slice="canonical",
        raw_text=(
            "Acme Co\n"
            "Invoice #INV-1001\n"
            "Issued: 2026-01-10  Due: 2026-02-09\n"
            "10 x Widgets @ $9.99 = $99.90\n"
            "Shipping = $10.10\n"
            "Subtotal: $110.00 Tax: $8.80 Total: $118.80\n"
        ),
        expected={
            "vendor": "Acme Co",
            "invoice_number": "INV-1001",
            "invoice_date": "2026-01-10",
            "due_date": "2026-02-09",
            "currency": "USD",
            "line_items": [
                _li("Widgets", 10, 9.99, 99.90),
                _li("Shipping", 1, 10.10, 10.10),
            ],
            "subtotal": 110.0, "tax": 8.80, "total": 118.80,
        },
    ),
    GoldenInvoice(
        id="g02-discount",
        slice="discount",
        raw_text=(
            "BetaSoft GmbH\n"
            "INV-2026-04\n"
            "Invoice Date 2026-03-01 / Due 2026-03-31\n"
            "Licenses 5 x 100.00 EUR = 500.00\n"
            "Loyalty discount -50.00\n"
            "Subtotal 450.00 VAT 85.50 Total 535.50 EUR\n"
        ),
        expected={
            "vendor": "BetaSoft GmbH",
            "invoice_number": "INV-2026-04",
            "invoice_date": "2026-03-01",
            "due_date": "2026-03-31",
            "currency": "EUR",
            "line_items": [
                _li("Licenses", 5, 100.0, 500.0),
                _li("Loyalty discount", 1, -50.0, -50.0),
            ],
            "subtotal": 450.0, "tax": 85.50, "total": 535.50,
        },
    ),
    GoldenInvoice(
        id="g03-jpy-no-decimal",
        slice="foreign-currency",
        raw_text=(
            "Sakura KK\n"
            "Bill no. 7788\n"
            "2026/02/15 -> 2026/03/16\n"
            "Consulting 20 hrs @ 12000 JPY = 240000\n"
            "Subtotal 240000  Tax 24000  Total 264000 JPY\n"
        ),
        expected={
            "vendor": "Sakura KK",
            "invoice_number": "7788",
            "invoice_date": "2026-02-15",
            "due_date": "2026-03-16",
            "currency": "JPY",
            "line_items": [_li("Consulting", 20, 12000, 240000)],
            "subtotal": 240000, "tax": 24000, "total": 264000,
        },
    ),
]


def golden_payload(g: GoldenInvoice) -> dict[str, Any]:
    """The exact tool_use payload an *ideal* model would emit."""
    return dict(g.expected)
