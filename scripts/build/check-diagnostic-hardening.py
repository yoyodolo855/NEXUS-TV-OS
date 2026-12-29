#!/usr/bin/env python3
"""Verify the diagnostic kernel's hardening at the symbol level.

`check-x88-config.py` proves what was *selected*. This proves the code that
implements it is actually linked into the built kernel, which is a different claim:
a config symbol can be `y` while the object it enables is not compiled into the
Image under test.

Method: a named symbol must appear in `System.map`. Only symbols whose presence
implies the feature's code path exists are listed, so this is evidence that the
implementation is linked, **not** evidence that it runs. Symbol presence has already
misled this project once in the opposite direction (drivers can be linked and never
probe), so the limit is stated rather than papered over.

Usage: check-diagnostic-hardening.py SYSTEM_MAP
Exit: 0 all expected symbols present, 1 something is missing, 2 usage/read error.
"""
import sys
from pathlib import Path

# (feature, symbol) pairs. Each symbol is an implementation detail that only exists
# when the feature is compiled in. These were checked against the shipped Image;
# the first attempt at this used plausible-sounding names that did not exist and
# produced false "absent" results, which is why the names here are the ones read
# out of the map rather than guessed.
EXPECTED = [
    ("stack protector", "__stack_chk_fail"),
    ("fortify source", "fortify_panic"),
    ("hardened usercopy (heap)", "__check_heap_object"),
    ("hardened usercopy (object)", "__check_object_size"),
    ("init_on_alloc", "init_on_alloc"),
    ("kstack offset randomisation", "randomize_kstack_offset"),
    ("seccomp filter attach", "seccomp_attach_filter"),
    ("seccomp filter release", "seccomp_filter_release"),
    ("seccomp logging", "seccomp_log"),
]

# Deliberately absent from the diagnostic profile. Listed so a reader does not
# mistake their absence for a regression: they belong to the main NEXUS kernel's
# hardening fragment, not to a diagnostic image whose job is to boot and report.
NOT_IN_THIS_PROFILE = [
    ("LSM lockdown", "SECURITY_LOCKDOWN_LSM"),
    ("Yama LSM", "SECURITY_YAMA"),
    ("forced module signatures", "MODULE_SIG_FORCE"),
]


def symbols(map_path):
    """Map of symbol name -> type letter, from a System.map."""
    found = {}
    for line in map_path.read_text(errors="replace").splitlines():
        parts = line.split()
        if len(parts) >= 3:
            found[parts[2]] = parts[1]
    return found


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: check-diagnostic-hardening.py SYSTEM_MAP", file=sys.stderr)
        return 2
    path = Path(argv[0])
    try:
        table = symbols(path)
    except OSError as error:
        print(f"{path}: {error}", file=sys.stderr)
        return 2
    if not table:
        print(f"{path}: no symbols found; is this a System.map?", file=sys.stderr)
        return 2

    missing = []
    for feature, symbol in EXPECTED:
        if symbol in table:
            print(f"present  {feature:<32} {symbol}")
        else:
            print(f"MISSING  {feature:<32} {symbol}")
            missing.append((feature, symbol))

    print()
    for feature, option in NOT_IN_THIS_PROFILE:
        print(f"n/a      {feature:<32} not required by the diagnostic profile ({option})")

    if missing:
        print(f"\nHARDENING: FAIL — {len(missing)} of {len(EXPECTED)} implementation symbols absent")
        return 1
    print(f"\nHARDENING: PASS — {len(EXPECTED)} implementation symbols present")
    print("note: this shows the code is linked, not that any path executes it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
