"""Tests for the non-interactive CLI shim (``-p --output-format json``)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import cli


# --------------------------------------------------------------------------- #
# Fixtures                                                                     #
# --------------------------------------------------------------------------- #


def _pr_payload() -> dict:
    return {
        "pr_id": "PR-42",
        "title": "Add helper",
        "files": [
            {"path": "src/x.py", "kind": "added", "content": "x = 1\n"},
        ],
    }


def _approve_script() -> list[dict]:
    return [
        {"json": {"path": "src/x.py", "language": "python",
                  "risk": "low", "reasons": []}},
        {"json": {"findings": []}},
        {"json": {"verdict": "approve", "rationale": "ok", "blockers": []}},
    ]


@pytest.fixture()
def pr_file(tmp_path: Path) -> Path:
    p = tmp_path / "pr.json"
    p.write_text(json.dumps(_pr_payload()), encoding="utf-8")
    return p


@pytest.fixture()
def script_file(tmp_path: Path) -> Path:
    p = tmp_path / "script.json"
    p.write_text(json.dumps(_approve_script()), encoding="utf-8")
    return p


# --------------------------------------------------------------------------- #
# Happy path                                                                   #
# --------------------------------------------------------------------------- #


def test_cli_emits_json_report_on_stdout(
    pr_file: Path, script_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = cli.main([
        "--pr", str(pr_file),
        "-p",
        "--output-format", "json",
        "--script", str(script_file),
    ])
    assert rc == 0

    out = capsys.readouterr().out.strip()
    payload = json.loads(out)        # must be valid JSON, not prose

    assert payload["pr_id"] == "PR-42"
    assert payload["outcome"] == "completed"
    assert payload["gate"]["verdict"] == "approve"
    assert payload["findings"] == []
    assert "audit" in payload
    assert "total_cost_usd" in payload["audit"]


def test_cli_print_flag_is_optional_noop(
    pr_file: Path, script_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # -p is a no-op flag; omitting it must not change behaviour.
    rc = cli.main([
        "--pr", str(pr_file),
        "--output-format", "json",
        "--script", str(script_file),
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["outcome"] == "completed"


# --------------------------------------------------------------------------- #
# Negative paths                                                               #
# --------------------------------------------------------------------------- #


def test_cli_rejects_unknown_output_format(
    pr_file: Path, script_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # argparse 'choices' must reject unknown formats with a non-zero exit.
    with pytest.raises(SystemExit) as exc:
        cli.main([
            "--pr", str(pr_file),
            "-p",
            "--output-format", "yaml",
            "--script", str(script_file),
        ])
    assert exc.value.code != 0
    err = capsys.readouterr().err
    assert "yaml" in err or "invalid choice" in err


def test_cli_requires_script_in_offline_env(
    pr_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--pr", str(pr_file), "-p", "--output-format", "json"])
    # SystemExit message goes to stderr via raise SystemExit(msg)
    assert "script" in str(exc.value).lower() or "script" in capsys.readouterr().err.lower()


def test_cli_missing_pr_flag_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["-p", "--output-format", "json"])
    assert exc.value.code != 0
