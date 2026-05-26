from router import assign_subagent
from schemas import Intent


def test_search_routes_to_search_subagent_with_only_search_tools() -> None:
    a, err = assign_subagent(Intent.SEARCH)
    assert err is None
    assert a is not None
    assert a.subagent == "search"
    assert {t["name"] for t in a.tools} == {"Grep", "Glob", "Read"}
    assert len(a.tools) <= 5


def test_edit_routes_to_edit_subagent_with_only_edit_tools() -> None:
    a, err = assign_subagent(Intent.EDIT)
    assert err is None
    assert a is not None
    assert a.subagent == "edit"
    assert {t["name"] for t in a.tools} == {"Read", "Edit", "Write"}


def test_exec_routes_to_exec_subagent_with_only_bash() -> None:
    a, err = assign_subagent(Intent.EXEC)
    assert err is None
    assert a is not None
    assert a.subagent == "exec"
    assert {t["name"] for t in a.tools} == {"Bash"}


def test_no_subagent_holds_more_than_five_tools() -> None:
    for intent in Intent:
        a, _ = assign_subagent(intent)
        assert a is not None
        assert len(a.tools) <= 5, f"{a.subagent} holds {len(a.tools)} tools"
