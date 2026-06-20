#!/usr/bin/env bash
#
# publish.sh - build and publish `githelp` to PyPI.
#
# Usage:
#   ./publish.sh            Build and upload to PyPI (production).
#   ./publish.sh --test     Build and upload to TestPyPI.
#   ./publish.sh --check    Build and validate only (no upload).
#
# Auth: set TWINE_USERNAME=__token__ and TWINE_PASSWORD=<pypi-token>,
#       or let twine prompt you interactively.
#
set -euo pipefail

# Always run from the directory this script lives in.
cd "$(dirname "$0")"

TARGET="pypi"
for arg in "$@"; do
  case "$arg" in
    --test)  TARGET="testpypi" ;;
    --check) TARGET="check" ;;
    -h|--help)
      sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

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

case "$TARGET" in
  check)
    echo ">> --check only: built and validated, not uploading."
    echo ">> Artifacts:"
    ls -1 dist
    ;;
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
