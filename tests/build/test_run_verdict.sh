#!/usr/bin/env bash
# Exercise run-verdict.sh against synthetic commands. No build, no device.
set -uo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
rv="$root/scripts/build/run-verdict.sh"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"

fail=0
case_() {
  local name=$1 expect=$2 want_rc=$3; shift 3
  local out rc=0
  out=$("$@" 2>&1) || rc=$?
  if [[ $rc != "$want_rc" || $out != *"$expect"* ]]; then
    echo "FAIL $name: rc=$rc want=$want_rc out=$out" >&2
    fail=1
  else
    echo "ok $name"
  fi
}

ok() { printf 'noise\nBUILD_OK\nmore noise\n'; }
missing() { printf 'noise\nno verdict here\n'; }
repeated() { printf 'BUILD_OK\nBUILD_OK\n'; }
forbidden() { printf 'BUILD_OK\nKernel panic\n'; }
late_exit() { printf 'BUILD_OK\n'; return 3; }

case_ "pass"            'VERDICT PASS: BUILD_OK' 0 bash "$rv" --pass BUILD_OK -- bash -c "$(declare -f ok); ok"
case_ "absent"          'pass token absent: BUILD_OK' 1 bash "$rv" --pass BUILD_OK -- bash -c "$(declare -f missing); missing"
case_ "repeated"        'pass token repeated 2 times' 1 bash "$rv" --pass BUILD_OK -- bash -c "$(declare -f repeated); repeated"
case_ "forbidden"       'forbidden token present: Kernel panic' 1 bash "$rv" --pass BUILD_OK --forbid 'Kernel panic' -- bash -c "$(declare -f forbidden); forbidden"
case_ "nonzero-exit"    'command exited 3 after printing' 1 bash "$rv" --pass BUILD_OK -- bash -c "$(declare -f late_exit); late_exit"
case_ "no-command"      'needs a command after --' 2 bash "$rv" --pass BUILD_OK --
case_ "no-pass-token"   'needs at least one --pass TOKEN' 2 bash "$rv" -- true

# Two pass tokens may both be required.
both() { printf 'ALPHA\nBETA\n'; }
case_ "two-tokens"      'VERDICT PASS: ALPHA' 0 bash "$rv" --pass ALPHA --pass BETA -- bash -c "$(declare -f both); both"

# Documented scope: --forbid sees only the command's own stream. A token written
# to another file is invisible, which is why smoke-qemu keeps its own detector.
elsewhere() { printf 'BUILD_OK\n'; printf 'Kernel panic\n' > "$PWD/nested.log"; }
case_ "forbid-ignores-nested-files" 'VERDICT PASS: BUILD_OK' 0 \
  bash "$rv" --pass BUILD_OK --forbid 'Kernel panic' -- bash -c "$(declare -f elsewhere); elsewhere"

# The verdict must be the only thing a caller needs to read.
out=$(bash "$rv" --pass BUILD_OK -- bash -c "$(declare -f ok); ok")
if [[ $out == *"noise"* ]]; then
  echo "FAIL verdict leaked command output" >&2
  fail=1
else
  echo "ok verdict-is-quiet"
fi

[ $fail -eq 0 ] && echo 'VERDICT WRAPPER TESTS: PASS' || { echo 'VERDICT WRAPPER TESTS: FAIL'; exit 1; }
