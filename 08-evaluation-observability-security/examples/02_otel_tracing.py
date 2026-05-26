"""Example 02 — OTel-style tracing (Lesson 7.2).

A minimal in-process tracer that mimics OpenTelemetry semantics:

- `Tracer` creates `Span`s with parent/child links.
- `Span` is a context-manager that records timing and attributes.
- Tracer maintains a thread-local-ish active span stack so child
  spans pick up their parent automatically.
- `Span.event` records timestamped events (logs) on the span.
- `Tracer.finish_trace()` returns the rooted tree.

We also include `aggregate_token_usage` and a tail-based sampling
helper, because those are the agent-specific bits not in vanilla
OTel.
"""

from __future__ import annotations

import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator, Literal


SpanStatus = Literal["ok", "error", "unset"]


@dataclass
class SpanEvent:
    timestamp: float
    name: str
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class Span:
    name: str
    span_id: str
    trace_id: str
    parent_span_id: str | None
    start_time: float
    end_time: float | None = None
    status: SpanStatus = "unset"
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[SpanEvent] = field(default_factory=list)
    children: list["Span"] = field(default_factory=list)

    @property
    def duration_ms(self) -> float:
        if self.end_time is None:
            return 0.0
        return (self.end_time - self.start_time) * 1000.0

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value

    def event(self, name: str, **attrs: Any) -> None:
        self.events.append(
            SpanEvent(timestamp=time.time(), name=name, attributes=dict(attrs))
        )


class Tracer:
    """Single-thread tracer for examples and tests.

    Production code would use OTel SDK + a real exporter; the data
    model is the same.
    """

    def __init__(self, *, now: callable = time.time) -> None:
        self._now = now
        self._stack: list[Span] = []
        self._all_spans: list[Span] = []
        self._trace_id: str | None = None

    @property
    def active_span(self) -> Span | None:
        return self._stack[-1] if self._stack else None

    @contextmanager
    def start_span(self, name: str, **attributes: Any) -> Iterator[Span]:
        if self._trace_id is None:
            self._trace_id = uuid.uuid4().hex[:16]
        parent = self.active_span
        span = Span(
            name=name,
            span_id=uuid.uuid4().hex[:8],
            trace_id=self._trace_id,
            parent_span_id=parent.span_id if parent else None,
            start_time=self._now(),
            attributes=dict(attributes),
        )
        if parent is not None:
            parent.children.append(span)
        self._stack.append(span)
        self._all_spans.append(span)
        try:
            yield span
            if span.status == "unset":
                span.status = "ok"
        except Exception as e:
            span.status = "error"
            span.set_attribute("error.type", type(e).__name__)
            span.set_attribute("error.message", str(e))
            span.event("exception", error_type=type(e).__name__, message=str(e))
            raise
        finally:
            span.end_time = self._now()
            self._stack.pop()

    def finish_trace(self) -> Span:
        """Return the root span of the recorded trace."""
        if not self._all_spans:
            raise RuntimeError("no spans recorded")
        roots = [s for s in self._all_spans if s.parent_span_id is None]
        if len(roots) != 1:
            raise RuntimeError(f"expected exactly 1 root span, got {len(roots)}")
        return roots[0]

    def all_spans(self) -> list[Span]:
        return list(self._all_spans)


# --------------------------------------------------------------------------- #
# Aggregations                                                                 #
# --------------------------------------------------------------------------- #


@dataclass
class TokenAggregate:
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float
    llm_call_count: int


def aggregate_token_usage(root: Span) -> TokenAggregate:
    """Sum token & cost attributes across all `llm.call` spans in the trace."""
    total = TokenAggregate(0, 0, 0, 0, 0.0, 0)
    for span in _walk(root):
        if span.name != "llm.call":
            continue
        total.input_tokens += int(span.attributes.get("input_tokens", 0))
        total.output_tokens += int(span.attributes.get("output_tokens", 0))
        total.cache_read_tokens += int(span.attributes.get("cache_read_tokens", 0))
        total.cache_write_tokens += int(span.attributes.get("cache_write_tokens", 0))
        total.cost_usd += float(span.attributes.get("cost_usd", 0.0))
        total.llm_call_count += 1
    return total


def _walk(span: Span) -> Iterator[Span]:
    yield span
    for c in span.children:
        yield from _walk(c)


def find_spans_by_name(root: Span, name: str) -> list[Span]:
    return [s for s in _walk(root) if s.name == name]


# --------------------------------------------------------------------------- #
# Tail-based sampling                                                          #
# --------------------------------------------------------------------------- #


@dataclass
class SamplingPolicy:
    """Tail-based policy: keep traces matching any 'interesting' rule, drop
    the rest at the random rate."""
    random_rate: float = 0.01
    keep_if_error: bool = True
    keep_if_latency_ms_over: float | None = 2000.0
    keep_if_cost_over: float | None = 0.50
    keep_if_attribute_equals: dict[str, Any] = field(default_factory=dict)


def should_keep_trace(
    root: Span,
    policy: SamplingPolicy,
    *,
    random_value: float,
) -> tuple[bool, str]:
    """Decide whether to keep this trace. `random_value` must be in [0, 1].
    Returning (True, reason) lets callers log why a trace was retained."""
    if policy.keep_if_error and root.status == "error":
        return True, "error"
    if any(s.status == "error" for s in _walk(root)):
        return True, "child_error"
    if policy.keep_if_latency_ms_over is not None and root.duration_ms > policy.keep_if_latency_ms_over:
        return True, f"latency>{policy.keep_if_latency_ms_over}ms"
    if policy.keep_if_cost_over is not None:
        usage = aggregate_token_usage(root)
        if usage.cost_usd > policy.keep_if_cost_over:
            return True, f"cost>${policy.keep_if_cost_over:.2f}"
    for k, v in policy.keep_if_attribute_equals.items():
        for span in _walk(root):
            if span.attributes.get(k) == v:
                return True, f"attr {k}={v}"
    if random_value < policy.random_rate:
        return True, "random"
    return False, "drop"
