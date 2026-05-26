"""Extract a single JSON object from a model response.

The Claude *Messages* API returns content blocks. For Claude Code-style
JSON-only prompts, the model returns one `TextBlock`. Real models
sometimes wrap JSON in code fences despite instructions. This parser
handles both shapes.

We do NOT use `tool_use` here because the workflow is deterministic:
we know exactly which schema we want from each role. Tool-use is for
*models choosing* between tools.
"""

from __future__ import annotations

import json
import re
from typing import Any


_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def extract_text(message: Any) -> str:
    """Concatenate `TextBlock.text` across the message content."""
    parts: list[str] = []
    for block in getattr(message, "content", []) or []:
        text = getattr(block, "text", None)
        if isinstance(text, str):
            parts.append(text)
    return "\n".join(parts).strip()


def parse_json_object(text: str) -> tuple[Any, str | None]:
    """Best-effort JSON-object extraction.

    Strategy:
    1. Try `json.loads` directly.
    2. If the model wrapped JSON in a ```json fence, extract and parse.
    3. As a last resort, find the first balanced {...} substring.

    Returns (obj, None) on success or (None, "reason") on failure.
    """
    if not text:
        return None, "empty response"

    candidates = [text]
    fence = _FENCE_RE.search(text)
    if fence:
        candidates.insert(0, fence.group(1))
    span = _first_balanced_object(text)
    if span is not None:
        candidates.append(span)

    last_err: str = "no candidate"
    for cand in candidates:
        try:
            return json.loads(cand), None
        except json.JSONDecodeError as exc:
            last_err = f"json decode: {exc.msg} at {exc.pos}"

    return None, last_err


def _first_balanced_object(text: str) -> str | None:
    """Return the first `{...}` substring with balanced braces, ignoring
    braces inside string literals. Cheap and good enough for our use."""
    depth = 0
    start = -1
    in_string = False
    escape = False
    for i, ch in enumerate(text):
        if in_string:
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
            continue
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            if depth == 0:
                continue
            depth -= 1
            if depth == 0 and start >= 0:
                return text[start: i + 1]
    return None
