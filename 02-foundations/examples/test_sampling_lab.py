"""Tests for example 03 — sampling lab."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

lab = importlib.import_module("03_sampling_lab")  # type: ignore[assignment]

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse  # noqa: E402


def test_strict_mode_pins_temperature_to_zero() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="ok")])
    lab.ask(client, "anything", mode="strict")
    assert client.last_call["temperature"] == 0.0
    assert client.last_call["top_p"] == 1.0


def test_creative_mode_uses_nonzero_temperature() -> None:
    client = FakeClaudeClient(script=[ScriptedResponse(text="ok")])
    lab.ask(client, "anything", mode="creative")
    assert client.last_call["temperature"] > 0.0


def test_profiles_are_immutable() -> None:
    p = lab.PROFILES["strict"]
    with pytest.raises(Exception):
        p.temperature = 1.0  # type: ignore[misc]
