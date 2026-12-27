#!/usr/bin/env bash
# Run a verification command and report one machine-readable verdict.
#
# Why this exists: a long build prints many lines, and reading the markers
# without reading the verdict has twice caused a failing gate to be reported as
# passing. This wrapper makes that impossible. It runs the command, captures the
# complete output to a log, and then insists on exactly one pass token. A missing
# or repeated token, or any forbidden token, is a failure.
#
# Usage:
#   run-verdict.sh --pass TOKEN [--pass TOKEN ...] [--forbid TOKEN ...] \
#                  [--log FILE] [--timeout SEC] -- COMMAND [ARG ...]
#
# TOKENs are exact strings (fixed-string match), not regular expressions, so a
# token cannot pass by accident through pattern overlap.
#
# Output on success:  VERDICT PASS: <first pass token>
# Output on failure:  VERDICT FAIL: <reason>
# Exit: 0 pass, 1 fail, 2 usage error.
#
# The command's own output is kept in the log, never mixed into the verdict, so
# the verdict is the only thing a caller has to read.
#
# SCOPE: --forbid inspects only the command's own stdout and stderr. A command
# that writes its evidence to another file is outside this check, and --forbid
# gives no protection there. `smoke-qemu.sh` is that case: it sends the guest
# serial stream to its own log and prints one line, so crash detection for the
# guest lives inside that script, not here. Do not rely on --forbid for it.
set -uo pipefail

pass_tokens=()
forbid_tokens=()
log=""
timeout_secs=""
while (($#)); do
  case $1 in
    --pass) pass_tokens+=("${2:?--pass needs a token}"); shift 2 ;;
    --forbid) forbid_tokens+=("${2:?--forbid needs a token}"); shift 2 ;;
    --log) log="${2:?--log needs a path}"; shift 2 ;;
    --timeout) timeout_secs="${2:?--timeout needs seconds}"; shift 2 ;;
    --) shift; break ;;
    *) echo "usage: run-verdict.sh --pass TOKEN [--forbid TOKEN] [--log FILE] [--timeout SEC] -- COMMAND..." >&2; exit 2 ;;
  esac
done

if ((${#pass_tokens[@]} == 0)); then
  echo "usage: run-verdict.sh needs at least one --pass TOKEN" >&2
  exit 2
fi
if (($# == 0)); then
  echo "usage: run-verdict.sh needs a command after --" >&2
  exit 2
fi

if [[ -z $log ]]; then
  log=$(mktemp "${TMPDIR:-/tmp}/verdict.XXXXXXXX.log")
fi

rc=0
if [[ -n $timeout_secs ]]; then
  timeout -k 5 "$timeout_secs" "$@" >"$log" 2>&1 || rc=$?
else
  "$@" >"$log" 2>&1 || rc=$?
fi

for token in "${forbid_tokens[@]}"; do
  if grep -qF -- "$token" "$log"; then
    echo "VERDICT FAIL: forbidden token present: $token (log $log)"
    exit 1
  fi
done

# Exactly one pass token: zero means the command did not reach its verdict,
# more than one means the output is ambiguous and must not be trusted.
for token in "${pass_tokens[@]}"; do
  count=$(grep -cF -- "$token" "$log")
  if ((count == 0)); then
    echo "VERDICT FAIL: pass token absent: $token (exit $rc, log $log)"
    exit 1
  fi
  if ((count > 1)); then
    echo "VERDICT FAIL: pass token repeated $count times: $token (log $log)"
    exit 1
  fi
done

# A non-zero exit with the token present is still a failure: the command
# reported success and then failed, or exited early after printing.
if ((rc != 0)); then
  echo "VERDICT FAIL: command exited $rc after printing its pass token (log $log)"
  exit 1
fi

echo "VERDICT PASS: ${pass_tokens[0]}"
