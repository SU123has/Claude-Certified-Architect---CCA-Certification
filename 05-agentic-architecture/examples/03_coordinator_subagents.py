"""Example 03 — Coordinator with parallel subagents (Lessons 4.3 + 4.4).

Demonstrates:

- A coordinator that dispatches multiple subagents in parallel using
  `concurrent.futures.ThreadPoolExecutor` (FakeClaudeClient is sync so
  threads are the cleanest local concurrency primitive).
- Each subagent is a `SubAgent` with its own narrow tool roster, its
  own `messages` list, and its own client — bulkheads.
- Bounded concurrency (semaphore-style via the executor's max_workers).
- Structured fan-in: subagents return small `SubagentResult` dicts the
  coordinator merges.
- Deadline propagation: coordinator's remaining budget is passed down.

This does not use `asyncio` deliberately, to keep the curriculum
beginner-friendly. The principles port directly to async.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
from dataclasses import dataclass, field
from typing import Any, Callable

from lib.anthropic_client import LLMPort, Message


# --------------------------------------------------------------------------- #
# Subagent                                                                     #
# --------------------------------------------------------------------------- #


@dataclass
class SubAgent:
    name: str
    client: LLMPort
    system: str
    tools_spec: list[dict[str, Any]] = field(default_factory=list)
    tool_handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = field(default_factory=dict)
    max_steps: int = 5

    def run(self, goal: str, *, deadline_seconds: float) -> dict[str, Any]:
        """Run the subagent. Returns a small structured result dict."""
        start = time.monotonic()
        messages: list[dict[str, Any]] = [{"role": "user", "content": goal}]
        for step in range(self.max_steps):
            if time.monotonic() - start > deadline_seconds:
                return {"subagent": self.name, "isError": True,
                        "errorCategory": "timeout", "message": "deadline exceeded"}
            msg: Message = self.client.messages.create(
                model="claude-haiku-4",
                max_tokens=512,
                temperature=0.0,
                system=self.system,
                tools=self.tools_spec,
                tool_choice={"type": "auto"} if self.tools_spec else None,
                messages=messages,
            )
            if msg.stop_reason == "end_turn":
                return {"subagent": self.name, "isError": False, "summary": msg.text}
            if msg.stop_reason == "tool_use":
                messages.append({"role": "assistant", "content": msg.content})
                results = []
                for tu in msg.tool_uses:
                    h = self.tool_handlers.get(tu.name)
                    if h is None:
                        out = {"isError": True, "message": f"unknown tool {tu.name!r}"}
                    else:
                        out = h(tu.input)
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": tu.id,
                        "is_error": bool(out.get("isError")),
                        "content": str(out),
                    })
                messages.append({"role": "user", "content": results})
                continue
            return {"subagent": self.name, "isError": True,
                    "errorCategory": "internal_error",
                    "message": f"unexpected stop_reason {msg.stop_reason!r}"}
        return {"subagent": self.name, "isError": True,
                "errorCategory": "internal_error",
                "message": "subagent step budget exhausted"}


# --------------------------------------------------------------------------- #
# Coordinator                                                                  #
# --------------------------------------------------------------------------- #


@dataclass
class Coordinator:
    subagents: dict[str, SubAgent]
    max_workers: int = 5
    deadline_seconds: float = 30.0

    def fan_out(self, dispatches: list[tuple[str, str]]) -> list[dict[str, Any]]:
        """Run subagents in parallel.

        `dispatches`: list of (subagent_name, goal) tuples.
        Returns: list of structured results in dispatch order.
        """
        start = time.monotonic()
        results: list[dict[str, Any]] = [None] * len(dispatches)  # type: ignore[list-item]

        def run_one(idx: int, sa_name: str, goal: str) -> tuple[int, dict[str, Any]]:
            sa = self.subagents.get(sa_name)
            if sa is None:
                return idx, {
                    "subagent": sa_name,
                    "isError": True,
                    "errorCategory": "invalid_input",
                    "message": f"unknown subagent {sa_name!r}",
                }
            remaining = max(0.0, self.deadline_seconds - (time.monotonic() - start))
            return idx, sa.run(goal, deadline_seconds=remaining)

        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            futures = [
                ex.submit(run_one, i, name, goal)
                for i, (name, goal) in enumerate(dispatches)
            ]
            # Safety-net timeout is intentionally generous; the SubAgent's own
            # deadline check is the real budget enforcement.
            safety = max(self.deadline_seconds * 3.0, 5.0)
            for fut in futures:
                idx, payload = fut.result(timeout=safety)
                results[idx] = payload
        return results

    @staticmethod
    def aggregate(results: list[dict[str, Any]]) -> dict[str, Any]:
        """Default best-effort fan-in: split successes vs failures."""
        successes = [r for r in results if not r.get("isError")]
        failures = [r for r in results if r.get("isError")]
        return {
            "ok_count": len(successes),
            "fail_count": len(failures),
            "summaries": [r.get("summary") for r in successes],
            "failures": failures,
        }


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    from lib.anthropic_client import FakeClaudeClient, ScriptedResponse

    def make_sa(name: str, text: str) -> SubAgent:
        return SubAgent(
            name=name,
            client=FakeClaudeClient(script=[ScriptedResponse(text=text)]),
            system=f"You are subagent {name}.",
        )

    coord = Coordinator(subagents={
        "researcher_a": make_sa("researcher_a", "Vendor A is HIPAA-compliant."),
        "researcher_b": make_sa("researcher_b", "Vendor B is NOT HIPAA-compliant."),
        "researcher_c": make_sa("researcher_c", "Vendor C is HIPAA-compliant."),
    })
    results = coord.fan_out([
        ("researcher_a", "Check Vendor A"),
        ("researcher_b", "Check Vendor B"),
        ("researcher_c", "Check Vendor C"),
    ])
    print(coord.aggregate(results))


if __name__ == "__main__":
    main()
