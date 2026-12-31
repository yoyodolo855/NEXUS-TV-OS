# Bootloader hand-off to a 6.1 kernel on the X88 Pro 20

Question: can this unit's stock U-Boot / ATF hand control to a Linux 6.1 kernel, and
if not, why does the box lose power instead of hanging?

Sources: the Rockchip BSP tree on the build VM (`/home/nexusbuild/nexus/kernel-6.1`,
`rockchip-linux/kernel` `develop-6.1`, commit `77168c8d5ab82399f65a80e9f807b50ba37cf483`,
6.1.172), the hash-verified eMMC backup on the build VM, and the public repositories
named per statement. No device was contacted and nothing was written.

Class labels follow [EVIDENCE_LOG.md](../recovery/EVIDENCE_LOG.md): **CONFIRMED** is
measured against an artifact, a hash or a source line; **INFERRED** is derived from
those; **UNCONFIRMED** is not established by anything in this project yet.

## Summary

1. **The installed bootloader is now known** (CONFIRMED, read from the backup): U-Boot
   `2017.09-gda9cccb-210610` built 2021-08-02, BL31 built 2021-05-26 from a TF-A 2.3
   fork (`v2.3():v2.3-134-gc2d509965-dirty`), OP-TEE `3.6.0-307-g0b06ae94`. The
   version gap is no longer a blind spot.
2. **The architectural hand-off contract did not change between 4.19 and 6.1.** The
   entry conditions in this tree's `Documentation/arm64/booting.rst` are the same ones
   4.19 documents: `x0` = DTB, MMU off, all interrupts masked, EL1 or EL2, 64-byte
   Image header with `magic`/`text_offset`/`image_size`/`flags`. Both kernels here
   declare `flags = 0xa` and a valid magic.
3. **What 6.1 adds that needs firmware cooperation is not reachable on this SoC under
   Rockchip's configuration.** The clauses that can panic EL3 (AMU, SVE, SME, MTE,
   pointer auth, FGT, HCX) are either absent from Cortex-A55 or disabled by the
   configs Rockchip ships (`# CONFIG_ARM64_AMU_EXTN is not set`).
4. **Rockchip still pairs kernel 6.1 with the same bootloader generation.** Their
   `u-boot` `next-dev` branch is U-Boot 2017.09 today, and their BL31 for RK356x is
   still the TF-A 2.3 line (now `rk3568_bl31_v1.46.elf`). So "the bootloader is from
   the 4.19 era" is true of the box and also true of Rockchip's current 6.1 SDK.
5. **The power-off is not a hand-off symptom.** It reproduces with the *stock 4.19
   kernel* when only the device tree changes. It is a hardware action, and the ranked
   mechanisms below are all device-tree-driven.
6. **No experiment so far distinguishes "the loader never jumped" from "the kernel ran
   and died silently."** Every RAM-based evidence channel on this unit is destroyed by
   the cold power-cycle the failures force.

## 1. What is actually installed

Read from `~/nexus/private/emmc-backup-20261222/uboot.img.gz` on the build VM,
decompressed through a pipe and hashed as it streamed:

| Check | Value |
|---|---|
| `uboot` partition SHA-256 | `b797a2d68ee7b6ba05cde4cc382354e199cf5d9bec2456a32117a7b3f039998c` — equals `MANIFEST.txt` |
| Partition start | `d00dfeed`, a FIT image |
| FIT description | `FIT Image with ATF/OP-TEE/U-Boot` |
| FIT created | Mon Aug 2 08:43:23 2021 |
| FIT config | `conf`, description `rk3568-evb`, `firmware = "atf-1"`, `loadables = "uboot","atf-2","atf-3","optee"` |

Payloads, as reported by `dumpimage -T flat_dt -l` and by `strings` on the extracted
payloads:

