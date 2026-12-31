#!/bin/sh
# Run the static checks against a COMMIT, not against the working tree.
#
# Why this exists: on 2026-12-31 a commit (555bd1a) added a new kernel patch but only the
# working tree got the matching repository-map row. The local check passed because it read
# the working tree; CI read the commit and failed. Twice in one session a subset of the
# intended changes was committed, and a working-tree check cannot detect that by
# construction.
#
# This checks out the commit into a temporary git worktree, runs the same script CI runs,
# and removes the worktree afterwards. Use it before pushing, or when a CI failure is
# reported for a commit whose local checks pass.
#
# Usage: check-commit.sh [REV]      (default: HEAD)
# Exit: 0 checks pass on that commit, 1 they fail, 2 cannot create the worktree.
set -u
REV=${1:-HEAD}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
BASE=$(mktemp -d)
WT="$BASE/check"

cleanup() {
    git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
    rm -rf "$BASE"
}
trap cleanup 0

if ! git -C "$ROOT" worktree add --detach "$WT" "$REV" >/dev/null 2>&1; then
    echo "FAIL: cannot create a worktree for '$REV'" >&2
    exit 2
fi

echo "checking commit $(git -C "$ROOT" rev-parse --short "$REV") in a clean worktree"
rc=0
( cd "$WT" && bash tests/build/run_static_checks.sh ) || rc=$?

if [ "$rc" -eq 0 ]; then
    echo "COMMIT CHECK: PASS"
else
    echo "COMMIT CHECK: FAIL - the commit does not pass its own checks" >&2
fi
exit "$rc"
