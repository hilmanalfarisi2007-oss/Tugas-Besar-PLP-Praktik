"""Read Python sources of a base and a head commit from git."""

import subprocess
from dataclasses import dataclass


class GitError(Exception):
    """Raised when a git command fails, e.g. an unknown commit."""


@dataclass(frozen=True)
class FileChange:
    """A .py file that differs between base and head.

    status is "A" (added), "M" (modified) or "D" (deleted).
    base_source is None when the file does not exist at base.
    head_source is None when the file does not exist at head.
    """

    path: str
    status: str
    base_source: bytes | None
    head_source: bytes | None


def _run(repo: str, *args: str) -> bytes:
    """Run git in repo and return stdout bytes, raising GitError on failure."""
    try:
        result = subprocess.run(
            ["git", "-C", repo, *args], capture_output=True, check=False
        )
    except FileNotFoundError as exc:
        raise GitError("git executable not found") from exc
    if result.returncode != 0:
        message = result.stderr.decode(errors="replace").strip()
        raise GitError(message or f"git {' '.join(args)} failed")
    return result.stdout


def resolve_ref(repo: str, ref: str) -> str:
    """Return the commit hash for ref, or raise GitError."""
    try:
        out = _run(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    except GitError as exc:
        raise GitError(f"Unknown commit or ref: {ref}") from exc
    return out.decode().strip()


def changed_python_files(repo: str, base: str, head: str) -> list[tuple[str, str]]:
    """Return (status, path) for .py files that differ between base and head.

    Renames are reported as a deletion plus an addition.
    """
    out = _run(
        repo, "diff", "--name-status", "--no-renames", "-z", base, head, "--", "*.py"
    )
    parts = out.decode().split("\0")
    changes: list[tuple[str, str]] = []
    for i in range(0, len(parts) - 1, 2):
        status, path = parts[i], parts[i + 1]
        if path.endswith(".py"):
            changes.append((status[0], path))
    return sorted(changes, key=lambda change: change[1])


def read_file_at(repo: str, ref: str, path: str) -> bytes | None:
    """Return file bytes at ref, or None if the file does not exist there."""
    try:
        return _run(repo, "show", f"{ref}:{path}")
    except GitError:
        return None


def collect_changes(repo: str, base: str, head: str) -> list[FileChange]:
    """Return every changed .py file with its source at base and at head."""
    base_sha = resolve_ref(repo, base)
    head_sha = resolve_ref(repo, head)
    merge_base = _run(repo, "merge-base", base_sha, head_sha).decode().strip()
    resolve_ref(repo, merge_base)
    return [
        FileChange(
            path=path,
            status=status,
            base_source=read_file_at(repo, merge_base, path),
            head_source=read_file_at(repo, head_sha, path),
        )
        for status, path in changed_python_files(repo, merge_base, head_sha)
    ]