| Node | Size | Identity |
|---|---|---|
| `uboot` | 1,185,968 | `U-Boot 2017.09-gda9cccb-210610 #foxluo (Aug 02 2021 - 16:41:33 +0800)`, load `0x00a00000`, SHA-256 `18481342…` |
| `atf-1` | 165,047 | `v2.3():v2.3-134-gc2d509965-dirty:xsf`, `Built : 17:48:06, May 26 2021`, load `0x40000`, SHA-256 `149ace92…` |
| `atf-2`, `atf-3` | 8,192 / 7,360 | no version string, not ELF — **UNCONFIRMED** role |
| `optee` | 439,184 | `3.6.0-307-g0b06ae94 #1 Fri May 7 01:52:27 UTC 2021 aarch64` |
| `fdt` | 14,265 | U-Boot's own DT |

`atf-1` carries the strings `(PSCI Power Domain Map:`, `Unimplemented PSCI Call: 0x%x`
and `BL31: BL32 initialization failed`, so BL31 is present and is the PSCI
implementation, not a stub.

Cross-check: the U-Boot payload SHA-256 `18481342…` is the same value independently
recorded in [UBOOT_LOAD_PATH_AUDIT.md](../recovery/UBOOT_LOAD_PATH_AUDIT.md) §0. The
offline disassembly and the backup describe the same bytes.

Two corrections to the existing record follow from this:

- `trust` is 4 MiB of zeros (`bb9f8df6…`, equals `MANIFEST.txt`), so `BACKUP_RECORD.md`
  is right that TF-A is not there. **ATF lives inside the `uboot` FIT**, which that page
  recorded as INFERRED. It is now CONFIRMED, by the FIT's own payload names and by the
  BL31 strings.
- Any future "matched ATF" work must rebuild and re-flash the `uboot` FIT
  (`uboot_merger`), not the `trust` partition.

### Which rkbin release this BL31 is

rkbin's commit history dates a version bump to `v1.23` at 2021-05-26 — the same day as
the `Built :` timestamp in `atf-1`. The next bumps are `v1.24` (2021-06-01), `v1.25`
(2021-06-02) and `v1.26` (2021-06-25); by 2021-12-09 the shipped file was
`rk3568_bl31_v1.32.elf` and today it is `rk3568_bl31_v1.46.elf`.

- Installed BL31 = `rk3568_bl31_v1.23` — **INFERRED (strong)** from the date match and
  the commit count (`-134` here, `-181` in the v1.32 build of 2021-10-18).
- Delta to what Rockchip ships with kernel 6.1 today: 23 BL31 releases.
- TF-A base is 2.3 in both, so this is the same fork, patched — not a newer architecture.

## 2. What a 6.1 kernel requires from the bootloader

### 2.1 Entry conditions — unchanged from 4.19

From `Documentation/arm64/booting.rst` in the 6.1.172 tree:

- 64-byte header: `code0`, `code1`, `text_offset`, `image_size`, `flags`, three
  reserved 64-bit words, `magic = 0x644d5241`, `res5`.
- `flags` bit 0 endianness, bits 1-2 page size (1 = 4K), bit 3 "2 MB aligned base may
  be anywhere in physical memory".
- "The Image must be placed `text_offset` bytes from a 2MB aligned base address anywhere
  in usable system RAM."
- `x0` = physical address of the DTB, `x1..x3` = 0, interrupts masked in `PSTATE.DAIF`,
  MMU off, entered at EL2 or EL1 on every CPU, at the same exception level.
- The DTB "must be placed on an 8-byte boundary and must not exceed 2 megabytes".
- `CNTFRQ` programmed, `CNTVOFF` consistent across CPUs; if entered at EL1,
  `CNTHCTL_EL2.EL1PCTEN` set.
- An initrd must lie inside a 1 GB-aligned window of at most 32 GB that also covers the
  Image.

None of this is new in 6.1, and every one of these conditions is met by an image this
bootloader already starts. The two images that boot from the `recovery` partition —
untouched stock recovery, and C (stock kernel, `kernel_addr` moved to `0x10000000`) —
demonstrate that the loader satisfies them.

### 2.2 Firmware-cooperation clauses that 6.1 checks and 4.19 did not

