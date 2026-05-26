"""Example 03 — Validation-retry loop + drafter/reviewer pattern (Lessons 2.4 + 2.5).

Two things demonstrated:

1. `extract_with_retries(...)` — feed validation errors back to the
   model as a `tool_result` with `is_error=true`, bounded retries.
2. `review(draft)` — run a *separate-session* reviewer that grades
   structured output and returns ACCEPT / REJECT verdicts.

Both run against `FakeClaudeClient`, so the tests are hermetic.
"""

from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from lib.anthropic_client import (
    FakeClaudeClient,
    LLMPort,
    Message,
    ScriptedResponse,
    ToolUseBlock,
)

# Reuse the schema/model from example 02 without duplicating it.
_THIS = Path(__file__).resolve().parent
if str(_THIS) not in sys.path:
    sys.path.insert(0, str(_THIS))
_ex02 = importlib.import_module("02_json_extractor")
Invoice = _ex02.Invoice
RECORD_INVOICE_TOOL = _ex02.RECORD_INVOICE_TOOL
ExtractionError = _ex02.ExtractionError


# --------------------------------------------------------------------------- #
# Part 1 — Validation-retry loop                                               #
# --------------------------------------------------------------------------- #


SYSTEM_PROMPT = _ex02.SYSTEM_PROMPT


def extract_with_retries(
    client: LLMPort,
    raw_text: str,
    *,
    max_retries: int = 2,
) -> Invoice:
    """Forced tool_use with bounded validation-error feedback retries."""
    messages: list[dict[str, Any]] = [{"role": "user", "content": raw_text}]
    last_error: Exception | None = None

    for _ in range(max_retries + 1):
        msg: Message = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=2000,
            temperature=0.0,
            system=SYSTEM_PROMPT,
            tools=[RECORD_INVOICE_TOOL],
            tool_choice={"type": "tool", "name": "record_invoice"},
            messages=messages,
        )
        if msg.stop_reason != "tool_use" or len(msg.tool_uses) != 1:
            raise ExtractionError(
                f"Expected one tool_use; got stop_reason={msg.stop_reason}, "
                f"tools={msg.tool_uses}"
            )
        (call,) = msg.tool_uses
        try:
            return Invoice.model_validate(call.input)
        except ValidationError as e:
            last_error = e
            # Append the model's tool_use as assistant turn, then a
            # tool_result with the error so the next pass sees the diff.
            messages.append({"role": "assistant", "content": msg.content})
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": call.id,
                            "is_error": True,
                            "content": (
                                "Validation failed. Fix every issue below and "
                                "call record_invoice again:\n" + e.json(indent=2)
                            ),
                        }
                    ],
                }
            )
    raise ExtractionError(f"Exhausted retries; last error: {last_error}")


# --------------------------------------------------------------------------- #
# Part 2 — Drafter / reviewer (separate sessions)                              #
# --------------------------------------------------------------------------- #


REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "verdict": {"type": "string", "enum": ["ACCEPT", "REJECT"]},
        "criteria": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "passed": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": ["name", "passed", "reason"],
            },
        },
        "required_changes": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "criteria", "required_changes"],
}

RECORD_REVIEW_TOOL = {
    "name": "record_review",
    "description": "Record a structured review of a candidate answer.",
    "input_schema": REVIEW_SCHEMA,
}


REVIEWER_SYSTEM = (
    "You are a strict reviewer. You will receive a TASK and a candidate "
    "ANSWER. Grade the ANSWER against the CRITERIA. You may NOT rewrite "
    "the answer. Use the record_review tool exactly once."
)


@dataclass(frozen=True)
class Review:
    verdict: str
    criteria: list[dict[str, Any]]
    required_changes: list[str]

    @property
    def accepted(self) -> bool:
        return self.verdict == "ACCEPT"


def review(
    reviewer_client: LLMPort,
    *,
    task: str,
    answer: str,
    criteria: list[str],
) -> Review:
    """Run a *fresh-session* reviewer. The reviewer NEVER sees the drafter."""
    review_prompt = (
        "TASK:\n"
        f"{task}\n\n"
        "CRITERIA (each must PASS or FAIL):\n"
        + "\n".join(f"- {c}" for c in criteria)
        + "\n\nANSWER (between markers):\n"
        "<<<ANSWER>>>\n"
        f"{answer}\n"
        "<<<END_ANSWER>>>"
    )
    msg = reviewer_client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=1000,
        temperature=0.0,
        system=REVIEWER_SYSTEM,
        tools=[RECORD_REVIEW_TOOL],
        tool_choice={"type": "tool", "name": "record_review"},
        messages=[{"role": "user", "content": review_prompt}],
    )
    if msg.stop_reason != "tool_use" or len(msg.tool_uses) != 1:
        raise RuntimeError(f"Reviewer did not call record_review: {msg.stop_reason}")
    payload = msg.tool_uses[0].input
    return Review(
        verdict=payload["verdict"],
        criteria=payload["criteria"],
        required_changes=payload["required_changes"],
    )


# --------------------------------------------------------------------------- #
# Demo entry point.                                                             #
# --------------------------------------------------------------------------- #


def _good_input() -> dict:
    return {
        "invoice_number": "INV-1",
        "issued_date": "2026-05-26",
        "currency": "USD",
        "currency_raw": "$",
        "total_amount": 50.0,
        "line_items": [{"description": "x", "quantity": 1, "unit_price": 50.0}],
        "confidence": 0.9,
        "extraction_notes": "",
    }


def main() -> None:
    # 1) Demo retry: first response is invalid (negative total); second is valid.
    bad = _good_input()
    bad["total_amount"] = -10.0
    drafter = FakeClaudeClient(
        script=[
            ScriptedResponse(content=[ToolUseBlock(id="t1", name="record_invoice", input=bad)]),
            ScriptedResponse(content=[ToolUseBlock(id="t2", name="record_invoice", input=_good_input())]),
        ]
    )
    inv = extract_with_retries(drafter, "raw invoice text")
    print(f"Extracted after {len(drafter.calls)} calls: {inv.invoice_number} {inv.total_amount}")

    # 2) Demo reviewer: separate client, separate session.
    reviewer = FakeClaudeClient(
        script=[
            ScriptedResponse(
                content=[
                    ToolUseBlock(
                        id="rv",
                        name="record_review",
                        input={
                            "verdict": "ACCEPT",
                            "criteria": [
                                {"name": "correct_currency", "passed": True, "reason": "USD matches '$'"},
                                {"name": "non_negative_total", "passed": True, "reason": "50.0 >= 0"},
                            ],
                            "required_changes": [],
                        },
                    )
                ]
            )
        ]
    )
    r = review(
        reviewer,
        task="Extract invoice fields.",
        answer=inv.model_dump_json(),
        criteria=["correct_currency", "non_negative_total"],
    )
    print(f"Reviewer verdict: {r.verdict}; {len(r.criteria)} criteria checked.")


if __name__ == "__main__":
    main()
