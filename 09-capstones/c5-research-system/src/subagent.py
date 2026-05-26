"""Research subagent: bounded tool-use loop per sub-question."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from lib.anthropic_client import estimate_cost_usd

from prompts import SUBAGENT_PROMPT
from schemas import Finding, SubagentReport, SubQuestion
from telemetry import SystemAudit
from tools import (
    ALL_TOOLS,
    HANDLERS,
    Corpus,
    SubagentToolContext,
)


@dataclass(frozen=True)
class SubagentBudgets:
    max_iterations: int = 4
    max_tool_calls: int = 8
    min_findings: int = 1
    max_findings: int = 5
    model: str = "claude-sonnet-4-5"
    temperature: float = 0.1
    max_tokens: int = 1024


class ResearchSubagent:
    def __init__(self, *, client: Any, corpus: Corpus, budgets: SubagentBudgets | None = None) -> None:
        self.client = client
        self.corpus = corpus
        self.budgets = budgets or SubagentBudgets()

    def investigate(self, sub_question: SubQuestion, *, audit: SystemAudit) -> SubagentReport:
        actor = f"subagent:{sub_question.id}"
        audit.record("subagent_start", actor, {"question": sub_question.question})

        ctx = SubagentToolContext(
            corpus=self.corpus,
            sub_question_id=sub_question.id,
            max_findings=self.budgets.max_findings,
        )

        messages: list[dict[str, Any]] = [{
            "role": "user",
            "content": json.dumps({
                "sub_question_id": sub_question.id,
                "question": sub_question.question,
                "rationale": sub_question.rationale,
                "max_findings": self.budgets.max_findings,
            }, sort_keys=True),
        }]

        tool_calls = 0
        for iteration in range(1, self.budgets.max_iterations + 1):
            response = self.client.messages.create(
                model=self.budgets.model,
                max_tokens=self.budgets.max_tokens,
                temperature=self.budgets.temperature,
                system=SUBAGENT_PROMPT,
                messages=messages,
                tools=ALL_TOOLS,
            )
            in_tok = getattr(response.usage, "input_tokens", 0)
            out_tok = getattr(response.usage, "output_tokens", 0)
            cost = estimate_cost_usd(self.budgets.model, in_tok, out_tok)
            audit.charge(actor, in_tok, out_tok, cost)
            audit.record("subagent_call", actor, {
                "iteration": iteration, "stop_reason": response.stop_reason,
                "input_tokens": in_tok, "output_tokens": out_tok, "cost_usd": cost,
            })

            if response.stop_reason == "end_turn":
                status = "complete" if len(ctx.findings) >= self.budgets.min_findings else "partial"
                audit.record("subagent_end", actor, {
                    "status": status, "findings": len(ctx.findings), "iterations": iteration,
                })
                return SubagentReport(
                    sub_question_id=sub_question.id,
                    findings=tuple(ctx.findings),
                    status=status,
                )

            if response.stop_reason != "tool_use":
                audit.record("subagent_end", actor, {
                    "status": "failed", "reason": f"unexpected stop_reason {response.stop_reason!r}",
                })
                return SubagentReport(
                    sub_question_id=sub_question.id,
                    findings=tuple(ctx.findings),
                    status="failed",
                    note=f"unexpected stop_reason {response.stop_reason!r}",
                )

            # Process tool uses.
            tool_result_blocks: list[dict[str, Any]] = []
            for block in response.tool_uses:
                tool_calls += 1
                if tool_calls > self.budgets.max_tool_calls:
                    audit.record("subagent_end", actor, {
                        "status": "partial", "reason": "max_tool_calls",
                    })
                    return SubagentReport(
                        sub_question_id=sub_question.id,
                        findings=tuple(ctx.findings),
                        status="partial",
                        note="max_tool_calls budget reached",
                    )
                handler = HANDLERS.get(block.name)
                if handler is None:
                    result: dict[str, Any] = {"error": "unknown_tool", "tool": block.name}
                    audit.record("tool_error", actor, {"tool": block.name})
                else:
                    result = handler(ctx, block.input or {})
                    audit.record("tool_call", actor, {
                        "tool": block.name, "ok": "error" not in result,
                    })
                tool_result_blocks.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result, sort_keys=True),
                    "is_error": "error" in result,
                })

            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_result_blocks})

        # Loop exhausted without end_turn.
        status = "partial" if ctx.findings else "failed"
        audit.record("subagent_end", actor, {
            "status": status, "reason": "max_iterations",
            "findings": len(ctx.findings),
        })
        return SubagentReport(
            sub_question_id=sub_question.id,
            findings=tuple(ctx.findings),
            status=status,
            note="max_iterations reached",
        )