`Documentation/arm64/booting.rst` in 6.1 additionally requires the firmware to have
done the following, and the kernel enables each feature when the CPU advertises it:

| Feature | Required from firmware | On RK3566 / Cortex-A55 |
|---|---|---|
| AMUv1 | `CPTR_EL3.TAM`=0, `CPTR_EL2.TAM`=0, `AMCNTENSET0_EL0`=0b1111 | present in A55 per Arm's core documentation; **disabled in config** |
| SVE | `CPTR_EL3.EZ`, `ZCR_EL3.LEN` | not implemented by A55 |
| SME | `CPTR_EL3.ESM`, `SMCR_EL3.LEN` | not implemented |
| MTE | `SCR_EL3.ATA` | not implemented |
| PAuth | `SCR_EL3.APK`/`API` | not implemented (`CONFIG_ARM64_PTR_AUTH` off) |
| FGT / HCX | `SCR_EL3.FGTEn` / `HXEn` | not implemented |

The AMU entry is the only one that applies, and the kernel's own Kconfig states the
consequence plainly (`arch/arm64/Kconfig:1963`):

> Note that for architectural reasons, firmware _must_ implement AMU support when
> running on CPUs that present the activity monitors extension. […] For kernels that
> have this configuration enabled but boot with broken firmware, you may need to say N
> here until the firmware is fixed. Otherwise you may experience **firmware panics or
> lockups** when accessing the counter registers.

`CONFIG_ARM64_AMU_EXTN` defaults to `y`, so this would be a live hazard — except that
Rockchip turns it off in the configs the project builds with:

- `arch/arm64/configs/rockchip_linux_defconfig:69` — `# CONFIG_ARM64_AMU_EXTN is not set`
- `kernel-hk-a14/arch/arm64/configs/rockchip_defconfig:86` — same

Both 6.1 builds that failed were made from that defconfig, so AMU is **not** a candidate
explanation for the observed failures. It remains a hazard for any future build that
uses a plain `make defconfig`-style config or a distro config, and it is the one place
where an old BL31 could panic EL3 from a kernel that 4.19 would not have troubled.

### 2.3 PSCI

`drivers/firmware/psci/psci.c` tolerates PSCI 0.2 (`psci_probe()` at line 624 rejects
only `< 0.2`), and gates SMCCC, CPU suspend, system suspend and `SYSTEM_RESET2` on
major version ≥ 1. The live device tree declares `psci/compatible = "arm,psci-1.0"`,
`method = "smc"`, which selects the 0.2/1.x probe. TF-A 2.3 implements PSCI 1.1, so the
kernel will take the `>= 1` branch — **INFERRED**, since the exact version banner has
not been captured from this unit.

Two details that matter for the power-off question:

- `pm_power_off = psci_sys_poweroff` is installed unconditionally (line 618), so the
  kernel *can* power the SoC off through `SYSTEM_OFF` as soon as PSCI is probed.
- TF-A's generic Rockchip platform implements the SYSTEM_OFF hook as a weak symbol
  whose default body is `while (1);` (`plat/rockchip/common/plat_pm.c`,
  `rockchip_soc_system_off`). Rockchip's own BL31 overrides it. If it did not, a
  `SYSTEM_OFF` call would leave the CPU spinning in EL3 — a hang with the LED on, not a
  power-off.

### 2.4 Rockchip-specific boot parameters

There are none. `arch/arm64/kernel/*.c` and `arch/arm64/mm/*.c` contain no Rockchip
references except `rk_minidump` hooks in `smp.c` and `traps.c`. Nothing in the early
boot path reads a vendor `chosen` property, a vendor register or a vendor memory
reservation. Early boot consumes only `/psci`, `/cpus`, `/timer`,
`/interrupt-controller`, `/memory`, `/chosen` — the set that was checked against the
stock tree on 2026-12-29 and found identical.

## 3. What Rockchip pairs with 6.1 on RK356x

