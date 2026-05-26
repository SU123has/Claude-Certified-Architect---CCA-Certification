"""
.mcp.json parser with environment-variable substitution and a hardcoded-secret
gate.  Scenario 4 explicitly tests:

  * project-level `.mcp.json` (NOT `~/.claude.json`)
  * `${VAR}` substitution from environment
  * never commit a real key — every secret must flow via env

We model that as a pure function: `parse_mcp_config(raw, env)`.  Failure cases
return `(None, "reason")`; success returns `(MCPConfig, None)`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping


VAR_RE = re.compile(r"\$\{([A-Z_][A-Z0-9_]*)\}")

# Patterns we consider obvious "this is a hardcoded secret" smells.  These are
# matched against the FINAL value (after env substitution would have happened
# — but only literal-value paths reach this check; resolved-from-env values are
# accepted because the developer never typed them into the file).
HARDCODED_SECRET_PATTERNS = (
    re.compile(r"^sk-[A-Za-z0-9_\-]{16,}$"),  # Anthropic / OpenAI style
    re.compile(r"^ghp_[A-Za-z0-9_]{20,}$"),   # GitHub personal token
    re.compile(r"^xoxb-[A-Za-z0-9\-]{10,}$"),  # Slack bot token
    re.compile(r"^Bearer\s+\S{16,}$"),         # Bearer literal
)


@dataclass(frozen=True)
class MCPServer:
    name: str
    command: str
    args: tuple[str, ...]
    env: Mapping[str, str]


@dataclass(frozen=True)
class MCPConfig:
    servers: tuple[MCPServer, ...]


def _looks_like_hardcoded_secret(value: str) -> bool:
    return any(p.match(value) for p in HARDCODED_SECRET_PATTERNS)


def parse_mcp_config(
    raw: str | Mapping[str, Any],
    env: Mapping[str, str],
) -> tuple[MCPConfig | None, str | None]:
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            return None, f"invalid_json:{exc.msg}"
    elif isinstance(raw, Mapping):
        data = dict(raw)
    else:
        return None, "not_a_mapping"

    servers_raw = data.get("servers")
    if not isinstance(servers_raw, Mapping) or not servers_raw:
        return None, "missing_servers"

    parsed: list[MCPServer] = []
    for name, body in servers_raw.items():
        if not isinstance(name, str) or not name.strip():
            return None, "bad_server_name"
        if not isinstance(body, Mapping):
            return None, f"server_{name}_not_a_mapping"
        command = body.get("command")
        if not isinstance(command, str) or not command.strip():
            return None, f"server_{name}_missing_command"
        args_raw = body.get("args", [])
        if not isinstance(args_raw, list):
            return None, f"server_{name}_bad_args"
        args = tuple(str(a) for a in args_raw)
        env_raw = body.get("env", {})
        if not isinstance(env_raw, Mapping):
            return None, f"server_{name}_bad_env"

        resolved_env: dict[str, str] = {}
        for key, value in env_raw.items():
            if not isinstance(key, str) or not isinstance(value, str):
                return None, f"server_{name}_bad_env_entry"
            # 1. If the value is JUST `${VAR}` (entire field), substitute from
            #    env.  This is the canonical pattern and never triggers the
            #    hardcoded-secret check.
            full_match = VAR_RE.fullmatch(value)
            if full_match:
                var = full_match.group(1)
                if var not in env:
                    return None, f"server_{name}_unset_env_var:{var}"
                resolved_env[key] = env[var]
                continue
            # 2. If the value embeds `${VAR}` mixed with literal text, partial
            #    substitution is allowed but the final string is then checked
            #    against the hardcoded-secret patterns (catches things like
            #    `Bearer ${TOKEN}` where TOKEN env value is itself a literal
            #    secret-shaped string typed into .env).
            def _sub(match: re.Match[str]) -> str:
                var = match.group(1)
                return env.get(var, match.group(0))

            substituted = VAR_RE.sub(_sub, value)
            unresolved = VAR_RE.search(substituted)
            if unresolved:
                return None, f"server_{name}_unset_env_var:{unresolved.group(1)}"
            if _looks_like_hardcoded_secret(substituted):
                return None, f"server_{name}_hardcoded_secret:{key}"
            resolved_env[key] = substituted

        parsed.append(
            MCPServer(name=name, command=command, args=args, env=resolved_env)
        )

    return MCPConfig(servers=tuple(parsed)), None
