#!/usr/bin/env python3
"""Write a boot image to a device partition, verify it, and optionally trigger it.

Written because the manual loop was error-prone: every step was a hand-typed command,
a hash comparison was sometimes skipped, and a bad transfer could reach a partition. This
does the same work with the checks in a fixed order and stops at the first mismatch.

The image is verified twice — once locally, once on the device after the push — and the
partition is read back and verified after writing. `dd` runs only after both the local and
device hashes match the expected value.

What this deliberately cannot do: recover a device that stops responding. If the triggered
image fails to boot, the unit is unreachable and only a physical power cycle brings it
back. No script can fix that.

Usage:
  box-test.py IMAGE --sha256 HEX --device ADDR [--trigger] [--dry-run]
  box-test.py --clear-misc --device ADDR

Exit codes:
  0  verified (and, with --trigger, the device returned)
  1  a verification step failed; nothing further was done
  2  usage error, or the device could not be reached
  3  the image was written and triggered, but the device did not come back
"""

import argparse
import hashlib
import pathlib
import subprocess
import sys
import time

DEFAULT_PARTITION = "recovery"
POLL_SECONDS = 10
POLL_LIMIT = 48          # 8 minutes; observed fallbacks took 3-6 minutes


def adb(device, *args, check=True, timeout=120):
    cmd = ["adb", "-s", device] + list(args)
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise SystemExit_code(2, f"adb timed out: {' '.join(args)}")
    if check and done.returncode != 0:
        return None, done
    return done.stdout.strip(), done


class SystemExit_code(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def connect(device):
    adb(device, "connect", device, check=False, timeout=30)
    out, _ = adb(device, "shell", "id", check=False, timeout=30)
    if not out or "uid=" not in out:
        raise SystemExit_code(2, f"device {device} is not reachable over adb")
    if "uid=0" not in out:
        adb(device, "root", check=False, timeout=30)
        time.sleep(3)
        out, _ = adb(device, "shell", "id", check=False, timeout=30)
        if not out or "uid=0" not in out:
            raise SystemExit_code(2, "device did not come up as root; refusing to write")
    return True


def partition_size(device, name):
    out, _ = adb(device, "shell", f"blockdev --getsize64 /dev/block/by-name/{name}", check=False)
    try:
        return int(out)
    except (TypeError, ValueError):
        raise SystemExit_code(2, f"partition {name} not found on the device")


def clear_misc(device):
    """Zero the Android bootloader control block so a power cycle boots Android.

    Only the first 4096 bytes matter: the command and status fields live there. This is the
    operation that had to be done in Loader mode by hand, and it is the one that traps the
    unit when a recovery image never boots.
    """
    connect(device)
    adb(device, "shell", "dd if=/dev/zero of=/dev/block/by-name/misc bs=4096 count=1 2>&1 | tail -1")
    adb(device, "shell", "sync")
    left, _ = adb(device, "shell",
                  "dd if=/dev/block/by-name/misc bs=4096 count=1 2>/dev/null | tr -d '\\000' | wc -c",
                  check=False)
    print(f"misc cleared; non-zero bytes remaining in the first 4 KiB: {left}")
    return 0


def uptime(device):
    out, _ = adb(device, "shell", "cut -d' ' -f1 /proc/uptime", check=False, timeout=20)
    try:
        return float(out)
    except (TypeError, ValueError):
        return None


def wait_for_return(device, previous_uptime):
    """Wait until the device answers again AND its uptime is lower than before.

    The uptime check matters: adb keeps answering for a few seconds while the system is
    shutting down, and a plain reachability poll would report success against the old boot.
    """
    time.sleep(15)
    for i in range(POLL_LIMIT):
        time.sleep(POLL_SECONDS)
        now = uptime(device)
        if now is not None and (previous_uptime is None or now < previous_uptime):
            return 15 + (i + 1) * POLL_SECONDS
    return None


def main(argv):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image", nargs="?", type=pathlib.Path)
    p.add_argument("--sha256", help="expected SHA-256 of the image; required when writing")
    p.add_argument("--device", required=True, help="device as HOST:PORT for adb")
    p.add_argument("--partition", default=DEFAULT_PARTITION)
    p.add_argument("--trigger", action="store_true", help="reboot into the written image")
    p.add_argument("--dry-run", action="store_true", help="verify and check, write nothing")
    p.add_argument("--clear-misc", action="store_true", help="only clear the boot command")
    args = p.parse_args(argv)

    try:
        if args.clear_misc:
            return clear_misc(args.device)

        if not args.image or not args.sha256:
            p.error("IMAGE and --sha256 are required unless --clear-misc is used")

        expected = args.sha256.strip().lower()
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            p.error("--sha256 must be 64 lowercase hex characters")

        try:
            local = sha256_file(args.image)
        except OSError as error:
            raise SystemExit_code(2, f"cannot read {args.image}: {error}")
        if local != expected:
            raise SystemExit_code(1, f"local hash mismatch\n  expected {expected}\n  actual   {local}")
        print(f"local hash OK  {local}")

        connect(args.device)
        size = partition_size(args.device, args.partition)
        image_size = args.image.stat().st_size
        if image_size > size:
            raise SystemExit_code(1, f"image {image_size} exceeds partition {size}")
        print(f"device reachable as root; /dev/block/by-name/{args.partition} is {size} bytes")

        if args.dry_run:
            print("dry run: no push, no write, no reboot")
            return 0

        remote = f"/data/local/tmp/{args.partition}.img"
        adb(args.device, "push", str(args.image), remote, timeout=600)
        got, _ = adb(args.device, "shell", f"sha256sum {remote}", check=False)
        got = (got or "").split(" ")[0]
        if got != expected:
            raise SystemExit_code(1, f"device hash mismatch after push\n  expected {expected}\n  actual   {got}")
        print(f"device hash OK {got}")

        adb(args.device, "shell",
            f"dd if={remote} of=/dev/block/by-name/{args.partition} bs=1M 2>&1 | tail -1")
        adb(args.device, "shell", "sync")
        time.sleep(2)
        part, _ = adb(args.device, "shell", f"sha256sum /dev/block/by-name/{args.partition}", check=False)
        part = (part or "").split(" ")[0]
        if part != expected:
            raise SystemExit_code(1, f"partition verify failed\n  expected {expected}\n  actual   {part}")
        print(f"partition verified {part}")
        adb(args.device, "shell", f"rm -f {remote}", check=False)

        if not args.trigger:
            print("written and verified; not triggered (pass --trigger to boot it)")
            return 0

        before = uptime(args.device)
        print(f"triggering recovery; uptime before is {before}; watching for it to return")
        adb(args.device, "reboot", "recovery", check=False)
        secs = wait_for_return(args.device, before)
        if secs is None:
            print(f"device did not return within {POLL_SECONDS * POLL_LIMIT}s")
            print("It needs a physical power cycle. After power-on, run --clear-misc.")
            return 3
        # Record what came back, not just that something did: a recovery boot and a
        # fallback to Android are different outcomes and must not be conflated.
        info, _ = adb(args.device, "shell",
                      "echo kernel=$(uname -r) bootreason=$(getprop ro.boot.bootreason) "
                      "uptime=$(cut -d' ' -f1 /proc/uptime)", check=False, timeout=30)
        print(f"device returned after about {secs}s: {info or 'no response'}")
        return 0

    except SystemExit_code as e:
        print(str(e), file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