| Component | Rockchip's 6.1-era pairing | Installed on this box | Gap |
|---|---|---|---|
| Kernel | `rockchip-linux/kernel` `develop-6.1`, 6.1.172 | stock 4.19.172 (2021-08) | — |
| U-Boot | `rockchip-linux/u-boot` `next-dev`, `VERSION=2017 PATCHLEVEL=09` (Makefile), HEAD `1c535d65` 2026-07-28 | `2017.09-gda9cccb-210610`, 2021-08-02 | ~5 years of commits, same generation |
| BL31 | `rkbin` `rk3568_bl31_v1.46.elf` (TF-A `v2.3-948`) | ≈`v1.23` (TF-A `v2.3-134`), 2021-05-26 | 23 releases, same TF-A base |
| BL32 | `rk3568_bl32_v2.18.bin` | OP-TEE `3.6.0-307` | 4 major OP-TEE releases |

Sources: `rockchip-linux/u-boot` `next-dev` `Makefile`; `rockchip-linux/rkbin`
`bin/rk35` listing and its commit history; `rockchip-linux/kernel` `develop-6.1`.
Checked 2026-12-31.

The consequence is the opposite of the working hypothesis: **Rockchip does not require a
newer bootloader generation for kernel 6.1 on RK356x.** Their 6.1 SDK runs on U-Boot
2017.09 and a TF-A 2.3 fork, the same two components this box runs. A search of their
U-Boot commit log for kernel-6.1-specific boot changes returns nothing — the hits are
peripheral and DTS syncs.

What has genuinely changed between 2021 and now is patch level, and no published
Rockchip note names a 6.1-critical U-Boot or BL31 fix. Treat "a specific patch fixed
6.1 support" as **UNCONFIRMED**: plausible, unproven, and not a reason to reflash a
boot-critical partition before a cheaper experiment is run.

### 3.1 How the Android partition path actually hands off

Relevant because it bounds what the loader can refuse. In `next-dev`,
`common/android_bootloader.c` boots through

```
do_bootm_states(NULL, 0, ARRAY_SIZE(bootm_args), bootm_args,
                BOOTM_STATE_START | BOOTM_STATE_FINDOS | BOOTM_STATE_FINDOTHER |
                BOOTM_STATE_LOADOS | … | BOOTM_STATE_OS_PREP |
                BOOTM_STATE_OS_FAKE_GO | BOOTM_STATE_OS_GO, &images, 1);
```

not through `do_booti`. So `cmd/booti.c`'s `booti_setup()` — the only code that reads
`image_size`, `text_offset` and flags bit 3, relocates the Image to a 2 MB boundary, and
reserves it in the LMB — **never runs on this path**. The audit in
[UBOOT_LOAD_PATH_AUDIT.md](../recovery/UBOOT_LOAD_PATH_AUDIT.md) reached the same
conclusion by disassembly ("the loader ignores v2 header addresses"), and this is the
source-level reason. The Image is executed wherever it was loaded, and U-Boot validates
nothing beyond the boot-image header and the FDT preparation step.

`booti_setup()` still matters for any future `booti`-style experiment, because of one
line: if `image_size == 0` it prints `Image lacks image_size field, assuming 16MiB` and
uses 16 MiB and `text_offset = 0x80000`. Rockchip's 6.1 `Image` declares
`image_size = 35,454,976` (33.81 MiB), so that path is well defined; a kernel built
without an `image_size` would be silently truncated by 18 MiB.

## 4. Ranked explanations for the power-off

The matrix in the evidence log is the constraint. The power-off occurs with the **stock
4.19 kernel** when only the device tree changes (`dtonly`, and B with a valid DTBO), and
with 6.1 kernels. The still screen occurs with 6.1 kernels and the **stock** tree. Two
symptoms, and only one of them tracks the kernel version, so they get separate rankings.

### 4.1 LED off (rails down)

