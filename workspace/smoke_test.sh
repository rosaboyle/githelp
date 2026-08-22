#!/usr/bin/env bash
# Smoke test for githelp in a throwaway git repo.
# Run this yourself:  bash githelp/workspace/smoke_test.sh
set -euo pipefail

# 1) Create an isolated, disposable repo in a temp dir.
TMP="$(mktemp -d)"
echo "Using temp repo: $TMP"
cd "$TMP"
git init -q
git config user.email "test@example.com"
git config user.name "gg test"

# 2) ggi: add the Python .gitignore template (non-interactive form).
echo "--- ggi Python ---"
ggi Python
echo "--- .gitignore now contains: ---"
head -n 5 .gitignore || true

# 3) gg: small commit (should NOT warn). No remote, so push will fail loudly
#    at the end - that is expected for this local-only test.
echo "--- gg (small commit) ---"
echo "hello" > hello.txt
gg add hello world this is a no quotes commit || true

# 4) ggcr: only check the usage text - the real thing creates a GitHub repo,
#    so it is not something a smoke test should do on its own.
echo "--- ggcr --help ---"
ggcr --help

echo
echo "Done. Inspect with:  cd $TMP && git log --oneline && cat .gitignore"
echo "(The push step is expected to fail here because there is no remote.)"
