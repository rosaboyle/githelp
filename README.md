# githelp

A tiny git helper published as [`githelp`](https://pypi.org/project/githelp/). It
installs two commands: **`gg`** and **`ggi`**.

```
pip install githelp
```

- Repository: <https://github.com/rosaboyle/githelp>
- PyPI: <https://pypi.org/project/githelp/>

---

## `gg` — commit without quotes

Type your message straight after `gg`, no quotes:

```
gg fix the login bug and update the readme
```

That runs, in order:

```
git add .
git commit -m "fix the login bug and update the readme"
git push
```

It **warns you and asks "are you sure?"** before committing when:

- more than **100 files** are staged, or
- more than **100,000 changed lines** are staged.

If you decline, it aborts (your files stay staged). If neither threshold is
crossed, it just commits and pushes. If the current branch has no upstream, it
pushes with `--set-upstream origin <branch>` automatically.

```
gg --help     # usage
```

## `ggi` — add a .gitignore template

Templates are fetched **live** from
[`github/gitignore`](https://github.com/github/gitignore) through the GitHub API,
so they are always the current upstream versions (nothing is bundled or stale).

```
ggi            # interactive: type to fuzzy-search the full list, then pick one
ggi Python     # add a named template directly
ggi --help     # usage
```

The selected template is appended to your repository's `.gitignore` inside a
clearly marked block, so it is easy to find and is never added twice.

> Tip: set `GITHUB_TOKEN` (or `GH_TOKEN`) in your environment to avoid GitHub's
> unauthenticated API rate limit.

---

## Install from source / develop

```bash
git clone https://github.com/rosaboyle/githelp
cd githelp
pip install -e .
```

## Dependencies

Pinned to the latest releases:

| Package      | Version |
|--------------|---------|
| httpx        | 0.28.1  |
| questionary  | 2.1.1   |
| rich         | 15.0.0  |

Requires Python 3.9+.

---

## Publishing

A helper script is provided: [`publish.sh`](./publish.sh).

```bash
./publish.sh            # build + upload to PyPI
./publish.sh --test     # upload to TestPyPI instead
./publish.sh --check    # build only, validate with twine, do not upload
```

Manual equivalent:

```bash
python -m pip install --upgrade build twine
python -m build
twine check dist/*
twine upload dist/*
```

Authenticate to PyPI with an API token: create one at
<https://pypi.org/manage/account/token/> and either set `TWINE_USERNAME=__token__`
and `TWINE_PASSWORD=<your-token>`, or let twine prompt you.

## License

MIT — see [LICENSE](./LICENSE).
