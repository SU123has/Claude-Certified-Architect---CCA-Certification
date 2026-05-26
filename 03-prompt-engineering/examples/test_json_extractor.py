"""Tests for example 02 — forced tool_use invoice extractor."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("02_json_extractor")  # type: ignore[assignment]

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, TextBlock, ToolUseBlock  # noqa: E402


def _valid_invoice_input() -> dict:
    return {
        "invoice_number": "INV-0001",
        "issued_date": "2026-05-26",
        "currency": "USD",
        "currency_raw": "$",
        "total_amount": 100.0,
        "line_items": [{"description": "X", "quantity": 1, "unit_price": 100.0}],
        "confidence": 0.9,
        "extraction_notes": "",
    }


def _tool_use_response(input_dict: dict) -> ScriptedResponse:
    return ScriptedResponse(
        content=[ToolUseBlock(id="tu", name="record_invoice", input=input_dict)]
    )


def test_extract_invoice_returns_validated_model() -> None:
    client = FakeClaudeClient(script=[_tool_use_response(_valid_invoice_input())])
    inv = ex.extract_invoice(client, "some receipt text")
    assert inv.invoice_number == "INV-0001"
    assert inv.total_amount == 100.0
    assert inv.line_items[0].quantity == 1


def test_request_forces_the_tool() -> None:
    client = FakeClaudeClient(script=[_tool_use_response(_valid_invoice_input())])
    ex.extract_invoice(client, "x")
    call = client.last_call
    assert call["tool_choice"] == {"type": "tool", "name": "record_invoice"}
    assert call["temperature"] == 0.0
    assert call["tools"][0]["name"] == "record_invoice"


def test_extract_raises_when_model_returns_text_instead_of_tool() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="here is the invoice...")])
    with pytest.raises(ex.ExtractionError):
        ex.extract_invoice(client, "x")


def test_extract_raises_on_schema_violation() -> None:
    bad = _valid_invoice_input()
    bad["total_amount"] = -10  # violates minimum=0
    client = FakeClaudeClient(script=[_tool_use_response(bad)])
    with pytest.raises(ex.ExtractionError):
        ex.extract_invoice(client, "x")


def test_extract_raises_on_missing_required_field() -> None:
    bad = _valid_invoice_input()
    bad.pop("invoice_number")
    client = FakeClaudeClient(script=[_tool_use_response(bad)])
    with pytest.raises(ex.ExtractionError):
        ex.extract_invoice(client, "x")


def test_invoice_line_items_total_helper() -> None:
    inp = _valid_invoice_input()
    inp["line_items"] = [
        {"description": "A", "quantity": 2, "unit_price": 50.0},
        {"description": "B", "quantity": 1, "unit_price": 25.0},
    ]
    inp["total_amount"] = 125.0
    client = FakeClaudeClient(script=[_tool_use_response(inp)])
    inv = ex.extract_invoice(client, "x")
    assert inv.line_items_total() == 125.0
