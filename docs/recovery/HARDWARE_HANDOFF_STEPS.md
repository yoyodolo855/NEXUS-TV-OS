# Hardware handoff: what actually happens (X88 Pro 20, RK3566)

**Status: analysis + procedure. NOT executed, NOT authorized by this document.**

> **Correction notice.** An earlier revision of this page assumed
> `fastboot boot layout.img` would place the kernel, ramdisk and DTB at the
> addresses declared in the Android v2 header (`0x10008000`, `0x11000000`,
> `0x10f00000`, `0x11f00000`). **That is wrong for this board's U-Boot** and
> has been disproved by disassembly; see
> [UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md). The steps below replace
> it.

---

## 1. What the stored U-Boot actually does

From the stored U-Boot payload (SHA-256
`18481342b0aff97e0a1014a18765a03b33fb640af184b8c3f0a2668145333c6f`,
`evb_rk3568`, load VA `0xa00000`):

| Question | Answer | Evidence class |
|---|---|---|
| Are the v2 header load addresses used? | **No.** The loader reads only sizes, `page_size`, `header_version`. Zero reads of offsets `0xc/0x14/0x1c/0x3c`. | CONFIRMED (exhaustive offset audit) |
| Where do components go? | kernel → env `android_addr_r`; ramdisk → env `ramdisk_addr_r`; dtb → env `fdt_addr_r`; second/dtbo → `malloc`. | CONFIRMED |
| Is `0x10008000` a "header+page" sentinel? | **No.** The constant does not occur in the image. | CONFIRMED |
| Does `fastboot boot` run the buffer via `bootm`? | **No.** It writes `0x5242c300` to `pmugrf+0x200` (`0xfdc20200`) and resets. | CONFIRMED (own disassembly of `0xa84c20`) |
| Does anything reject a relocated destination? | Nothing on the copy path; the copy primitive writes to the given address. | STRONG INFERENCE |
| Where is `android_addr_r` set? | **UNKNOWN.** Not in the default env, no `env_set` xref in this binary. | UNKNOWN |

Default environment: `kernel_addr_r=0x00a80000`, `ramdisk_addr_r=0x0a200000`,
`fdt_addr_r=0x0a100000`, `kernel_addr_c=0x04080000`,
`bootcmd=boot_fit;boot_android ${devtype} ${devnum};run distro_bootcmd;`.

**Consequences for us:**

1. Repacking the v2 header with different load addresses changes **nothing**
   about placement on this board. The relocated pack
   (`5b25daf7…`) is still a valid artifact, but its addresses are inert.
2. Placement is decided by the **environment** (`android_addr_r`,
   `ramdisk_addr_r`, `fdt_addr_r`) or by whatever `boot_android` does.
3. `fastboot boot` is not a "run this image now" primitive here; it arms a
   reboot. Whatever boots next is the normal boot path.

---

## 2. Why every previous placement screen was modelling the wrong thing

`check-boot-memory.py` compares ranges for a hypothesis. Both hypotheses it
models (`literal` = header addresses, `reference` = U-Boot defaults) are real
risks — but only the **environment** hypothesis drives this board, and
`android_addr_r` (the kernel destination!) is **unset/unresolved**.

Until `android_addr_r` is known, the kernel's destination for an
`ANDROID!`-format image on this board is genuinely unknown, and the loader's
error path is `"No memory for image(%d)"`.

---

## 3. What is worth doing next, in order

| # | Action | Why | Risk |
|---|---|---|---|
| 1 | Confirm what `android_addr_r` resolves to (U-Boot console `printenv`, or a `getvar` that exposes it) | It decides the kernel address | READ-only |
| 2 | Fix the diagnostic init to log to `/dev/kmsg` + `/dev/pmsg0` | Makes any run verifiable afterwards | none (host) |
| 3 | Re-run `check-boot-memory.py` against the **environment** hypothesis | The only one that applies | none (host) |
| 4 | Only then consider a handoff, with a mechanism that actually runs our image | — | owner approved, per run |

Step 1 needs either a U-Boot console or a `getvar`. A `getvar` cannot print
environment variables, so this most likely needs the serial/U-Boot console
that is not available on this unit.

---

## 4. Current honest conclusion

**There is no established, evidence-backed way to run our kernel on this unit
from this environment.** Route A's premise (fastboot `boot` runs the image) is
disproved. Route B (kexec) is impossible on stock 4.19. That leaves:

- a U-Boot console (`printenv`, `setenv` is a persistent change → needs
  approval, and `saveenv` is forbidden) to learn/alter `android_addr_r`, or
- writing the image to the `boot` partition (**forbidden**), or
- a serial console to watch a stock boot and infer placement.

The blocker is now *better characterised* than before — that is real progress,
but it is still a blocker.

---

## 5. Do-not list

Unchanged from [CABLE_RAM_BOOT_PROCEDURE.md](CABLE_RAM_BOOT_PROCEDURE.md#5-do-not-do-list).
In particular: no `fastboot flash`, no `fastboot erase`, no `fastboot oem`,
no `fastboot flashing`, no `saveenv`, and do not treat `fastboot boot` as
proof our kernel ran — it does not even call `bootm` here.
