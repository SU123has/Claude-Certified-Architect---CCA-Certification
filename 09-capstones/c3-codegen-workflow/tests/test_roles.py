"""Tests that role config is internally consistent."""

from __future__ import annotations

from roles import DEFAULT_ROLES, ROLE_PROMPTS, ROLES


def test_all_roles_have_specs() -> None:
    for r in ROLES:
        assert r in DEFAULT_ROLES
        assert DEFAULT_ROLES[r].name == r


def test_all_roles_have_prompts() -> None:
    for r in ROLES:
        assert r in ROLE_PROMPTS
        assert "JSON" in ROLE_PROMPTS[r]


def test_planner_uses_opus() -> None:
    assert "opus" in DEFAULT_ROLES["planner"].model


def test_tester_uses_haiku() -> None:
    assert "haiku" in DEFAULT_ROLES["tester"].model


def test_temperatures_are_low() -> None:
    # Codegen wants determinism; refuse to ship a high-temp default.
    assert all(spec.temperature <= 0.3 for spec in DEFAULT_ROLES.values())
