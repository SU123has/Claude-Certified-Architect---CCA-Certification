"""
DeveloperLead orchestrator + one Subagent class that runs the bounded tool-use
loop.  This is the C6 analogue of C5's `lead.py` + `subagent.py`, but here the
lead picks ONE subagent (no fan-out) and the subagent's tool surface is
pre-determined by the router (no model-driven tool selection).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Mapping

from prompts import LEAD_ROUTER_PROMPT, SUBAGENT_PROMPT_TEMPLATE
from router import Assignment, assign_subagent
from schemas import (
    DevTask,
    Intent,
    Outcome,
    Status,
    SubagentReport,
    TaskReport,
    ToolCall,
)
from telemetry import DevAudit
from tools_catalog import HANDLERS, ToolContext

# lib.* is on sys.path via the repo root conftest.
from lib.anthropic_client import estimate_cost_usd  # type: ignore[import-not-found]


# --------------------------------------------------------------------------- #
# Subagent                                                                    #
# --------------------------------------------------------------------------- #


@dataclass
class SubagentBudgets:
    max_iterations: int = 6
    max_tool_calls: int = 10
    model: str = "claude-sonnet-4-5"
    temperature: float = 0.1
    max_tokens: int = 1024


@dataclass
class DeveloperSubagent:
    client: Any
    tool_ctx: ToolContext
    assignment: Assignment
    budgets: SubagentBudgets = field(default_factory=SubagentBudgets)

    @property
    def actor(self) -> str:
        return f"subagent:{self.assignment.subagent}"

    def run(self, task: DevTask, audit: DevAudit) -> SubagentReport:
        audit.record("subagent_start", self.actor, {"task_id": task.task_id})
        tool_names = ", ".join(t["name"] for t in self.assignment.tools)
        system = SUBAGENT_PROMPT_TEMPLATE.format(role=self.assignment.subagent, tools=tool_names)
        user_payload = {
            "task_id": task.task_id,
            "intent": task.intent.value,
            "description": task.description,
            "files": list(task.files),
        }
        messages: list[Mapping[str, Any]] = [
            {"role": "user", "content": json.dumps(user_payload)}
        ]

        tool_calls: list[ToolCall] = []
        for _ in range(self.budgets.max_iterations):
            response = self.client.messages.create(
                model=self.budgets.model,
                system=system,
                tools=list(self.assignment.tools),
                messages=messages,
                temperature=self.budgets.temperature,
                max_tokens=self.budgets.max_tokens,
            )
            audit.record("subagent_call", self.actor, {"stop_reason": response.stop_reason})
            audit.charge(
                self.actor,
                response.usage.input_tokens,
                response.usage.output_tokens,
                estimate_cost_usd(
                    self.budgets.model,
                    response.usage.input_tokens,
                    response.usage.output_tokens,
                ),
            )

            if response.stop_reason == "end_turn":
                summary = _extract_text(response) or "(no summary)"
                status = Status.COMPLETE if tool_calls else Status.PARTIAL
                audit.record(
                    "subagent_end",
                    self.actor,
                    {"status": status.value, "tool_call_count": len(tool_calls)},
                )
                return SubagentReport(
                    subagent=self.assignment.subagent,
                    status=status,
                    summary=summary,
                    tool_calls=tuple(tool_calls),
                )

            if response.stop_reason == "tool_use":
                tool_use_blocks = response.tool_uses
                if not tool_use_blocks:
                    audit.record("subagent_end", self.actor, {"status": "failed", "reason": "no_tool_blocks"})
                    return SubagentReport(
                        subagent=self.assignment.subagent,
                        status=Status.FAILED,
                        summary="model claimed tool_use but emitted no tool blocks",
                        tool_calls=tuple(tool_calls),
                        note="no_tool_blocks",
                    )
                tool_results: list[Mapping[str, Any]] = []
                for block in tool_use_blocks:
                    if len(tool_calls) >= self.budgets.max_tool_calls:
                        audit.record(
                            "budget_trip",
                            self.actor,
                            {"reason": "max_tool_calls", "limit": self.budgets.max_tool_calls},
                        )
                        return SubagentReport(
                            subagent=self.assignment.subagent,
                            status=Status.PARTIAL,
                            summary="hit max tool calls",
                            tool_calls=tuple(tool_calls),
                            note="max_tool_calls",
                        )
                    if not any(t["name"] == block.name for t in self.assignment.tools):
                        result: dict[str, Any] = {
                            "error": "tool_not_allowed",
                            "tool": block.name,
                            "allowed": [t["name"] for t in self.assignment.tools],
                        }
                        audit.record("tool_error", self.actor, result)
                    else:
                        handler = HANDLERS[block.name]
                        result = handler(self.tool_ctx, block.input)
                        ok = "error" not in result
                        audit.record(
                            "tool_call" if ok else "tool_error",
                            self.actor,
                            {"tool": block.name, "ok": ok},
                        )
                    tool_calls.append(
                        ToolCall(
                            tool=block.name,
                            payload=dict(block.input),
                            result=dict(result),
                            ok="error" not in result,
                        )
                    )
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps(result),
                            "is_error": "error" in result,
                        }
                    )
                messages.append({"role": "assistant", "content": response.content})
                messages.append({"role": "user", "content": tool_results})
                continue

            audit.record(
                "subagent_end",
                self.actor,
                {"status": "failed", "reason": f"unexpected_stop_reason:{response.stop_reason}"},
            )
            return SubagentReport(
                subagent=self.assignment.subagent,
                status=Status.FAILED,
                summary=f"unexpected stop_reason: {response.stop_reason}",
                tool_calls=tuple(tool_calls),
                note=f"unexpected_stop_reason:{response.stop_reason}",
            )

        audit.record("budget_trip", self.actor, {"reason": "max_iterations"})
        return SubagentReport(
            subagent=self.assignment.subagent,
            status=Status.PARTIAL,
            summary="hit max iterations without end_turn",
            tool_calls=tuple(tool_calls),
            note="max_iterations",
        )


# --------------------------------------------------------------------------- #
# Lead                                                                        #
# --------------------------------------------------------------------------- #


@dataclass
class LeadBudgets:
    max_total_input_tokens: int = 120_000
    max_total_cost_usd: float = 2.00
    model: str = "claude-opus-4"
    temperature: float = 0.0
    max_tokens: int = 256


@dataclass
class DeveloperLead:
    client: Any
    tool_ctx: ToolContext
    budgets: LeadBudgets = field(default_factory=LeadBudgets)
    subagent_budgets: SubagentBudgets = field(default_factory=SubagentBudgets)

    def run(self, task: DevTask) -> tuple[TaskReport, DevAudit]:
        audit = DevAudit(task_id=task.task_id)
        actor = "lead"

        # --- 1. Routing call (model proposes; host validates). -------------- #
        response = self.client.messages.create(
            model=self.budgets.model,
            system=LEAD_ROUTER_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "task_id": task.task_id,
                            "intent": task.intent.value,
                            "description": task.description,
                            "files": list(task.files),
                        }
                    ),
                }
            ],
            temperature=self.budgets.temperature,
            max_tokens=self.budgets.max_tokens,
        )
        audit.record("lead_call", actor, {"stop_reason": response.stop_reason})
        audit.charge(
            actor,
            response.usage.input_tokens,
            response.usage.output_tokens,
            estimate_cost_usd(
                self.budgets.model,
                response.usage.input_tokens,
                response.usage.output_tokens,
            ),
        )

        proposed = _parse_json(_extract_text(response))
        if not isinstance(proposed, Mapping) or "subagent" not in proposed:
            return self._fail(task, audit, Outcome.ROUTING_FAILED, "lead_emitted_non_json"), audit

        # Host validates routing — model's vote is a hint, the truth is `task.intent`.
        assignment, reason = assign_subagent(task.intent)
        if assignment is None:
            return self._fail(task, audit, Outcome.ROUTING_FAILED, reason or "no_assignment"), audit
        audit.record(
            "route_decided",
            actor,
            {
                "intent": task.intent.value,
                "subagent": assignment.subagent,
                "model_proposed": proposed.get("subagent"),
                "model_agreed": proposed.get("subagent") == assignment.subagent,
            },
        )

        # --- 2. Budget check. ----------------------------------------------- #
        if audit.totals["cost_usd"] > self.budgets.max_total_cost_usd:
            return self._fail(task, audit, Outcome.BUDGET_EXCEEDED, "lead_cost"), audit

        # --- 3. Dispatch to one subagent. ----------------------------------- #
        subagent = DeveloperSubagent(
            client=self.client,
            tool_ctx=self.tool_ctx,
            assignment=assignment,
            budgets=self.subagent_budgets,
        )
        report = subagent.run(task, audit)
        if report.status == Status.FAILED:
            return (
                TaskReport(
                    task_id=task.task_id,
                    outcome=Outcome.SUBAGENT_FAILED,
                    intent=task.intent,
                    subagent=assignment.subagent,
                    summary=report.summary,
                    tool_calls=report.tool_calls,
                    failure_reason=report.note or "subagent_failed",
                ),
                audit,
            )

        audit.record("final", actor, {"outcome": Outcome.COMPLETED.value})
        return (
            TaskReport(
                task_id=task.task_id,
                outcome=Outcome.COMPLETED,
                intent=task.intent,
                subagent=assignment.subagent,
                summary=report.summary,
                tool_calls=report.tool_calls,
            ),
            audit,
        )

    def _fail(
        self,
        task: DevTask,
        audit: DevAudit,
        outcome: Outcome,
        reason: str,
    ) -> TaskReport:
        audit.record("final", "lead", {"outcome": outcome.value, "reason": reason})
        return TaskReport(
            task_id=task.task_id,
            outcome=outcome,
            intent=task.intent,
            subagent=None,
            summary=f"failed: {reason}",
            failure_reason=reason,
        )


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #


def _extract_text(response: Any) -> str:
    parts: list[str] = []
    for block in response.content:
        text = getattr(block, "text", None)
        if isinstance(text, str):
            parts.append(text)
    return "".join(parts).strip()


def _parse_json(blob: str) -> Any:
    if not blob:
        return None
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        pass
    if "```" in blob:
        fenced = blob.split("```")
        for chunk in fenced:
            chunk = chunk.strip()
            if chunk.startswith("json"):
                chunk = chunk[len("json"):].strip()
            try:
                return json.loads(chunk)
            except json.JSONDecodeError:
                continue
    return None
