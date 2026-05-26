from filesystem import VirtualFS


def test_seeded_has_known_files() -> None:
    fs = VirtualFS.seeded()
    assert fs.exists("src/app.py")
    assert fs.exists("config.json")
    assert "greet" in (fs.read("src/utils.py") or "")


def test_edit_unique_match() -> None:
    fs = VirtualFS.seeded()
    ok, reason = fs.edit("src/utils.py", "hello, {name}", "hi, {name}")
    assert ok and reason == "ok"
    assert "hi, {name}" in (fs.read("src/utils.py") or "")


def test_edit_zero_matches_returns_not_found() -> None:
    fs = VirtualFS.seeded()
    ok, reason = fs.edit("src/utils.py", "NOT THERE", "x")
    assert not ok
    assert reason == "old_string_not_found"


def test_edit_ambiguous_match_rejected() -> None:
    fs = VirtualFS()
    fs.write("a.txt", "x\nx\n")
    ok, reason = fs.edit("a.txt", "x", "y")
    assert not ok
    assert reason == "old_string_ambiguous"


def test_glob_matches_pattern() -> None:
    fs = VirtualFS.seeded()
    assert fs.glob("src/*.py") == ["src/app.py", "src/utils.py"]


def test_grep_returns_hits_with_lineno() -> None:
    fs = VirtualFS.seeded()
    hits = fs.grep(r"greet")
    assert any(h["path"] == "src/utils.py" and h["line"] == 1 for h in hits)
    assert any(h["path"] == "src/app.py" for h in hits)


def test_grep_with_path_glob_scopes() -> None:
    fs = VirtualFS.seeded()
    hits = fs.grep(r"greet", path_glob="src/utils.py")
    assert all(h["path"] == "src/utils.py" for h in hits)
