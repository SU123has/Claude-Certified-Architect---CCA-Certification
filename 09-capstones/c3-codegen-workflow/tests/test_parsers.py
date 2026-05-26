"""Tests for the JSON response parser."""

from __future__ import annotations

from dataclasses import dataclass

from parsers import extract_text, parse_json_object


@dataclass
class _Block:
    text: str


@dataclass
class _Msg:
    content: list


def test_extract_text_joins_blocks() -> None:
    msg = _Msg(content=[_Block(text="a"), _Block(text="b")])
    assert extract_text(msg) == "a\nb"


def test_extract_text_skips_blocks_without_text() -> None:
    class NoText: pass
    msg = _Msg(content=[_Block(text="hi"), NoText()])
    assert extract_text(msg) == "hi"


def test_parse_json_object_clean() -> None:
    obj, err = parse_json_object('{"a": 1}')
    assert err is None and obj == {"a": 1}


def test_parse_json_object_with_fence() -> None:
    obj, err = parse_json_object('Here you go:\n```json\n{"a": 1}\n```\nThanks.')
    assert err is None and obj == {"a": 1}


def test_parse_json_object_embedded() -> None:
    obj, err = parse_json_object('chatty prose {"a": 1, "b": [1,2]} more prose')
    assert err is None and obj["a"] == 1


def test_parse_json_object_nested_braces_in_strings() -> None:
    obj, err = parse_json_object('{"a": "this has } in it", "b": 2}')
    assert err is None and obj["b"] == 2


def test_parse_json_object_empty_returns_error() -> None:
    obj, err = parse_json_object("")
    assert obj is None and err is not None


def test_parse_json_object_no_object_returns_error() -> None:
    obj, err = parse_json_object("not json at all")
    assert obj is None and err is not None
