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

# This repository ships to every unit, not one household. A captured serial or a
# private LAN address ties a record to one owner's hardware and network, which is
# why they are placeholders here. Documentation examples belong in the reserved
# ranges (RFC 5737: 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24), never a real
# private address.
step "no unit identifiers or private addresses"
# `tests/` is excluded from the address half: test fixtures deliberately contain
# sample identifiers in order to prove that redaction works, and flagging them
# would only push the fixtures elsewhere. Documentation and shipped content are
# what must never carry a real one.
#
# The forms covered are the ones a value actually gets pasted in as: the kernel
# parameter, a `getprop`-style `ro.serialno` line, a `serialno` table row, and a
# `fastboot -s` / `adb -s` argument. A serial quoted bare inside prose is not
# matched, because a pattern loose enough to find it would also match model names
# such as a `X88PRO20`-style token. That residual gap is accepted and recorded in
# BUILD_HISTORY.md rather than papered over with a noisy rule.
hits=$(git ls-files -z 2>/dev/null | xargs -0 grep -nE -- \
  'androidboot\.serialno=[A-Za-z0-9]{6,}|ro\.serialno[^A-Za-z0-9]{1,12}[A-Z]*[0-9][A-Z0-9]{4,}|serialno[^|]{0,20}\|[^|]*`[A-Z]*[0-9][A-Z0-9]{4,}`|(fastboot|adb)[^|]{0,12}-s[[:space:]]+["@]?[A-Z]*[0-9][A-Z0-9]{4,}|\b(10\.[0-9]{1,3}|192\.168|172\.(1[6-9]|2[0-9]|3[01]))\.[0-9]{1,3}\.[0-9]{1,3}\b' \
  2>/dev/null | grep -vE '^(tests/build/run_static_checks\.sh|tests/security/.*):' \
  | grep -vE '^tests/.*:\s*[0-9]+:\s*(secret|sample|[a-z_]+ *=)' || true)
if [ -n "$hits" ]; then
  echo "FAIL: unit identifier or private address in a tracked file"
  echo "$hits" | head -10
  rc=1
else echo "no unit identifiers or private addresses"; fi

step "no binary images tracked"
if git ls-files 2>/dev/null | grep -E '\.(img|bin|elf|apk|zip|tar\.gz)$'; then echo "FAIL: binary artefacts tracked"; rc=1; else echo "ok"; fi

[ $rc -eq 0 ] && echo "STATIC CHECKS: PASS" || echo "STATIC CHECKS: FAIL"
exit $rc
