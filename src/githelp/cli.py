"""Command-line entry points for `gg` and `ggi`."""

from __future__ import annotations

import os
import sys

import questionary
from rich.console import Console

from . import gitignore, gitutil
from .gitutil import GitError

console = Console()
err = Console(stderr=True)

FILE_WARN = 100  # warn when staging more than this many files
LINE_WARN = 100_000  # warn when staging more than this many changed lines


# --------------------------------------------------------------------------- #
# gg : add . + commit (no quotes needed) + push
# --------------------------------------------------------------------------- #

GG_USAGE = """\
[bold]gg[/bold] - stage everything, commit, and push in one shot.

[bold]Usage:[/bold]
  gg <your commit message with no quotes>

[bold]Example:[/bold]
  gg fix the login bug and update readme

Runs: git add .  ->  git commit -m "<your message>"  ->  git push
Warns before committing if more than %d files or %s changed lines are staged.\
""" % (FILE_WARN, f"{LINE_WARN:,}")


def gg_main() -> None:
    sys.exit(_gg(sys.argv[1:]))


def _gg(args: list[str]) -> int:
    if not args or args[0] in ("-h", "--help"):
        console.print(GG_USAGE)
        return 0 if args else 1

    message = " ".join(args).strip()
    if not message:
        err.print("[red]A commit message is required.[/red]")
        return 1

    try:
        if not gitutil.is_inside_repo():
            err.print("[red]Not inside a git repository.[/red]")
            return 1

        gitutil.run_git(["add", "."])
        stats = gitutil.staged_stats()

        if stats.files == 0:
            console.print("[yellow]Nothing to commit - working tree is clean.[/yellow]")
            return 0

        console.print(
            f"Staged [bold]{stats.files}[/bold] file(s), "
            f"[bold]{stats.lines:,}[/bold] changed line(s)."
        )

        if stats.files > FILE_WARN and not _confirm(
            f"That is more than {FILE_WARN} files. Are you sure you want to commit?"
        ):
            console.print("[yellow]Aborted. (Files are still staged.)[/yellow]")
            return 1

        if stats.lines > LINE_WARN and not _confirm(
            f"That is more than {LINE_WARN:,} changed lines. Are you sure?"
        ):
            console.print("[yellow]Aborted. (Files are still staged.)[/yellow]")
            return 1

        gitutil.run_git(["commit", "-m", message])
        console.print(f'[green]Committed:[/green] "{message}"')

        _push()
        return 0

    except GitError as exc:
        err.print(f"[red]{exc}[/red]")
        return 1


def _push() -> None:
    """Push the current branch, setting upstream automatically if needed."""
    proc = gitutil.run_git(["push"], check=False)
    if proc.returncode == 0:
        console.print("[green]Pushed.[/green]")
        return

    stderr = (proc.stderr or "").lower()
    branch = gitutil.current_branch()
    if "no upstream" in stderr and branch:
        console.print("[yellow]No upstream set - pushing with --set-upstream origin.[/yellow]")
        up = gitutil.run_git(["push", "--set-upstream", "origin", branch], check=False)
        if up.returncode == 0:
            console.print("[green]Pushed.[/green]")
            return
        raise GitError((up.stderr or up.stdout or "git push failed.").strip())

    raise GitError((proc.stderr or proc.stdout or "git push failed.").strip())


# --------------------------------------------------------------------------- #
# ggi : add a .gitignore template from github/gitignore
# --------------------------------------------------------------------------- #

GGI_USAGE = """\
[bold]ggi[/bold] - add a .gitignore template (live from github/gitignore).

[bold]Usage:[/bold]
  ggi              # interactive: pick a template by typing/searching
  ggi Python       # add a named template directly

Appends the chosen template to your repository's .gitignore.\
"""


def ggi_main() -> None:
    sys.exit(_ggi(sys.argv[1:]))


def _ggi(args: list[str]) -> int:
    if args and args[0] in ("-h", "--help"):
        console.print(GGI_USAGE)
        return 0

    try:
        available = gitignore.list_templates()
    except gitignore.GitignoreError as exc:
        err.print(f"[red]{exc}[/red]")
        return 1

    if args:
        chosen = gitignore.resolve_name(args[0], available)
        if chosen is None:
            err.print(
                f"[red]Unknown template {args[0]!r}.[/red] "
                "Run [bold]ggi[/bold] with no arguments to browse the list."
            )
            return 1
    else:
        chosen = questionary.autocomplete(
            "Which .gitignore template do you want to add?",
            choices=available,
            match_middle=True,
            ignore_case=True,
        ).ask()
        if not chosen:
            console.print("[yellow]Cancelled.[/yellow]")
            return 1
        chosen = gitignore.resolve_name(chosen, available)
        if chosen is None:
            err.print("[red]That is not a valid template name.[/red]")
            return 1

    try:
        name, source = gitignore.fetch_template(chosen)
    except gitignore.GitignoreError as exc:
        err.print(f"[red]{exc}[/red]")
        return 1

    target = os.path.join(gitutil.repo_root() or os.getcwd(), ".gitignore")
    marker = f"# >>> {name}.gitignore (added by gg) >>>"

    existing = ""
    if os.path.exists(target):
        with open(target, "r", encoding="utf-8") as fh:
            existing = fh.read()

    if marker in existing:
        console.print(
            f"[yellow]{name} is already present in {target} - nothing to do.[/yellow]"
        )
        return 0

    block = f"{marker}\n{source.rstrip()}\n# <<< {name}.gitignore <<<\n"
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    with open(target, "a", encoding="utf-8") as fh:
        if existing and not existing.endswith("\n\n"):
            fh.write(prefix + "\n")
        fh.write(block)

    console.print(f"[green]Added {name} template to[/green] {target}")
    return 0


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def _confirm(question: str) -> bool:
    answer = questionary.confirm(question, default=False).ask()
    return bool(answer)
