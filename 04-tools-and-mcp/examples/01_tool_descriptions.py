"""Example 01 — Tool-description linter (Lesson 3.1).

A small static linter that flags tool definitions which violate the
design rules from Lesson 3.1. Plug it into CI to keep your tool roster
on-spec without relying on human review.

The linter is intentionally *opinionated* — most real teams encode
specific house rules. Treat this as a starting template.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_VERB_PREFIXES = (
    "get_",
    "list_",
    "search_",
    "create_",
    "update_",
    "delete_",
    "compute_",
    "send_",
    "fetch_",
    "request_",
)

_SNAKE_CASE = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class LintIssue:
    severity: str  # "error" | "warning"
    code: str
    message: str


@dataclass(frozen=True)
class LintReport:
    tool_name: str
    issues: list[LintIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)

    @property
    def errors(self) -> list[LintIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[LintIssue]:
        return [i for i in self.issues if i.severity == "warning"]


# --------------------------------------------------------------------------- #
# Individual rule checks. Each returns a (possibly empty) list of issues.      #
# --------------------------------------------------------------------------- #


def _check_name(tool: dict[str, Any]) -> list[LintIssue]:
    issues: list[LintIssue] = []
    name = tool.get("name", "")
    if not name:
        return [LintIssue("error", "name_missing", "Tool has no name.")]
    if not _SNAKE_CASE.match(name):
        issues.append(
            LintIssue("error", "name_not_snake_case", f"{name!r} is not snake_case.")
        )
    if not any(name.startswith(p) for p in _VERB_PREFIXES):
        issues.append(
            LintIssue(
                "warning",
                "name_missing_verb_prefix",
                f"{name!r} does not start with an approved verb "
                f"({', '.join(_VERB_PREFIXES)}).",
            )
        )
    if len(name) < 3:
        issues.append(LintIssue("error", "name_too_short", f"{name!r} is too short."))
    return issues


def _check_description(tool: dict[str, Any]) -> list[LintIssue]:
    issues: list[LintIssue] = []
    desc = tool.get("description", "") or ""
    if len(desc) < 80:
        issues.append(
            LintIssue(
                "error",
                "description_too_short",
                f"Description is {len(desc)} chars; need ≥ 80.",
            )
        )
    if "do not" not in desc.lower() and "not for" not in desc.lower():
        issues.append(
            LintIssue(
                "warning",
                "description_missing_negative_scope",
                "Description should state when NOT to use this tool.",
            )
        )
    return issues


def _check_schema(tool: dict[str, Any]) -> list[LintIssue]:
    issues: list[LintIssue] = []
    schema = tool.get("input_schema") or tool.get("inputSchema") or {}
    if schema.get("type") != "object":
        issues.append(
            LintIssue("error", "schema_not_object", "Top-level schema must be type: object.")
        )
        return issues
    if schema.get("additionalProperties", True) is not False:
        issues.append(
            LintIssue(
                "error",
                "schema_open_object",
                "Top-level object must set additionalProperties: false.",
            )
        )
    props = schema.get("properties", {}) or {}
    for prop_name, prop in props.items():
        if not isinstance(prop, dict):
            continue
        if not prop.get("description"):
            issues.append(
                LintIssue(
                    "warning",
                    "property_missing_description",
                    f"Property {prop_name!r} has no description.",
                )
            )
        # Unbounded strings are a soft warning.
        prop_type = prop.get("type")
        if prop_type == "string" and "maxLength" not in prop and "enum" not in prop:
            issues.append(
                LintIssue(
                    "warning",
                    "string_unbounded",
                    f"String property {prop_name!r} has no maxLength.",
                )
            )
    if not props:
        issues.append(LintIssue("warning", "schema_no_properties", "Schema has no properties."))
    return issues


def lint_tool(tool: dict[str, Any]) -> LintReport:
    name = tool.get("name", "<unnamed>")
    issues = _check_name(tool) + _check_description(tool) + _check_schema(tool)
    return LintReport(tool_name=name, issues=issues)


def lint_tools(tools: list[dict[str, Any]]) -> list[LintReport]:
    """Lint each tool AND check for cross-tool issues (e.g., name collisions)."""
    reports = [lint_tool(t) for t in tools]
    names = [t.get("name", "") for t in tools]
    duplicates = {n for n in names if names.count(n) > 1 and n}
    for r in reports:
        if r.tool_name in duplicates:
            r.issues.append(
                LintIssue(
                    "error",
                    "duplicate_name",
                    f"Tool name {r.tool_name!r} is registered more than once.",
                )
            )
    return reports


# --------------------------------------------------------------------------- #
# Demo entry point.                                                             #
# --------------------------------------------------------------------------- #


GOOD_TOOL = {
    "name": "search_invoices",
    "description": (
        "Search invoices in the ACME Retail index by free-text query, "
        "optionally filtered by date range. Use this for invoice lookups by "
        "vendor, order ID, or fuzzy text. Do NOT use for billing-account "
        "queries (use get_billing_account)."
    ),
    "input_schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "query": {
                "type": "string",
                "description": "Free-text query string.",
                "minLength": 1,
                "maxLength": 200,
            },
            "limit": {
                "type": "integer",
                "description": "Max results to return.",
                "minimum": 1,
                "maximum": 20,
            },
        },
        "required": ["query"],
    },
}

BAD_TOOL = {
    "name": "DB",
    "description": "queries the db",
    "input_schema": {
        "type": "object",
        "properties": {"q": {"type": "string"}},
    },
}


def main() -> None:
    for tool in (GOOD_TOOL, BAD_TOOL):
        report = lint_tool(tool)
        print(f"\n=== {report.tool_name} === ok={report.ok}")
        for issue in report.issues:
            print(f"  [{issue.severity}] {issue.code}: {issue.message}")


if __name__ == "__main__":
    main()
