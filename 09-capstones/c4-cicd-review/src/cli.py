"""Non-interactive CLI shim for the CI/CD review pipeline.

WHY THIS EXISTS
---------------
Exam scenario 5 (CI/CD code review automation) tests recognition of the
correct Claude Code invocation pattern for pipelines:

    correct      :  -p (print mode, non-interactive) + --output-format json
    anti-pattern :  interactive REPL, stdin piping, plain-text scraping

This shim mirrors that contract for *our* host-side pipeline. It:

* takes a pull request as a JSON file path (``--pr``),
* runs the synchronous ``ReviewPipeline`` exactly once,
* emits a structured JSON report on stdout (no prose, no prompts).

``-p`` is accepted as a *no-op flag* — there is no other mode. We keep
it so the invocation in CI scripts matches the muscle memory the exam
tests, and so reviewers can grep for it.

USAGE
-----
    python -m cli --pr pr.json -p --output-format json [--script script.json]

The ``--script`` flag is offline-only: it loads a list of scripted
responses for ``FakeClaudeClient``, mirroring how the test suite drives
the pipeline. In a real environment you would inject an Anthropic
client adapter here instead.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Sequence

from lib.anthropic_client import FakeClaudeClient, ScriptedResponse, TextBlock

from pipeline import ReviewPipeline
from schemas import FileDiff, PullRequest, PullRequestReport
from telemetry import PipelineAudit


SUPPORTED_OUTPUT_FORMATS = ("json",)


# --------------------------------------------------------------------------- #
# Loading                                                                      #
# --------------------------------------------------------------------------- #


def load_pull_request(path: Path) -> PullRequest:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("pr file must contain a JSON object")
    files_raw = raw.get("files", [])
    if not isinstance(files_raw, list):
        raise ValueError("pr.files must be a list")
    files = tuple(
        FileDiff(
            path=str(f["path"]),
            kind=str(f.get("kind", "modified")),
            content=str(f.get("content", "")),
            additions=int(f.get("additions", 0)),
            deletions=int(f.get("deletions", 0)),
        )
        for f in files_raw
    )
    return PullRequest(
        pr_id=str(raw.get("pr_id", "")),
        title=str(raw.get("title", "")),
        files=files,
    )


def load_script(path: Path) -> list[ScriptedResponse]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("script file must contain a JSON list")
    out: list[ScriptedResponse] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"script[{i}] must be an object")
        if "json" in item:
            text = json.dumps(item["json"])
        elif "text" in item:
            text = str(item["text"])
        else:
            raise ValueError(f"script[{i}] must have 'json' or 'text' key")
        out.append(ScriptedResponse(content=[TextBlock(text=text)], stop_reason="end_turn"))
    return out


# --------------------------------------------------------------------------- #
# Serialisation                                                                #
# --------------------------------------------------------------------------- #


def report_to_dict(report: PullRequestReport, audit: PipelineAudit) -> dict[str, Any]:
    return {
        "pr_id": report.pr_id,
        "outcome": report.outcome,
        "failure_reason": report.failure_reason,
        "triages": [asdict(t) for t in report.triages],
        "findings": [asdict(f) for f in report.findings],
        "gate": asdict(report.gate) if report.gate is not None else None,
        "audit": {
            "total_input_tokens": audit.total_input_tokens,
            "total_output_tokens": audit.total_output_tokens,
            "total_cost_usd": audit.total_cost_usd,
            "cost_by_stage": dict(audit.cost_by_stage),
        },
    }


# --------------------------------------------------------------------------- #
# Entry point                                                                  #
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="c4-review",
        description=(
            "Non-interactive CI/CD code-review pipeline. Reads a pull "
            "request from JSON, runs the scatter-gather review, and prints "
            "a structured report on stdout."
        ),
    )
    parser.add_argument(
        "--pr",
        required=True,
        type=Path,
        help="Path to a PR JSON file (pr_id, title, files[]).",
    )
    parser.add_argument(
        "-p",
        "--print",
        dest="print_mode",
        action="store_true",
        help=(
            "Non-interactive 'print' mode. Accepted for parity with the "
            "Claude Code CLI contract used in CI; this tool has no other "
            "mode, so the flag is a no-op. Documented to avoid the "
            "anti-pattern of interactive or stdin-piped invocations."
        ),
    )
    parser.add_argument(
        "--output-format",
        choices=SUPPORTED_OUTPUT_FORMATS,
        default="json",
        help="Output format. Only 'json' is supported (structured CI output).",
    )
    parser.add_argument(
        "--script",
        type=Path,
        default=None,
        help=(
            "Offline-only: path to a JSON list of scripted model responses "
            "for FakeClaudeClient. Required in this hermetic curriculum; in "
            "production a real Anthropic client adapter would be injected."
        ),
    )
    return parser


def _build_client(script_path: Path | None) -> FakeClaudeClient:
    if script_path is None:
        raise SystemExit(
            "error: --script is required in this offline environment; "
            "no real Anthropic client adapter is wired up."
        )
    return FakeClaudeClient(script=load_script(script_path))


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    pr = load_pull_request(args.pr)
    client = _build_client(args.script)
    report, audit = ReviewPipeline(client=client).run(pr)

    payload = report_to_dict(report, audit)
    sys.stdout.write(json.dumps(payload, sort_keys=True, indent=2))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":    # pragma: no cover - exercised via __main__.py
    raise SystemExit(main())
