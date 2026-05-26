"""Tests for example 01 — tool-description linter."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

td = importlib.import_module("01_tool_descriptions")


def test_good_tool_has_no_errors() -> None:
    report = td.lint_tool(td.GOOD_TOOL)
    assert report.ok, [(i.code, i.message) for i in report.errors]


def test_bad_tool_fails_on_name_case_and_short_description() -> None:
    report = td.lint_tool(td.BAD_TOOL)
    codes = {i.code for i in report.issues}
    assert "name_not_snake_case" in codes
    assert "description_too_short" in codes
    assert "schema_open_object" in codes


def test_open_object_is_an_error() -> None:
    tool = {
        "name": "search_things",
        "description": "x" * 100 + " do NOT use for unrelated cases.",
        "input_schema": {
            "type": "object",
            "additionalProperties": True,
            "properties": {"q": {"type": "string", "description": "...", "maxLength": 100}},
        },
    }
    report = td.lint_tool(tool)
    assert not report.ok
    assert any(i.code == "schema_open_object" for i in report.errors)


def test_unbounded_string_is_warning_not_error() -> None:
    tool = {
        "name": "search_things",
        "description": "x" * 100 + " do NOT use for unrelated cases.",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"q": {"type": "string", "description": "...", "minLength": 1}},
        },
    }
    report = td.lint_tool(tool)
    assert report.ok
    assert any(i.code == "string_unbounded" for i in report.warnings)


def test_missing_negative_scope_is_warning_only() -> None:
    tool = {
        "name": "search_things",
        "description": (
            "Search things by free-text query and return up to 5 results from the things "
            "index. Used to find things by name, label, or fuzzy text."
        ),
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "q": {"type": "string", "description": "query", "maxLength": 100},
            },
        },
    }
    report = td.lint_tool(tool)
    assert report.ok
    assert any(i.code == "description_missing_negative_scope" for i in report.warnings)


def test_duplicate_tool_name_flagged_across_set() -> None:
    a = dict(td.GOOD_TOOL)
    b = dict(td.GOOD_TOOL)  # same name twice
    reports = td.lint_tools([a, b])
    assert all(any(i.code == "duplicate_name" for i in r.errors) for r in reports)


def test_verb_prefix_warning_for_noun_only_names() -> None:
    tool = dict(td.GOOD_TOOL)
    tool["name"] = "invoices"
    report = td.lint_tool(tool)
    assert any(i.code == "name_missing_verb_prefix" for i in report.warnings)
