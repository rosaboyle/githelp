#!/usr/bin/env bash
#
# publish.sh - bump the version, build, and publish `githelp` to PyPI.
#
# By default it bumps the PATCH version, builds, and uploads to real PyPI.
# The bump keeps these two files in sync:
#   - pyproject.toml         (version = "X.Y.Z")
#   - src/githelp/__init__.py (__version__ = "X.Y.Z")
#
# Usage:
#   ./publish.sh            Bump patch, build, upload to PyPI  (default).
#   ./publish.sh minor      Bump minor, build, upload to PyPI.
#   ./publish.sh major      Bump major, build, upload to PyPI.
#   ./publish.sh 0.4.2      Set an exact version, build, upload to PyPI.
#   ./publish.sh --test     Bump patch, build, upload to TestPyPI.
#   ./publish.sh --check    Build and validate ONLY (no bump, no upload).
#
# Auth: set TWINE_USERNAME=__token__ and TWINE_PASSWORD=<pypi-token>,
#       or let twine prompt you interactively.
#
set -euo pipefail

# Always run from the directory this script lives in.
cd "$(dirname "$0")"

INIT="src/githelp/__init__.py"
PYPROJECT="pyproject.toml"

TARGET="pypi"
UPLOAD=1
DO_BUMP=1
BUMP="patch"   # default bump level

for arg in "$@"; do
  case "$arg" in
    --test)               TARGET="testpypi" ;;
    --check)              UPLOAD=0; DO_BUMP=0 ;;
    major|minor|patch)    BUMP="$arg" ;;
    [0-9]*.[0-9]*.[0-9]*) BUMP="$arg" ;;
    -h|--help)
      sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

if [[ "$DO_BUMP" -eq 1 ]]; then
  CURRENT="$(grep -E '^__version__' "$INIT" | sed -E 's/.*"([^"]+)".*/\1/')"
  if [[ -z "$CURRENT" ]]; then
    echo "ERROR: could not find __version__ in $INIT" >&2
    exit 1
  fi

  if [[ "$BUMP" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    NEW="$BUMP"   # explicit X.Y.Z
  else
    IFS='.' read -r MAJOR MINOR PATCH <<< "$CURRENT"
    case "$BUMP" in
      major) MAJOR=$((MAJOR + 1)); MINOR=0; PATCH=0 ;;
      minor) MINOR=$((MINOR + 1)); PATCH=0 ;;
      patch) PATCH=$((PATCH + 1)) ;;
    esac
    NEW="${MAJOR}.${MINOR}.${PATCH}"
  fi

  if [[ "$NEW" == "$CURRENT" ]]; then
    echo "ERROR: new version equals current version ($CURRENT)" >&2
    exit 3
  fi

  # Update both files in place (BSD/macOS sed needs the '' after -i).
  sed -i '' -E "s/^__version__ = \"[^\"]+\"/__version__ = \"$NEW\"/" "$INIT"
  sed -i '' -E "s/^version = \"[^\"]+\"/version = \"$NEW\"/" "$PYPROJECT"
  echo ">> Bumped version: $CURRENT -> $NEW"
fi

# Pick a python launcher.
PY="python3"
command -v "$PY" >/dev/null 2>&1 || PY="python"

echo ">> Installing/upgrading build tooling..."
"$PY" -m pip install --upgrade build twine >/dev/null

echo ">> Cleaning old build artifacts..."
rm -rf dist build ./*.egg-info src/*.egg-info

echo ">> Building sdist and wheel..."
"$PY" -m build

echo ">> Validating artifacts with twine..."
"$PY" -m twine check dist/*

if [[ "$UPLOAD" -eq 0 ]]; then
  echo ">> --check only: built and validated, not uploading."
  echo ">> Artifacts:"
  ls -1 dist
  exit 0
fi

case "$TARGET" in
  testpypi)
    echo ">> Uploading to TestPyPI..."
    "$PY" -m twine upload --repository testpypi dist/*
    echo ">> Done. Try: pip install -i https://test.pypi.org/simple/ githelp"
    ;;
  pypi)
    echo ">> Uploading to PyPI..."
    "$PY" -m twine upload dist/*
    echo ">> Done. Try: pip install githelp"
    ;;
esac
