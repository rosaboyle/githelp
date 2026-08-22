"""Command-line entry points for `gg` and `ggi`."""

from __future__ import annotations

import os
import shutil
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
# ggc : clone a repo, then re-home it under your own GitHub account/org
# --------------------------------------------------------------------------- #

GGC_USAGE = """\
[bold]ggc[/bold] - clone a repo and re-home it under your own GitHub account/org.

[bold]Usage:[/bold]
  ggc <github-url> <owner/repo>     # create under an org (or user) you name
  ggc <github-url> <repo>           # create under your own GitHub account

[bold]Options:[/bold]
  --public     create the new repo as public (default: private)
  --private    create the new repo as private

[bold]Example:[/bold]
  ggc https://github.com/someone/cool-lib leanmcp/cool-lib
  ggc https://github.com/someone/cool-lib my-fork

Does, in one shot:
  git clone <github-url> <repo>
  git remote remove origin
  (if .github/workflows exists: drop it, re-home as one fresh commit)
  gh repo create <owner/repo> --private (or --public)
  git remote add origin https://github.com/<owner>/<repo>.git   (https, not ssh)
  git push --set-upstream origin <branch>\
"""


def _strip_workflows(repo: str) -> None:
    """Drop .github/workflows by re-homing the clone as a single fresh commit.

    GitHub blocks pushing any commit that adds or changes a workflow file unless
    the gh token has the `workflow` scope. To get a repo with no workflows and
    no need for that scope, no pushed commit may contain a workflow file - so
    when the clone has a .github/workflows folder we delete it and flatten the
    history into one fresh commit (no workflows, no history) before pushing.
    """
    workflows = os.path.join(repo, ".github", "workflows")
    if not os.path.isdir(workflows):
        return

    console.print(
        "Found [bold].github/workflows[/bold] - re-homing as a single commit "
        "without it (no workflows, no history)."
    )
    shutil.rmtree(workflows)

    branch = (
        gitutil.run_git(["-C", repo, "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
        or "main"
    )
    gitutil.run_git(["-C", repo, "checkout", "--orphan", "_ggc_clean"])
    gitutil.run_git(["-C", repo, "add", "-A"])
    gitutil.run_git(["-C", repo, "commit", "-m", "Initial import (workflows removed)"])
    gitutil.run_git(["-C", repo, "branch", "-M", branch])


def ggc_main() -> None:
    sys.exit(_ggc(sys.argv[1:]))


def _ggc(args: list[str]) -> int:
    visibility = "--private"
    positional: list[str] = []
    for arg in args:
        if arg in ("-h", "--help"):
            console.print(GGC_USAGE)
            return 0
        if arg in ("--public", "--private"):
            visibility = arg
        elif arg.startswith("-"):
            err.print(f"[red]Unknown option {arg!r}.[/red]")
            return 1
        else:
            positional.append(arg)

    if len(positional) != 2:
        console.print(GGC_USAGE)
        return 1

    url, target = positional

    if "/" in target:
        owner, repo = target.split("/", 1)
    else:
        owner, repo = "", target
    repo = repo.removesuffix(".git")
    if not repo:
        err.print("[red]A repository name is required.[/red]")
        return 1

    if os.path.exists(repo):
        err.print(
            f"[red]'{repo}' already exists in the current directory.[/red] "
            "Move or remove it first."
        )
        return 1

    try:
        if not owner:
            owner = gitutil.gh_current_user()
        slug = f"{owner}/{repo}"

        console.print(f"Cloning [bold]{url}[/bold] into [bold]{repo}[/bold] ...")
        gitutil.run_git(["clone", url, repo])

        gitutil.run_git(["-C", repo, "remote", "remove", "origin"], check=False)

        _strip_workflows(repo)

        console.print(
            f"Creating [bold]{slug}[/bold] on GitHub "
            f"({visibility.lstrip('-')}) ..."
        )
        gitutil.run_gh(["repo", "create", slug, visibility])

        remote_url = f"https://github.com/{slug}.git"
        gitutil.run_git(["-C", repo, "remote", "add", "origin", remote_url])
        console.print(f"[green]Set origin to[/green] {remote_url}")

        branch = gitutil.run_git(
            ["-C", repo, "rev-parse", "--abbrev-ref", "HEAD"]
        ).stdout.strip()
        gitutil.run_git(["-C", repo, "push", "--set-upstream", "origin", branch])
        console.print(f"[green]Pushed[/green] {branch} -> {slug}")

        console.print(f"\n[green]Done.[/green] cd into [bold]{repo}[/bold] to start working.")
        return 0

    except GitError as exc:
        err.print(f"[red]{exc}[/red]")
        return 1


# --------------------------------------------------------------------------- #
# ggcr : create a GitHub repo for this folder, wire up origin, and push
# --------------------------------------------------------------------------- #

GGCR_USAGE = """\
[bold]ggcr[/bold] - create a GitHub repo for this folder, set origin, and push.

[bold]Usage:[/bold]
  ggcr                    # repo named after this folder, under your own account
  ggcr <repo>             # name it yourself, under your own account
  ggcr <owner/repo>       # create it under an org (or another user)

[bold]Options:[/bold]
  --public     create the new repo as public
  --private    create the new repo as private (default)

[bold]Example:[/bold]
  ggcr
  ggcr my-new-thing --public
  ggcr leanmcp/my-new-thing

Does, in one shot:
  git init                                      (only if this is not a repo yet)
  git add . && git commit -m "Initial commit"   (only if there are no commits)
  gh repo create <owner/repo> --private (or --public)
  git remote add origin https://github.com/<owner>/<repo>.git   (https, not ssh)
  git push --set-upstream origin <branch>\
"""


def ggcr_main() -> None:
    sys.exit(_ggcr(sys.argv[1:]))


def _ggcr(args: list[str]) -> int:
    visibility = "--private"
    positional: list[str] = []
    for arg in args:
        if arg in ("-h", "--help"):
            console.print(GGCR_USAGE)
            return 0
        if arg in ("--public", "--private"):
            visibility = arg
        elif arg.startswith("-"):
            err.print(f"[red]Unknown option {arg!r}.[/red]")
            return 1
        else:
            positional.append(arg)

    if len(positional) > 1:
        console.print(GGCR_USAGE)
        return 1

    try:
        if not gitutil.is_inside_repo():
            console.print("Not a git repository yet - running [bold]git init[/bold].")
            gitutil.run_git(["init"])

        root = gitutil.repo_root() or os.getcwd()

        target = positional[0] if positional else os.path.basename(root)
        if "/" in target:
            owner, repo = target.split("/", 1)
        else:
            owner, repo = "", target
        repo = repo.removesuffix(".git")
        if not repo:
            err.print("[red]A repository name is required.[/red]")
            return 1

        existing = gitutil.remote_url("origin")
        if existing and not _confirm(
            f"origin is already set to {existing}. Replace it with the new repo?"
        ):
            console.print("[yellow]Aborted.[/yellow]")
            return 1

        if not gitutil.has_commits():
            console.print("No commits yet - staging everything and committing.")
            gitutil.run_git(["-C", root, "add", "."])
            if gitutil.staged_stats().files == 0:
                err.print(
                    "[red]Nothing to commit - the folder is empty "
                    "(or everything is ignored).[/red]"
                )
                return 1
            gitutil.run_git(["-C", root, "commit", "-m", "Initial commit"])
            console.print("[green]Created the initial commit.[/green]")

        if not owner:
            owner = gitutil.gh_current_user()
        slug = f"{owner}/{repo}"

        console.print(
            f"Creating [bold]{slug}[/bold] on GitHub ({visibility.lstrip('-')}) ..."
        )
        gitutil.run_gh(["repo", "create", slug, visibility])

        remote = f"https://github.com/{slug}.git"
        if existing:
            gitutil.run_git(["-C", root, "remote", "remove", "origin"])
        gitutil.run_git(["-C", root, "remote", "add", "origin", remote])
        console.print(f"[green]Set origin to[/green] {remote}")

        branch = gitutil.current_branch() or "main"
        gitutil.run_git(["-C", root, "push", "--set-upstream", "origin", branch])
        console.print(
            f"[green]Pushed[/green] {branch} -> https://github.com/{slug}"
        )
        return 0

    except GitError as exc:
        err.print(f"[red]{exc}[/red]")
        return 1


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