**P1 — The kernel switches off a power domain or clock the board needs.**
`genpd_power_off_unused()` is a `late_initcall_sync` that queues a power-off for every
generic power domain with no attached consumer (`drivers/base/power/domain.c:1055`).
Rockchip's `pm_domains` driver registers each domain with the on/off state it observed
in the PMU (`drivers/soc/rockchip/pm_domains.c:1743`, `pm_genpd_init(..., !is_on)`), so a
tree that describes domains differently from the stock tree changes which of them the
kernel will shut down seconds into boot. Nothing panics; the rails simply go. Both
kernels do this, which matches the observation that the 4.19 kernel also powers off.

*Test that confirms or refutes it:* add `pd_ignore_unused clk_ignore_unused` to the
boot image `cmdline` and boot the failing artifact unchanged. `pd_ignore_unused`
(`drivers/base/power/domain.c:1026`) and `clk_ignore_unused` (`drivers/clk/clk.c:1452`)
are the two supported escape hatches and both log a warning when they take effect.
If the box stays alive, the mechanism is confirmed and the tree can then be bisected
domain by domain. If it still dies, the cause is earlier than `late_initcall`.

**P2 — A rail or IO-domain voltage is wrong for this board, and the PMIC's protection
trips.** This is the confirmed mechanism for image F: the vendor tree ran `vccio1/4/6`
at 3.3 V where the retail board is wired for 1.8 V, and the box lost power. The
project's own trees repoint those three to `vcc_1v8`, and the stock tree does the same,
so *that* instance is closed — but the class is not. `drivers/soc/rockchip/io-domain.c`
programs the SoC's level shifters from the supply voltage it reads; any domain,
`regulator-min/max-microvolt` range or `always-on` flag that differs from stock is a
candidate, and over-current protection on the PMIC produces exactly "LED off, no reboot".

*Test:* resolve every `io-domains` supply and every regulator constraint in the failing
tree against the stock tree, phandle by phandle, and list every difference before any
further boot. This is host-side and costs nothing.

**P3 — A regulator is disabled 30 s into boot.** `regulator_init_complete()` schedules
`regulator_late_cleanup` after `msecs_to_jiffies(30000)`
(`drivers/regulator/core.c:6652`), and the cleanup disables every regulator that is not
`always-on`, not `boot-on` and has no consumer. There is **no** `regulator_ignore_unused`
parameter in 6.1, so this cannot be switched off from the command line — it can only be
avoided by `regulator-always-on` in the tree.

*Test:* the time to power-off is the discriminator. Immediate (a few seconds) rules P3
out; about 30 s after hand-off implicates it. The log's "off-network for 400 s" does not
record when the LED went out, so this needs an operator with a stopwatch.

**P4 — The kernel calls `SYSTEM_OFF`.** `pm_power_off` is valid from PSCI probe onward,
but no early code path calls `kernel_power_off()` spontaneously: it needs a driver, a
`reboot(RB_POWER_OFF)` or `orderly_poweroff()`. `drivers/mfd/rk808.c:1534` only
*registers* handlers when the PMIC node carries `rockchip,system-power-controller`; a
handler is not a caller. This is therefore ranked low as a spontaneous cause, but it is
the only mechanism by which software can legitimately cut the rails, so it must be
excluded rather than dismissed.

*Test:* from the running stock Android, `reboot -p` (or the power menu). If the unit
does not power off when asked, `SYSTEM_OFF` is not implemented by this BL31 and P4 is
dead. If it does power off cleanly, P4 stays alive and the next step is to determine
whether any driver the failing tree enables reaches it.

**P5 — Secure/TEE conflict resets the SoC.** Writing into the region fenced off for
OP-TEE yields a bus abort that EL3 handles; the usual outcome is a reset, not a
power-off. The unit's TEE footprint is small — `0x0effff000`–`0x0efffffff`, 4 KiB per
[LIVE_DT_RECONCILIATION.md](../recovery/LIVE_DT_RECONCILIATION.md) §2.2 — and nothing
places a kernel there. Ranked last for LED-off; see 4.2 for where it belongs.

### 4.2 Still screen ("stayed in the bootloader")

