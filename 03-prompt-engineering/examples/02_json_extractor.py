"""Example 02 — Structured invoice extraction via forced `tool_use` (Lesson 2.3).

The application code depends on the `LLMPort` from Module 01; tests
inject a scripted `FakeClaudeClient` so we can demonstrate the full
"forced tool_use → ToolUseBlock → pydantic-validated model" pipeline
without any network calls.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, ValidationError

from lib.anthropic_client import LLMPort, Message, ToolUseBlock


# --------------------------------------------------------------------------- #
# 1. The JSON Schema we expose to the model.                                   #
#    Closed objects; "other" escape hatch on currency; semantic constraints   #
#    that the API will enforce on the model's tool input.                     #
# --------------------------------------------------------------------------- #

INVOICE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "invoice_number": {
            "type": "string",
            "description": "Exact invoice number string. Preserve leading zeros.",
        },
        "issued_date": {
            "type": ["string", "null"],
            "description": "ISO 8601 date (YYYY-MM-DD) or null if not stated.",
        },
        "currency": {
            "type": "string",
            "enum": ["USD", "EUR", "GBP", "INR", "other"],
        },
        "currency_raw": {
            "type": "string",
            "description": "The currency exactly as it appeared in the document.",
        },
        "total_amount": {
            "type": "number",
            "minimum": 0,
            "description": "Pre-tax + tax total. Must be >= 0.",
        },
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "description": {"type": "string"},
                    "quantity": {"type": "integer", "minimum": 1},
                    "unit_price": {"type": "number", "minimum": 0},
                },
                "required": ["description", "quantity", "unit_price"],
            },
        },
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "extraction_notes": {"type": "string"},
    },
    "required": [
        "invoice_number",
        "currency",
        "currency_raw",
        "total_amount",
        "line_items",
        "confidence",
    ],
}


RECORD_INVOICE_TOOL: dict[str, Any] = {
    "name": "record_invoice",
    "description": "Record the structured fields of an invoice.",
    "input_schema": INVOICE_SCHEMA,
}


# --------------------------------------------------------------------------- #
# 2. Local validation with pydantic — belt + braces.                           #
# --------------------------------------------------------------------------- #


class LineItem(BaseModel):
    description: str
    quantity: int = Field(ge=1)
    unit_price: float = Field(ge=0)


class Invoice(BaseModel):
    invoice_number: str
    issued_date: str | None = None
    currency: str
    currency_raw: str
    total_amount: float = Field(ge=0)
    line_items: list[LineItem]
    confidence: float = Field(ge=0, le=1)
    extraction_notes: str = ""

    def line_items_total(self) -> float:
        return sum(li.quantity * li.unit_price for li in self.line_items)


# --------------------------------------------------------------------------- #
# 3. Application: a single-shot extractor (no retries; that's example 03).     #
# --------------------------------------------------------------------------- #


SYSTEM_PROMPT = (
    "You extract structured invoice data. "
    "Call the `record_invoice` tool exactly once with the extracted fields. "
    "If a field is genuinely missing from the source, use null for dates and "
    "the literal currency code 'other' (with the raw value in currency_raw). "
    "Do NOT invent values."
)


class ExtractionError(RuntimeError):
    """Raised when the model's output cannot be parsed into Invoice."""


def extract_invoice(client: LLMPort, raw_text: str) -> Invoice:
    """Single-shot extraction: forced tool_use + local validation."""
    msg: Message = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=2000,
        temperature=0.0,
        system=SYSTEM_PROMPT,
        tools=[RECORD_INVOICE_TOOL],
        tool_choice={"type": "tool", "name": "record_invoice"},
        messages=[{"role": "user", "content": raw_text}],
    )

    if msg.stop_reason != "tool_use":
        raise ExtractionError(
            f"Expected stop_reason='tool_use'; got {msg.stop_reason!r}."
        )
    tool_uses = msg.tool_uses
    if len(tool_uses) != 1 or tool_uses[0].name != "record_invoice":
        raise ExtractionError(
            f"Expected exactly one record_invoice tool call; got {tool_uses!r}."
        )
    try:
        return Invoice.model_validate(tool_uses[0].input)
    except ValidationError as e:
        raise ExtractionError(f"Schema validation failed: {e}") from e


# --------------------------------------------------------------------------- #
# 4. Demo entry point.                                                          #
# --------------------------------------------------------------------------- #


def _demo_client() -> Any:
    """Build a fake client that emits one valid record_invoice call."""
    from lib.anthropic_client import FakeClaudeClient, ScriptedResponse

    return FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[
                    ToolUseBlock(
                        id="tu_1",
                        name="record_invoice",
                        input={
                            "invoice_number": "INV-0042",
                            "issued_date": "2026-05-01",
                            "currency": "USD",
                            "currency_raw": "$",
                            "total_amount": 1234.56,
                            "line_items": [
                                {"description": "Widget", "quantity": 10, "unit_price": 100.0},
                                {"description": "Shipping", "quantity": 1, "unit_price": 234.56},
                            ],
                            "confidence": 0.95,
                            "extraction_notes": "",
                        },
                    )
                ]
            )
        ]
    )


def main() -> None:
    inv = extract_invoice(_demo_client(), "irrelevant source text")
    print(inv.model_dump_json(indent=2))
    print(f"Σ line items = {inv.line_items_total():.2f}; total = {inv.total_amount:.2f}")


if __name__ == "__main__":
    main()
