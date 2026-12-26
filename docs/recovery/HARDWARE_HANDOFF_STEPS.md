# Hardware handoff — supporting page

**Status: analysis and ordered next actions. NOT executed, NOT authorized by
this page.**

This page holds one thing: the order in which the open questions should be
closed before a handoff is attempted. It does not restate the loader conclusion
or the gate definitions.

- [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md) is the authority on status,
  gates, measured facts and what a handoff requires. It also states what the
  loader does with each component and why a repacked header is inert here.
- [UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md) holds the disassembly
  evidence for those statements.
- [EVIDENCE_LOG.md](EVIDENCE_LOG.md) holds the dated measurement records.
- [LOADER_DECISION_TREE.md](LOADER_DECISION_TREE.md) turns the output of action 1
  below into a mechanical accept / reject of the printed `android_addr_r`, and
  lists what must be true before a boot.
- [CABLE_RAM_BOOT_PROCEDURE.md](CABLE_RAM_BOOT_PROCEDURE.md) is the operator
  procedure and the prohibited-operation list.

> **Revision note.** An earlier revision of this page assumed `fastboot boot
> layout.img` would place kernel, ramdisk and DTB at the addresses declared in
> the Android v2 header. That is wrong for this board and was disproved by
> disassembly; the earlier ordered command list is withdrawn. The order below
> replaces it.

---

## 1. What is unknown, and why it is first

The stored loader takes the kernel destination from the environment variable
`android_addr_r`. That variable has no default and no `env_set` cross reference
in the stored image (CONFIRMED absence, UNKNOWN runtime value). Until it is
known, the kernel's destination for an `ANDROID!`-format image on this board is
genuinely unknown, and the loader's error path is `"No memory for image(%d)"`.

`check-boot-memory.py` also screens a `literal` hypothesis (header addresses)
and a `reference` hypothesis (public-snapshot U-Boot defaults). Both are real
risks, but neither drives this board, and their lines are comparison output that
does not affect the exit status. Only the environment hypothesis
(`--env-addr`/`--env-file`) does, and it stays UNDETERMINED (exit 1) until
`android_addr_r` is known.

## 2. Ordered actions

| # | Action | Why | Risk |
|---|---|---|---|
| 1 | Confirm what `android_addr_r` resolves to (U-Boot console `printenv`, or a `getvar` that exposes it) | It decides the kernel address | READ-only |
| 2 | Fix the diagnostic init to log to `/dev/kmsg` + `/dev/pmsg0` | Makes any run verifiable afterwards | none (host) | Done 2026-12-25; see [EVIDENCE_LOG.md](EVIDENCE_LOG.md#2026-12-25--kmsgpmsg-observable-diagnostic-init-and-ramdisk) |

Actions 1 and 2 are ordered as originally written; action 2 has since been
completed and is listed in place to keep the plan legible. Remaining actions:

| # | Action | Why | Risk |
|---|---|---|---|
| 3 | Classify the collected value with [LOADER_DECISION_TREE.md §2](LOADER_DECISION_TREE.md#2-immediate-classification-of-android_addr_r) | Unset, stock, plausible or rejected is a mechanical call, not a judgement | READ-only |
| 4 | Re-run `check-boot-memory.py` with `--env-addr android_addr_r=…` (and the ramdisk/FDT values) for the exact artifact | The only hypothesis that applies | none (host) |
| 5 | Re-confirm the fastboot handler identity against this board's build | The handler's presence is INFERRED from a near-dated public snapshot | READ-only or passive UART |
| 6 | Only then consider a handoff, with a mechanism that actually runs this image | No mechanism is proven today, so no artifact is cleared to run. Placement
decisions therefore resolve to "obtain a proven loader mechanism" rather than to
a better pack; repacking the v2 header with other addresses changes nothing. The
host-only packing workflow is unchanged and remains the way individual artifacts
are made and checked; what is missing is a loader that reads them from RAM. | owner approved, per run |

Action 1 needs either a U-Boot console or a `getvar`. A `getvar` cannot print
environment variables, so this most likely needs the serial/U-Boot console that
is not available on this unit.

## 3. Consumed by the authoritative page

The four-row question table (header addresses honoured; component destinations;
`0x10008000` sentinel; `fastboot boot` via `bootm`) and the statement that
repacking the v2 header changes nothing on this board are recorded once, in
[RAM_BOOT_READINESS.md § The loader ignores v2 header addresses](RAM_BOOT_READINESS.md#the-loader-ignores-v2-header-addresses)
and [§ `fastboot boot` only arms a reboot](RAM_BOOT_READINESS.md#fastboot-boot-only-arms-a-reboot).

## 4. Current conclusion

**There is no established, evidence-backed way to run this project's kernel on
this unit from this environment.** The `fastboot boot` premise (that it runs the
image) is disproved, and kexec is impossible on stock 4.19. That leaves:

- a U-Boot console (`printenv` to read, `setenv` is a persistent change needing
  approval, `saveenv` is forbidden) to learn or alter `android_addr_r`, or
- writing the image to the `boot` partition (**forbidden**), or
- a serial console to watch a stock boot and infer placement.

The blocker is better characterised than before, but it is still a blocker.

## 5. Do-not list

Unchanged from [CABLE_RAM_BOOT_PROCEDURE.md §5](CABLE_RAM_BOOT_PROCEDURE.md#5-do-not-do-list).
In particular: no `fastboot flash`, no `fastboot erase`, no `fastboot oem`, no
`fastboot flashing`, no `saveenv`, and do not treat `fastboot boot` as proof this
project's kernel ran.
