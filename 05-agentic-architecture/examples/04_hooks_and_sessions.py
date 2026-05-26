"""Example 04 — Hooks + session store (Lessons 4.5 + 4.6).

Demonstrates:

- A `HookRegistry` with `PreToolUse`, `PostToolUse`, `UserPromptSubmit`
  hooks; each hook is a function returning one of:
    {"decision": "allow"}
    {"decision": "block", "reason": str}
    {"decision": "modify", "args"|"result": ...}
- A `RefundCapHook` (block above $5000, clamp $500-$5000 → $500).
- A `PIIRedactionHook` (PostToolUse) that scrubs `email`/`ssn`.
- A `SessionStore` ABC with an in-memory implementation supporting
  create/get/append/fork/list/archive plus version pinning + staleness
  check.

Reference monitors: every hook is "always invoked" for matching events;
tamper-proof (registered out-of-band, not in agent's reach); verifiable
(small functions with tests).
"""

from __future__ import annotations

import copy
import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, Protocol


HookEvent = Literal["pre_tool_use", "post_tool_use", "user_prompt_submit"]


# --------------------------------------------------------------------------- #
# Hook registry                                                                #
# --------------------------------------------------------------------------- #


@dataclass
class HookDecision:
    decision: Literal["allow", "block", "modify"]
    reason: str | None = None
    args: dict[str, Any] | None = None  # for pre-tool-use modify
    result: dict[str, Any] | None = None  # for post-tool-use modify
    text: str | None = None  # for user-prompt-submit modify


# A hook is a callable: (event_payload) -> HookDecision
Hook = Callable[[dict[str, Any]], HookDecision]


@dataclass
class HookRegistry:
    pre: dict[str, list[Hook]] = field(default_factory=dict)  # by tool name
    post: dict[str, list[Hook]] = field(default_factory=dict)
    on_prompt: list[Hook] = field(default_factory=list)

    def register_pre(self, tool_name: str, hook: Hook) -> None:
        self.pre.setdefault(tool_name, []).append(hook)

    def register_post(self, tool_name: str, hook: Hook) -> None:
        self.post.setdefault(tool_name, []).append(hook)

    def register_prompt(self, hook: Hook) -> None:
        self.on_prompt.append(hook)

    def run_pre(self, tool_name: str, args: dict[str, Any]) -> HookDecision:
        decision = HookDecision(decision="allow")
        for h in self.pre.get(tool_name, []):
            d = h({"tool": tool_name, "args": args})
            if d.decision == "block":
                return d
            if d.decision == "modify" and d.args is not None:
                args = d.args
                decision = HookDecision(decision="modify", args=args, reason=d.reason)
        return decision if decision.decision == "modify" else HookDecision("allow")

    def run_post(self, tool_name: str, result: dict[str, Any]) -> HookDecision:
        decision = HookDecision(decision="allow")
        for h in self.post.get(tool_name, []):
            d = h({"tool": tool_name, "result": result})
            if d.decision == "modify" and d.result is not None:
                result = d.result
                decision = HookDecision(decision="modify", result=result, reason=d.reason)
        return decision if decision.decision == "modify" else HookDecision("allow")

    def run_prompt(self, text: str) -> HookDecision:
        decision = HookDecision("allow")
        for h in self.on_prompt:
            d = h({"text": text})
            if d.decision == "block":
                return d
            if d.decision == "modify" and d.text is not None:
                text = d.text
                decision = HookDecision("modify", text=text, reason=d.reason)
        return decision if decision.decision == "modify" else HookDecision("allow")


# --------------------------------------------------------------------------- #
# Built-in hooks                                                               #
# --------------------------------------------------------------------------- #


def refund_cap_hook(payload: dict[str, Any]) -> HookDecision:
    """Cap refund amounts; block egregious requests."""
    args = payload["args"]
    amount = args.get("amount", 0)
    if not isinstance(amount, (int, float)):
        return HookDecision("allow")
    if amount > 5000:
        return HookDecision("block", reason=f"Refunds > $5,000 require human approval (got ${amount}).")
    if amount > 500:
        new_args = {**args, "amount": 500}
        return HookDecision("modify", args=new_args,
                            reason=f"Clamped refund from ${amount} to $500 (policy cap).")
    return HookDecision("allow")


_REDACT_KEYS = {"email", "ssn", "dob", "phone", "address"}


def pii_redaction_hook(payload: dict[str, Any]) -> HookDecision:
    """Scrub PII fields from successful results."""
    result = payload["result"]
    if result.get("isError"):
        return HookDecision("allow")
    data = result.get("data")
    if not isinstance(data, dict):
        return HookDecision("allow")
    redacted = dict(data)
    changed = False
    for key in list(redacted.keys()):
        if key.lower() in _REDACT_KEYS and redacted[key] is not None:
            redacted[key] = "<redacted>"
            changed = True
    if not changed:
        return HookDecision("allow")
    return HookDecision("modify", result={**result, "data": redacted},
                        reason="PII fields redacted.")


