from filesystem import VirtualFS
from tools_catalog import (
    ALL_TOOLS,
    EDIT_TOOLS,
    EXEC_TOOLS,
    HANDLERS,
    MAX_TOOLS_PER_AGENT,
    SEARCH_TOOLS,
    ToolContext,
)


def _ctx() -> ToolContext:
    return ToolContext(fs=VirtualFS.seeded())


# -- shape / discipline ----------------------------------------------------- #


def test_all_six_tools_present() -> None:
    assert {t["name"] for t in ALL_TOOLS} == {"Read", "Write", "Edit", "Bash", "Grep", "Glob"}


def test_each_tool_description_is_substantive() -> None:
    for tool in ALL_TOOLS:
        assert len(tool["description"]) >= 80, tool["name"]
        assert tool["input_schema"]["additionalProperties"] is False


def test_no_subagent_exceeds_budget() -> None:
    for slice_ in (SEARCH_TOOLS, EDIT_TOOLS, EXEC_TOOLS):
        assert len(slice_) <= MAX_TOOLS_PER_AGENT


def test_handlers_map_covers_all_tools() -> None:
    assert set(HANDLERS) == {t["name"] for t in ALL_TOOLS}


# -- Read / Grep / Glob ----------------------------------------------------- #


def test_read_returns_content() -> None:
    result = HANDLERS["Read"](_ctx(), {"path": "src/utils.py"})
    assert "error" not in result
    assert "greet" in result["content"]
    assert result["bytes"] > 0


def test_read_not_found() -> None:
    result = HANDLERS["Read"](_ctx(), {"path": "no/such/file"})
    assert result == {"error": "not_found", "path": "no/such/file"}


def test_grep_returns_hits_count() -> None:
    result = HANDLERS["Grep"](_ctx(), {"pattern": "greet"})
    assert result["count"] >= 2


def test_glob_returns_paths() -> None:
    result = HANDLERS["Glob"](_ctx(), {"pattern": "src/*.py"})
    assert result["paths"] == ["src/app.py", "src/utils.py"]


# -- Write semantics -------------------------------------------------------- #


def test_write_to_new_file_succeeds() -> None:
    ctx = _ctx()
    result = HANDLERS["Write"](ctx, {"path": "new.txt", "content": "hi"})
    assert "error" not in result
    assert ctx.fs.read("new.txt") == "hi"


def test_write_to_existing_file_without_ack_rejected() -> None:
    ctx = _ctx()
    result = HANDLERS["Write"](ctx, {"path": "src/utils.py", "content": "GONE"})
    assert result["error"] == "write_would_truncate"
    # The original file is untouched.
    assert "greet" in (ctx.fs.read("src/utils.py") or "")


def test_write_to_existing_file_with_ack_succeeds() -> None:
    ctx = _ctx()
    result = HANDLERS["Write"](
        ctx,
        {"path": "src/utils.py", "content": "GONE", "acknowledge_replace": True},
    )
    assert "error" not in result
    assert ctx.fs.read("src/utils.py") == "GONE"


# -- Edit semantics --------------------------------------------------------- #


def test_edit_targeted_substitution() -> None:
    ctx = _ctx()
    result = HANDLERS["Edit"](
        ctx,
        {"path": "src/utils.py", "old_str": "hello", "new_str": "hi"},
    )
    assert result == {"path": "src/utils.py", "applied": True}
    assert "hi" in (ctx.fs.read("src/utils.py") or "")
    # Untouched bytes are still there.
    assert "def greet" in (ctx.fs.read("src/utils.py") or "")


def test_edit_old_str_not_found() -> None:
    result = HANDLERS["Edit"](_ctx(), {"path": "src/utils.py", "old_str": "NOPE", "new_str": "x"})
    assert result["error"] == "old_string_not_found"


# -- Bash discipline (the scenario-4 set piece) ----------------------------- #


def test_bash_cat_is_rejected_as_wrong_tool() -> None:
    result = HANDLERS["Bash"](_ctx(), {"command": "cat config.json"})
    assert result["error"] == "wrong_tool"
    assert result["suggest"] == "Read"


def test_bash_grep_is_rejected_as_wrong_tool() -> None:
    result = HANDLERS["Bash"](_ctx(), {"command": "grep greet src/"})
    assert result["error"] == "wrong_tool"
    assert result["suggest"] == "Grep"


def test_bash_find_is_rejected_as_wrong_tool() -> None:
    result = HANDLERS["Bash"](_ctx(), {"command": "find . -name '*.py'"})
    assert result["error"] == "wrong_tool"
    assert result["suggest"] == "Glob"


def test_bash_allowed_command_runs() -> None:
    result = HANDLERS["Bash"](_ctx(), {"command": "pytest -x"})
    assert "error" not in result
    assert result["exit_code"] == 0


def test_bash_off_whitelist_rejected() -> None:
    result = HANDLERS["Bash"](_ctx(), {"command": "rm -rf /"})
    assert result["error"] == "command_not_allowed"
