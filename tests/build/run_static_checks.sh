#!/usr/bin/env bash
# Static checks run before every commit / in CI. Read-only; no device needed.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT" || exit 1
rc=0
step() { echo "== $*"; }

step "bash syntax"
while IFS= read -r -d '' f; do
  bash -n "$f" || { echo "FAIL syntax: $f"; rc=1; }
done < <(find scripts tests -name '*.sh' -print0)

step "shellcheck (if installed)"
if command -v shellcheck >/dev/null 2>&1; then
  find scripts tests -name '*.sh' -print0 | xargs -0 shellcheck -S error || rc=1
else echo "shellcheck not installed: skipped"; fi

step "repository map"
python3 -B scripts/docs/check_repository_map.py || rc=1

step "markdown links"
python3 -B scripts/docs/check_markdown_links.py || rc=1

step "read-only audit"
bash tests/security/test_readonly_scripts.sh || rc=1

step "secret / private key scan"
if git ls-files -z 2>/dev/null | xargs -0 grep -lE -- '-----BEGIN ([A-Z]+ )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}|AKIA[0-9A-Z]{16}' 2>/dev/null | grep -v '^tests/build/run_static_checks.sh$'; then
  echo "FAIL: possible secret committed"; rc=1
else echo "no secrets found"; fi

step "no binary images tracked"
if git ls-files 2>/dev/null | grep -E '\.(img|bin|elf|apk|zip|tar\.gz)$'; then echo "FAIL: binary artefacts tracked"; rc=1; else echo "ok"; fi

[ $rc -eq 0 ] && echo "STATIC CHECKS: PASS" || echo "STATIC CHECKS: FAIL"
exit $rc