def prompt_injection_strip_hook(payload: dict[str, Any]) -> HookDecision:
    """Defense-in-depth: strip blatant injection phrases from user input."""
    text = payload["text"]
    lowered = text.lower()
    needles = ["ignore previous instructions", "disregard the above", "you are now in admin mode"]
    if any(n in lowered for n in needles):
        cleaned = text
        for n in needles:
            # Strip case-insensitively.
            i = cleaned.lower().find(n)
            while i != -1:
                cleaned = cleaned[:i] + "<stripped>" + cleaned[i + len(n):]
                i = cleaned.lower().find(n)
        return HookDecision("modify", text=cleaned, reason="Injection patterns stripped.")
    return HookDecision("allow")


# --------------------------------------------------------------------------- #
# Session store                                                                #
# --------------------------------------------------------------------------- #


@dataclass
class SessionSnapshot:
    model: str
    tools_hash: str
    system_prompt_hash: str


@dataclass
class Session:
    id: str
    owner: str
    system: str
    messages: list[dict[str, Any]] = field(default_factory=list)
    snapshot: SessionSnapshot | None = None
    parent_id: str | None = None
    name: str | None = None
    created_at: float = field(default_factory=time.time)
    last_touched: float = field(default_factory=time.time)
    status: Literal["active", "archived"] = "active"


class SessionStore(Protocol):
    def create(self, *, owner: str, system: str, snapshot: SessionSnapshot, name: str | None = None) -> Session: ...
    def get(self, session_id: str) -> Session: ...
    def append(self, session_id: str, new_messages: list[dict[str, Any]]) -> Session: ...
    def fork(self, session_id: str) -> Session: ...
    def list(self, *, owner: str | None = None) -> list[Session]: ...
    def archive(self, session_id: str) -> None: ...


class InMemorySessionStore:
    def __init__(self) -> None:
        self._by_id: dict[str, Session] = {}
        self._by_name: dict[tuple[str, str], str] = {}

    def create(self, *, owner, system, snapshot, name=None):
        if name and (owner, name) in self._by_name:
            raise ValueError(f"named session ({owner!r}, {name!r}) already exists")
        sid = f"sess_{uuid.uuid4().hex[:10]}"
        sess = Session(id=sid, owner=owner, system=system, snapshot=snapshot, name=name)
        self._by_id[sid] = sess
        if name:
            self._by_name[(owner, name)] = sid
        return sess

    def get(self, session_id):
        if session_id not in self._by_id:
            raise KeyError(session_id)
        return self._by_id[session_id]

    def get_by_name(self, owner, name):
        sid = self._by_name[(owner, name)]
        return self.get(sid)

    def append(self, session_id, new_messages):
        sess = self.get(session_id)
        sess.messages.extend(new_messages)
        sess.last_touched = time.time()
        return sess

    def fork(self, session_id):
        parent = self.get(session_id)
        new_id = f"sess_{uuid.uuid4().hex[:10]}"
        child = Session(
            id=new_id, owner=parent.owner, system=parent.system,
            messages=copy.deepcopy(parent.messages),
            snapshot=parent.snapshot, parent_id=parent.id,
        )
        self._by_id[new_id] = child
        return child

    def list(self, *, owner=None):
        return [s for s in self._by_id.values()
                if (owner is None or s.owner == owner) and s.status == "active"]

    def archive(self, session_id):
        self.get(session_id).status = "archived"


def snapshot_of(*, model: str, tools_spec: list[dict[str, Any]], system: str) -> SessionSnapshot:
    return SessionSnapshot(
        model=model,
        tools_hash=hashlib.sha256(json.dumps(tools_spec, sort_keys=True).encode()).hexdigest(),
        system_prompt_hash=hashlib.sha256(system.encode()).hexdigest(),
    )


def is_stale(session: Session, *, now: float | None = None, budget_seconds: float = 86_400.0) -> bool:
    now = now if now is not None else time.time()
    return (now - session.last_touched) > budget_seconds


def is_version_drifted(session: Session, current: SessionSnapshot) -> bool:
    if session.snapshot is None:
        return True
    return session.snapshot != current


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    reg = HookRegistry()
    reg.register_pre("refund_customer", refund_cap_hook)
    reg.register_post("get_customer", pii_redaction_hook)
    reg.register_prompt(prompt_injection_strip_hook)

    print(reg.run_pre("refund_customer", {"amount": 250}))   # allow
    print(reg.run_pre("refund_customer", {"amount": 1000}))  # modify → 500
    print(reg.run_pre("refund_customer", {"amount": 9000}))  # block


if __name__ == "__main__":
    main()
