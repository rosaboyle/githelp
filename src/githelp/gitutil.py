"""Thin wrappers around the `git` command-line."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass


class GitError(RuntimeError):
    """Raised when a git command fails or git is unavailable."""


def run_git(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    """Run a git command, capturing stdout/stderr as text."""
    try:
        proc = subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:  # git not installed
        raise GitError("git is not installed or not on your PATH.") from exc

    if check and proc.returncode != 0:
        message = (proc.stderr or proc.stdout or "").strip()
        raise GitError(message or f"git {' '.join(args)} failed.")
    return proc


def is_inside_repo() -> bool:
    proc = run_git(["rev-parse", "--is-inside-work-tree"], check=False)
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def repo_root() -> str | None:
    proc = run_git(["rev-parse", "--show-toplevel"], check=False)
    if proc.returncode == 0:
        return proc.stdout.strip()
    return None


def current_branch() -> str | None:
    proc = run_git(["rev-parse", "--abbrev-ref", "HEAD"], check=False)
    if proc.returncode == 0:
        branch = proc.stdout.strip()
        return branch if branch and branch != "HEAD" else None
    return None


@dataclass
class StagedStats:
    files: int
    lines: int  # added + removed across all staged files


def staged_stats() -> StagedStats:
    """Summarise what is currently staged using `git diff --cached --numstat`."""
    proc = run_git(["diff", "--cached", "--numstat"])
    files = 0
    lines = 0
    for raw in proc.stdout.splitlines():
        parts = raw.split("\t")
        if len(parts) < 3:
            continue
        added, removed = parts[0], parts[1]
        files += 1
        if added.isdigit():
            lines += int(added)
        if removed.isdigit():
            lines += int(removed)
    return StagedStats(files=files, lines=lines)
