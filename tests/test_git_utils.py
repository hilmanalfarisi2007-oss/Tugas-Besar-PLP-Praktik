import subprocess
from pathlib import Path

import pytest

from src.plgate.git_utils import (
    FileChange,
    GitError,
    changed_python_files,
    collect_changes,
    read_file_at,
    resolve_ref,
)


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "Tester")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    return tmp_path


def _commit(repo: Path, files: dict[str, str | None]) -> str:
    """Write files (None deletes the file), commit, and return the hash."""
    for name, content in files.items():
        path = repo / name
        if content is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c")
    return _git(repo, "rev-parse", "HEAD")


def test_resolve_ref_returns_commit_hash(repo: Path) -> None:
    commit = _commit(repo, {"a.py": "x = 1\n"})

    assert resolve_ref(str(repo), commit) == commit
    assert resolve_ref(str(repo), "HEAD") == commit


def test_resolve_ref_unknown_raises(repo: Path) -> None:
    _commit(repo, {"a.py": "x = 1\n"})

    with pytest.raises(GitError, match="does-not-exist"):
        resolve_ref(str(repo), "does-not-exist")


def test_read_file_at_returns_bytes_or_none(repo: Path) -> None:
    base = _commit(repo, {"a.py": "x = 1\n"})
    _commit(repo, {"a.py": "x = 2\n"})

    assert read_file_at(str(repo), base, "a.py") == b"x = 1\n"
    assert read_file_at(str(repo), base, "missing.py") is None


def test_changed_python_files_ignores_non_python(repo: Path) -> None:
    base = _commit(repo, {"a.py": "x = 1\n", "notes.txt": "hi\n"})
    head = _commit(repo, {"a.py": "x = 2\n", "b.py": "y = 1\n", "notes.txt": "yo\n"})

    assert changed_python_files(str(repo), base, head) == [("M", "a.py"), ("A", "b.py")]


def test_collect_changes_added_modified_deleted(repo: Path) -> None:
    base = _commit(repo, {"a.py": "x = 1\n", "old.py": "z = 1\n"})
    head = _commit(repo, {"a.py": "x = 2\n", "new.py": "y = 1\n", "old.py": None})

    changes = collect_changes(str(repo), base, head)

    assert changes == [
        FileChange("a.py", "M", b"x = 1\n", b"x = 2\n"),
        FileChange("new.py", "A", None, b"y = 1\n"),
        FileChange("old.py", "D", b"z = 1\n", None),
    ]


def test_collect_changes_unknown_ref_raises(repo: Path) -> None:
    head = _commit(repo, {"a.py": "x = 1\n"})

    with pytest.raises(GitError):
        collect_changes(str(repo), "nope", head)


def test_collect_changes_not_a_git_repo(tmp_path: Path) -> None:
    with pytest.raises(GitError):
        collect_changes(str(tmp_path), "a", "b")


def test_collect_changes_compares_head_with_merge_base(repo: Path) -> None:
    base = _commit(repo, {"a.py": "base = 1\n"})
    main_branch = _git(repo, "branch", "--show-current")
    _git(repo, "branch", "main-start")

    _git(repo, "switch", "-q", "-c", "feature")
    head = _commit(repo, {"a.py": "feature = 1\n"})

    _git(repo, "switch", "-q", main_branch)
    main_head = _commit(repo, {"a.py": "base = 1\nmain = 1\n"})
    _git(repo, "switch", "-q", "feature")

    changes = collect_changes(str(repo), main_head, head)

    assert changes == [FileChange("a.py", "M", b"base = 1\n", b"feature = 1\n")]