"""Example 03 — Sampling lab (Lesson 1.3).

We can't *actually* observe temperature affecting our FakeClaudeClient
(it's scripted), but we can demonstrate the **contract** your production
code should expose: every call sites pins the sampling parameters
explicitly, and tests assert on them.

This is the same pattern used by real teams to prevent "silent
temperature drift": a junior dev sets `temperature=0.9` for a demo, never
resets it, and your evals become noisy. Make `temperature` a *required*
parameter at your application boundary and the bug disappears.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from lib.anthropic_client import FakeClaudeClient, LLMPort, ScriptedResponse


Mode = Literal["strict", "creative"]


@dataclass(frozen=True)
class SamplingProfile:
    """Named sampling presets enforced at the application boundary."""

    name: str
    temperature: float
    top_p: float
    max_tokens: int


PROFILES: dict[Mode, SamplingProfile] = {
    "strict": SamplingProfile("strict", temperature=0.0, top_p=1.0, max_tokens=1024),
    "creative": SamplingProfile("creative", temperature=0.7, top_p=0.95, max_tokens=2048),
}


def ask(client: LLMPort, prompt: str, *, mode: Mode = "strict") -> str:
    """One LLM call with sampling enforced by named profile."""
    p = PROFILES[mode]
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=p.max_tokens,
        temperature=p.temperature,
        top_p=p.top_p,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.text


def main() -> None:
    client = FakeClaudeClient(
        script=[
            ScriptedResponse(text="deterministic answer"),
            ScriptedResponse(text="creative draft"),
        ]
    )
    print("strict   :", ask(client, "Extract the date from: invoice dated 2026-05-01.", mode="strict"))
    print("creative :", ask(client, "Draft a poem about reliable APIs.", mode="creative"))

    # The recorded calls let us assert on the contract.
    for call in client.calls:
        print(f"  → mode-call temperature={call['temperature']}, top_p={call['top_p']}")


if __name__ == "__main__":
    main()
