#!/usr/bin/env bash
# Shared preflight for the board DTB and Image. Never clean a developer's tree.
set -euo pipefail
kernel=${1:?Hardkernel checkout required}
pin=3d9a2eac47af7496d54715c33045d89e9a27213b
[[ $(git -C "$kernel" rev-parse --show-toplevel) == "$kernel" &&
   $(git -C "$kernel" rev-parse HEAD) == "$pin" ]] || { echo 'Unexpected kernel tree or revision' >&2; exit 1; }
changes=$(git -C "$kernel" status --porcelain --untracked-files=normal)
[[ -z $changes ]] || { echo 'Kernel tree has local changes; use a separate clean checkout' >&2; exit 1; }
echo "Kernel commit: $pin"
