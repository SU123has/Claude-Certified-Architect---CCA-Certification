from schemas import (
    DevTask,
    Intent,
    Status,
    SubagentReport,
    validate_dev_task,
    validate_subagent_report,
)


def test_validate_dev_task_happy() -> None:
    task, err = validate_dev_task(
        {
            "task_id": "t1",
            "intent": "search",
            "description": "find usages of greet",
            "files": ["src/app.py"],
        }
    )
    assert err is None
    assert task == DevTask(
        task_id="t1",
        intent=Intent.SEARCH,
        description="find usages of greet",
        files=("src/app.py",),
    )


def test_validate_dev_task_unknown_intent() -> None:
    task, err = validate_dev_task(
        {"task_id": "t1", "intent": "refactor", "description": "x"}
    )
    assert task is None
    assert err is not None and err.startswith("unknown_intent")


def test_validate_dev_task_missing_description() -> None:
    task, err = validate_dev_task(
        {"task_id": "t1", "intent": "edit", "description": "   "}
    )
    assert task is None
    assert err == "missing_description"


def test_validate_dev_task_bad_files() -> None:
    task, err = validate_dev_task(
        {"task_id": "t1", "intent": "edit", "description": "x", "files": "not a list"}
    )
    assert task is None
    assert err == "files_not_a_list"


def test_validate_subagent_report_happy() -> None:
    report, err = validate_subagent_report(
        {"subagent": "search", "status": "complete", "summary": "found 3 usages"}
    )
    assert err is None
    assert report == SubagentReport(subagent="search", status=Status.COMPLETE, summary="found 3 usages")


def test_validate_subagent_report_unknown_subagent() -> None:
    report, err = validate_subagent_report(
        {"subagent": "refactor", "status": "complete", "summary": "x"}
    )
    assert report is None
    assert err == "unknown_subagent"


def test_validate_subagent_report_unknown_status() -> None:
    report, err = validate_subagent_report(
        {"subagent": "edit", "status": "kinda-done", "summary": "x"}
    )
    assert report is None
    assert err == "unknown_status"
