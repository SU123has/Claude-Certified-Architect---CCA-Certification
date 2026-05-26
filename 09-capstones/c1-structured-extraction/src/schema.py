"""Invoice record schema + Anthropic tool schema.

Two layers:

- **Structural** schema (the JSON Schema we send to Anthropic).
  Enforced by the API; rejects shape violations.
- **Semantic** schema (`InvoiceRecord.validate`). Catches
  cross-field rules: line items sum to subtotal, total = subtotal
  + tax, due_date ≥ invoice_date, currency in allowlist.

The tool name (`extract_invoice`) is also the one we force in
`tool_choice` — keeping it in one place avoids drift.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any


# --------------------------------------------------------------------------- #
# Constants                                                                    #
# --------------------------------------------------------------------------- #


ALLOWED_CURRENCIES = ("USD", "EUR", "GBP", "CAD", "AUD", "JPY")
DOCUMENT_TYPES = ("invoice", "receipt", "purchase_order", "credit_note", "other")
TOOL_NAME = "extract_invoice"
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# --------------------------------------------------------------------------- #
# Dataclasses                                                                  #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class LineItem:
    description: str
    quantity: float
    unit_price: float
    amount: float          # quantity * unit_price (may be negative for discounts)


@dataclass
class InvoiceRecord:
    vendor: str
    invoice_number: str
    invoice_date: str      # ISO YYYY-MM-DD
    due_date: str          # ISO YYYY-MM-DD
    currency: str          # ISO 4217, in ALLOWED_CURRENCIES
    line_items: list[LineItem]
    subtotal: float
    tax: float
    total: float
    notes: str = ""
    # Document classification. Default "invoice" preserves back-compat
    # with payloads that pre-date the document_type field. The "other"
    # enum value (paired with `document_type_detail`) closes the
    # rigid-enum anti-pattern: the model has an escape hatch instead
    # of being forced to misclassify edge cases.
    document_type: str = "invoice"
    document_type_detail: str | None = None

    def validate(self, *, tolerance: float = 0.01) -> list[str]:
        """Return list of semantic errors. Empty list = pass."""
        errors: list[str] = []

        # Field shape (defensive — structural layer should have caught these).
        if not self.vendor.strip():
            errors.append("vendor: empty")
        if not self.invoice_number.strip():
            errors.append("invoice_number: empty")
        if not _ISO_DATE_RE.match(self.invoice_date):
            errors.append(f"invoice_date: not ISO date ({self.invoice_date!r})")
        if not _ISO_DATE_RE.match(self.due_date):
            errors.append(f"due_date: not ISO date ({self.due_date!r})")
        if self.currency not in ALLOWED_CURRENCIES:
            errors.append(
                f"currency: {self.currency!r} not in {ALLOWED_CURRENCIES}"
            )
        if self.document_type not in DOCUMENT_TYPES:
            errors.append(
                f"document_type: {self.document_type!r} not in {DOCUMENT_TYPES}"
            )

        # document_type_detail is required iff document_type == "other".
        # This is the anti-pattern fix: an "other" escape hatch is only
        # useful if it forces the model to say *what* the edge case is.
        detail = (self.document_type_detail or "").strip()
        if self.document_type == "other" and not detail:
            errors.append(
                "document_type_detail: required and non-empty when document_type == 'other'"
            )
        if self.document_type != "other" and detail:
            errors.append(
                "document_type_detail: must be null/empty unless document_type == 'other'"
            )

        # Cross-field semantic rules.
        if _ISO_DATE_RE.match(self.invoice_date) and _ISO_DATE_RE.match(self.due_date):
            if self.due_date < self.invoice_date:
                errors.append(
                    f"due_date {self.due_date} is before invoice_date {self.invoice_date}"
                )

        # Sum of line items ≈ subtotal.
        line_sum = sum(li.amount for li in self.line_items)
        if abs(line_sum - self.subtotal) > tolerance:
            errors.append(
                f"line items sum ({line_sum:.2f}) != subtotal ({self.subtotal:.2f})"
            )

        # Subtotal + tax ≈ total.
        if abs((self.subtotal + self.tax) - self.total) > tolerance:
            errors.append(
                f"subtotal + tax ({self.subtotal + self.tax:.2f}) != total ({self.total:.2f})"
            )

        # Tax non-negative.
        if self.tax < 0:
            errors.append(f"tax must be non-negative (got {self.tax})")

        return errors

    @classmethod
    def from_tool_input(cls, data: dict[str, Any]) -> "InvoiceRecord":
        detail_raw = data.get("document_type_detail", None)
        detail = None if detail_raw in (None, "") else str(detail_raw)
        return cls(
            vendor=str(data["vendor"]),
            invoice_number=str(data["invoice_number"]),
            invoice_date=str(data["invoice_date"]),
            due_date=str(data["due_date"]),
            currency=str(data["currency"]),
            line_items=[
                LineItem(
                    description=str(li["description"]),
                    quantity=float(li["quantity"]),
                    unit_price=float(li["unit_price"]),
                    amount=float(li["amount"]),
                )
                for li in data.get("line_items", [])
            ],
            subtotal=float(data["subtotal"]),
            tax=float(data["tax"]),
            total=float(data["total"]),
            notes=str(data.get("notes", "")),
            document_type=str(data.get("document_type", "invoice")),
            document_type_detail=detail,
        )


# --------------------------------------------------------------------------- #
# Tool schema (sent to Anthropic)                                              #
# --------------------------------------------------------------------------- #


EXTRACT_INVOICE_TOOL: dict[str, Any] = {
    "name": TOOL_NAME,
    "description": (
        "Extract a structured invoice record from free-form invoice text. "
        "Required for every invoice. Dates must be ISO YYYY-MM-DD. Currency "
        "must be one of: " + ", ".join(ALLOWED_CURRENCIES) + ". Line items "
        "sum to subtotal; subtotal + tax equals total. Use negative line "
        "item amounts for discounts. `document_type` classifies the source "
        "doc; use 'other' (with a non-empty `document_type_detail`) for "
        "edge cases that don't fit the known categories — do NOT force a "
        "misclassification into invoice/receipt/etc."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "vendor", "invoice_number", "invoice_date", "due_date",
            "currency", "line_items", "subtotal", "tax", "total",
            "document_type",
        ],
        "properties": {
            "vendor": {"type": "string", "minLength": 1, "maxLength": 200},
            "invoice_number": {"type": "string", "minLength": 1, "maxLength": 64},
            "invoice_date": {
                "type": "string",
                "pattern": r"^\d{4}-\d{2}-\d{2}$",
                "description": "ISO date when the invoice was issued",
            },
            "due_date": {
                "type": "string",
                "pattern": r"^\d{4}-\d{2}-\d{2}$",
                "description": "ISO date by which payment is due",
            },
            "currency": {
                "type": "string",
                "enum": list(ALLOWED_CURRENCIES),
                "description": "ISO 4217 currency code",
            },
            "line_items": {
                "type": "array",
                "minItems": 0,
                "maxItems": 200,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["description", "quantity", "unit_price", "amount"],
                    "properties": {
                        "description": {"type": "string", "minLength": 1, "maxLength": 300},
                        "quantity": {"type": "number"},
                        "unit_price": {"type": "number"},
                        "amount": {"type": "number"},
                    },
                },
            },
            "subtotal": {"type": "number"},
            "tax": {"type": "number", "minimum": 0},
            "total": {"type": "number"},
            "notes": {"type": "string", "maxLength": 500},
            "document_type": {
                "type": "string",
                "enum": list(DOCUMENT_TYPES),
                "description": (
                    "Document classification. Use 'other' for edge cases "
                    "that don't fit the known categories; in that case "
                    "`document_type_detail` MUST be a non-empty description."
                ),
            },
            "document_type_detail": {
                "type": ["string", "null"],
                "maxLength": 200,
                "description": (
                    "Free-text label for edge-case document types. Required "
                    "and non-empty iff `document_type` == 'other'. Must be "
                    "null otherwise."
                ),
            },
        },
    },
}