Two mechanisms produce a static bootloader logo and nothing else, and **the current
record cannot separate them**:

**Q1 — U-Boot failed before the jump** and is sitting at its prompt. `BOOTM_STATE_OS_PREP`
includes `image_setup_libfdt()`, which resizes the FDT and injects `/memory`,
`/chosen/bootargs` and the Rockchip `sysmem` reservations; a failure there returns an
error, prints to UART2 and drops to the prompt. This is a loader-side failure that has
nothing to do with the kernel's version, and it is the only loader-side failure mode that
is plausible here, because nothing else on this path inspects the Image.

**Q2 — The kernel ran and died before it could change the display.** A hung kernel
leaves the bootloader's framebuffer untouched, so the screen is byte-identical to Q1.
The console is on UART2 at 1 500 000 baud and is not exposed, so "no output" is not an
observation.

## 5. Evidence that would separate "cannot hand off" from "faults and resets"

| Observation | Loader never jumped (Q1) | Kernel ran, died (Q2) | Kernel ran, hung (Q2′) |
|---|---|---|---|
| Screen | bootloader logo, static | bootloader logo, static | bootloader logo, static |
| SoC resets by itself | no | **yes**, at a repeatable interval | no |
| OTG port after the failure | **enumerates** (U-Boot fastboot alive) | dead, then re-enumerates on reset | dead |
| `ro.boot.bootreason` on the next Android boot | `bootloader` | `bootloader`/`kernel` depending on reset path | `bootloader` |
| pstore after the next boot | empty | empty (ramoops region not yet registered, or destroyed) | empty |
| Time from arming to the failure settling | seconds | seconds to ~60 s | never |

The OTG enumeration row is the cheap discriminator and has not been used. A U-Boot
sitting at its prompt with fastboot running answers on USB; a dead kernel does not. It
must be validated once against a known-good boot (stock recovery: port should go quiet
once the kernel takes over) and once against a known-failed boot, because the stock
loader's USB state at the prompt has not been measured — **UNCONFIRMED**.

The pstore row explains why ten attempts produced no log. `ramoops` is at physical
`0x110000`, which is *below* the first usable bank (`0x200000`) and inside the region the
loader stages itself in. A cold power-cycle — the only way out of a powered-off box —
therefore overwrites it before the next kernel can read it. No RAM-based channel can
survive these failures; only serial, the screen, or eMMC can.

## 6. Recommendation for the next device test

**Get a serial console on UART2.** The loader's own `bootargs` carry
`earlycon=uart8250,mmio32,0xfe660000` and `console=ttyFIQ0` at 1 500 000 baud, on
`uart2m0` = GPIO0 pin 24/25 (`/sys/kernel/debug/pinctrl` mapping recorded in
[LIVE_DT_RECONCILIATION.md](../recovery/LIVE_DT_RECONCILIATION.md)). A 3.3 V USB-TTL
adapter on those two pads converts every ambiguous result in the log into a readable
one, including the bootloader banner that answers §1 directly. Every other option below
is a workaround for not having it, and the workarounds have now cost more than the
adapter.

If no serial is available, in this order:

1. **`pd_ignore_unused clk_ignore_unused`** in the boot image `cmdline`, with the failing
   artifact otherwise unchanged (P1). One field, one boot, and it either stays alive or
   it does not. This is the highest information per unit of risk in the whole list.
2. **Resolve every IO-domain supply and regulator constraint against the stock tree on
   the host** (P2). No device time at all; do it before the next flash.
3. **Watch the OTG port during the attempt** to separate Q1 from Q2 (§5). Read-only on
   the host side.
4. Only if 1-3 leave the hand-off question open: a kernel that writes one canary block to
   the `cache` partition as its first init action, so that "the kernel reached userspace"
   survives a cold power-cycle. This is a write to the device, needs a variant with
   `CONFIG_MMC_BLOCK=y`, and should be treated under the same rules as any image write —
   `cache` is junk by definition and the verified backup exists. Not before 1-3.

