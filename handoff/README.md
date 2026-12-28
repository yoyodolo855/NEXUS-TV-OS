# Handoff artifact — diagnostic RAM-boot image

**Throwaway branch. Not part of the project. Do not merge this branch.**

| | |
|---|---|
| File | `handoff/layout.img` |
| Size | 36,413,440 bytes |
| SHA-256 | `e220db6eb8f807df5e27982a20f87188eaf5e799dc5627690a5f9625ffaa35be` |
| Kernel inside | `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee` |
| Ramdisk inside | `f9e4aaa640dac63a59e4b11ccb9461f78477cf9972d0ce491ca18df18f1e4df8` |

This is the single artifact described in
[`docs/recovery/HARDWARE_HANDOFF_STEPS.md`](../docs/recovery/HARDWARE_HANDOFF_STEPS.md)
and reproduced by `scripts/build/build-diagnostic-ramdisk.sh` followed by
`scripts/build/boot-layout-lab.sh … original loader`. It is here only because the
operator's PC has git and no SSH client, and this branch is the shortest safe way
to move 36 MB without sending it through a chat window.

## Read this before using it

- It is a **diagnostic** image. It boots to a PID 1 that logs for about 60 seconds
  and then panics on purpose, so the board warm-resets with a pstore record.
- It is built for **one** unit — an RK3566 box whose console is `ttyFIQ0` and whose
  loader places components from its environment. **Booting it on any other board is
  unsupported and may leave that board unbootable.**
- `fastboot boot` loads it into RAM and writes no partition. That is what makes the
  attempt reversible.
- It has never completed a boot on hardware. Phase 4's gate is open; see
  [`docs/recovery/RAM_BOOT_READINESS.md`](../docs/recovery/RAM_BOOT_READINESS.md).

## Verify after downloading

```sh
sha256sum handoff/layout.img
```

It must print the value in the table above. If it does not, the copy is damaged and
must not be booted.

## Why this is on a branch instead of main

Binary artifacts are deliberately not tracked on the project branches; `tests/build/
run_static_checks.sh` fails if one is committed. This branch carries it anyway, with
CI skipped, because getting the operator an unverified substitute would be worse than
a throwaway branch. Delete the branch once the transfer is done.