Do not replace U-Boot or BL31 on the strength of the current evidence. Both live in the
boot-critical `uboot` FIT; §3 shows the installed pair is the same generation Rockchip
ships with 6.1, and no source names a 6.1-critical fix.

## 7. Read-only version identification from the running Android system

The answer is already in the backup (§1). Run this Friday to confirm the unit has not
diverged from it. Nothing is written to the box: `adb exec-out` streams the bytes to the
host, and no on-device tool is required.

```sh
# 1. root and the right partition
adb root
adb shell id                                    # expect uid=0(root)
adb shell 'readlink -f /dev/block/by-name/uboot'   # expect .../mmcblk2p1 (LBA 0x4000)
adb shell 'readlink -f /dev/block/by-name/trust'   # expect .../mmcblk2p2 (LBA 0x6000)

# 2. stream both partitions to the host (no writes on the device)
adb exec-out 'dd if=/dev/block/by-name/uboot bs=1M count=4' > uboot-live.img
adb exec-out 'dd if=/dev/block/by-name/trust bs=1M count=4' > trust-live.img

# 3. verify against the backup first: a mismatch invalidates everything below
sha256sum uboot-live.img    # expect b797a2d68ee7b6ba05cde4cc382354e199cf5d9bec2456a32117a7b3f039998c
sha256sum trust-live.img    # expect bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8 (4 MiB of zeros)

# 4. the three version strings, if the hashes matched
strings -a -n 6 uboot-live.img | grep -E 'U-Boot 2017|v2\.3\(\)|OP-TEE version|Built *:|bl3[12]-v'
strings -a -n 6 uboot-live.img | grep -E '^3\.[0-9]+\.[0-9]+-'     # OP-TEE release

# 5. structure, and which ATF payload the configuration selects
dtc -I dtb -O dts uboot-live.img 2>/dev/null | sed -n '/configurations/,/};/p'
dumpimage -T flat_dt -l uboot-live.img

# 6. one payload at a time, if a version string is ambiguous
dumpimage -T flat_dt -p 1 -o bl31-live.bin uboot-live.img && strings -a bl31-live.bin | grep -E 'v2\.3|Built'
```

Expected output, from the backup:

| Line | Value |
|---|---|
| U-Boot | `U-Boot 2017.09-gda9cccb-210610 #foxluo (Aug 02 2021 - 16:41:33 +0800)` |
| BL31 | `v2.3():v2.3-134-gc2d509965-dirty:xsf`, `Built : 17:48:06, May 26 2021` |
| BL32 | `3.6.0-307-g0b06ae94 #1 Fri May 7 01:52:27 UTC 2021` |
| FIT config | `conf` = `rk3568-evb`, `firmware = "atf-1"`, `loadables = "uboot","atf-2","atf-3","optee"` |

If the `uboot` hash differs from the backup, the partition has changed since 2026-12-22
and any version conclusion must come from the live bytes, not from this page.

## 8. Unconfirmed

- Whether the 6.1 kernel executes at all on this unit. No experiment in the record
  observes it directly; §5 lists what would.
- The identity of the `atf-2` and `atf-3` FIT payloads (8,192 and 7,360 bytes, no
  version string, not ELF).
- That the installed BL31 is exactly rkbin `rk3568_bl31_v1.23`. Inferred from a matching
  build date and commit count; no released binary was byte-compared.
- The PSCI version this BL31 reports. TF-A 2.3 implements 1.1, but no banner from this
  unit has been captured.
- Whether `SYSTEM_OFF` is implemented in this BL31 build (test: `reboot -p`).
- Whether the stock loader's USB port stays enumerated at a U-Boot prompt after a failed
  `bootm`, which is what makes the §5 discriminator usable.
- Whether any specific U-Boot/BL31 patch between 2021 and now is required for kernel 6.1.
  No source claims one; the generation is unchanged, which makes the claim unlikely but
  does not refute it.
- The time between hand-off and LED-off for any failing artifact. It decides P3 and has
  never been recorded.
