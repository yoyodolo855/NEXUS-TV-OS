# RK3566 Android 11: RAM boot readiness (T13)

**BLOCKED · hardware NOT TESTED · 2026-12-24.** No nonpersistent kernel boot method is established for this unit. This is a source review and decision checklist. It authorizes no reboot, transfer, probe or write. The candidate for further review is the **existing U-Boot's USB fastboot `boot` handler**, if present. Nonpersistent here means no persistent changes from mode entry through handoff, diagnostic execution, failure and return to stock. A RAM transfer alone establishes only where bytes arrived.

**Update 2026-12-25:** one live warm reboot validated stock ramoops capture (`console-ramoops-0` + `pmsg-ramoops-0`, [BOOT_LOG_CAPTURE.md](BOOT_LOG_CAPTURE.md)), and the repo DTB now compiles against pinned 6.1 with the live three-bank memory map, logo/LUT reservations and `ttyFIQ0` console contract ([LIVE_DT_RECONCILIATION.md](LIVE_DT_RECONCILIATION.md)). The fresh post-policy 6.1 diagnostic Image (`afe3d2f0…`) passed the resolved-config checker and QEMU PID 1/IDLE smoke, but its packed layout still fails the offline placement screen (**BLOCKED**). The hardware RAM-boot gate below remains **BLOCKED**: no host USB fastboot bridge or serial console was available, and stock 4.19 lacks `CONFIG_KEXEC`.

## Evidence and scope

- **CONFIRMED from repository records:** [inventory E4](../hardware/HARDWARE_INVENTORY.md) reports `orange`, `flash.locked=0`, verity enforcing. [Stored boot chain](../hardware/BOOT_CHAIN_ANALYSIS.md) contains U-Boot `2017.09-gda9cccb-210610`, SPL, TF-A and OP-TEE. The [non-A/B layout](../hardware/PARTITION_ANALYSIS.md) has a 64 MiB boot partition. Stock uses Android header v2, 2,048-byte pages, a gzip ramdisk, `second` containing RSCE `rk-kernel.dtb`, and an identical v2 DTB. Those facts establish neither the executing build nor its USB commands, security policy or tree selection.
- **INFERRED reference behavior only:** traced public Rockchip `u-boot` at [00fc4eee](https://github.com/rockchip-linux/u-boot/commit/00fc4eee1a7fa3322621b793248769723baa97c1), a June 2021 `next-dev` snapshot near the banner date. It is a different revision. All U-Boot links below refer to that snapshot. The RK3568 configuration illustrates the family; no matching production configuration or live environment is established. No device, private backup or build host was accessed for this review.

## Two different USB paths

**MaskROM loader download — `rkdeveloptool db` (RAM-ONLY class, approval required).** Rockchip [main.cpp, `download_boot`](https://github.com/rockchip-linux/rkdeveloptool/blob/304f073752fd25c854e1bcf05d8e7f925b1f4e14/main.cpp#L1763-L1826) checks for MaskROM and opens a loader package. [`CRKDevice::DownloadBoot`](https://github.com/rockchip-linux/rkdeveloptool/blob/304f073752fd25c854e1bcf05d8e7f925b1f4e14/RKDevice.cpp#L510-L579) sends entry groups 471 and 472 via vendor requests. This requires a compatible, trusted DDR initialization and USB loader package for the board and ROM policy. The host routine supplies no Android image parsing, DTB selection, initramfs setup or Linux handoff. Loader-mode enumeration would demonstrate a loader endpoint only. Its code can access storage. Neither a raw kernel nor `layout.img` is that package; no loader substitution is proposed.

**Bootloader fastboot — `fastboot boot` (RAM-ONLY class, approval required per run).** In the reference [USB gadget](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/drivers/usb/gadget/f_fastboot.c#L1583-L1640), download copies bytes into `CONFIG_FASTBOOT_BUF_ADDR` subject to `CONFIG_FASTBOOT_BUF_SIZE`. The separate [`boot` callback](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/drivers/usb/gadget/f_fastboot.c#L1714-L1733) sends `OKAY` **before** invoking `do_bootm` on that buffer and resets if it returns. Neither `OKAY` nor `Booting kernel..` proves execution. Android userspace fastbootd, RockUSB Loader and MaskROM are different endpoints. USB identity alone cannot prove the command exists or is permitted.

## Are the packer's addresses honored?

**Do not rely on them.** The [host packing lab](../../scripts/build/boot-layout-lab.sh) leaves addresses at tool defaults. Its [byte verifier](../../scripts/build/verify-boot-layout.py) expects kernel `0x10008000`, ramdisk `0x11000000`, second `0x10f00000`, tags `0x10000100` and DTB `0x11f00000`. These are fixture fields, not measured stock destinations.

1. [Command dispatch](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/cmd/bootm.c#L107-L110) calls [Rockchip `board_do_bootm`](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/arch/arm/mach-rockchip/board.c#L816-L861). With the board hook and Android image support compiled in, the two-argument invocation recognizes Android, reserves the source, starts at `kernel_addr_r − page_size`, separates components and calls `android_bootloader_boot_kernel`. Generic `bootm` behavior cannot establish this path.
2. [`android_image_get_kernel_addr`](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/common/image-android.c#L63-L96) treats `0x10008000` as a sentinel for **current header + page**, also used for an uncompressed Rockchip kernel with a nondefault field. That header may already have moved. [Compressed handling](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/common/image-android.c#L630-L746) can stage at `kernel_addr_c`, substitute `kernel_addr_r` for decompression and short-circuit separation for an in-place buffer. Prove the actual branch and component placement.
3. [Component loading](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/common/image-android.c#L329-L459) uses environment destinations including `ramdisk_addr_r` and `fdt_addr_r`. With `CONFIG_RKIMG_BOOTLOADER`, `IMG_RK_DTB` can call `rockchip_read_dtb_file`. [Separation and optional v2 ID check](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/common/image-android.c#L506-L572) are distinct from AVB. Matching both embedded trees and the header ID does not guarantee either tree wins over a preloaded or storage-derived tree, overlays or fixups. No literal second/tags/DTB placement guarantee follows.

**Concrete overlap check (reference only):** [defconfig](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/configs/rk3568_defconfig#L48-L49) stages at `0x00c00800`, limit `0x04000000`. With [environment defaults](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/include/configs/rk3568_common.h#L74-L81), an uncompressed kernel starts at `0x00a80000`, just `0x180800` bytes below the staged header. A larger kernel extends into the source. Reservation may reject this; the RAM copy path uses `memcpy`. [Board setup can change addresses](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/arch/arm/mach-rockchip/board.c#L268-L327). Neither the partition limit nor a successful download resolves overlap. Stop without a verified live memory map.

### Comparison to this unit's stored U-Boot (offline, 2026-12-24)

Separately from the source review, inspected the first U-Boot payload at byte `0xe00`, length `0x1218b0`, in the hash-verified stock FIT. Exact NUL-terminated assignments include `kernel_addr_r=0x00a80000`, `kernel_addr_c=0x04080000`, `fdt_addr_r=0x0a100000`, `ramdisk_addr_r=0x0a200000`. Strings include `fastboot`, `bootm`, `getvar:`, `download:`, `Booting kernel` and `rk-kernel.dtb`. These are stored strings only. They do not prove the active environment, a reachable handler, staging address, or the DTB source.

At that stored kernel address, the 35,956,744-byte baseline file alone spans `[0x00a80000, 0x02cca808)`. This intersects the reference download range starting at `0x00c00800`. This comparison excludes BSS, relocation and alignment. Do not try to resolve the uncertainty by changing the bootloader environment.

### ARM64 placement screen

Run `python3 -I -B scripts/build/check-boot-memory.py /path/to/layout.img` on the build host. This offline check intentionally exits **1 (blocked)** after reporting the two hypotheses, or **2** for malformed or unsupported inputs. It cannot authorize boot. It checks uncompressed ARM64 files in this board's Android v2 format only. It uses the larger of file and effective image size and treats touching ranges as disjoint.

The [ARM64 boot protocol](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/Documentation/arm64/booting.rst#L134-L139) requires the kernel at `text_offset` from a 2 MiB aligned base. With the stored `kernel_addr_r` unchanged, the stock `text_offset=0x80000` aligns, but the new baseline's `text_offset=0` fails. The baseline requires 36,962,304 bytes for the kernel, beyond its 35,956,744-byte file. Its hypothetical overlap with the staged 36,544,512-byte lab fixture is 35,387,392 bytes. The stock image also conflicts under the reference USB staging assumption. Normal stock boot from storage cannot validate this USB path.

The offline inventory summary can compare an already collected `iomem_root` Kernel code range to the stored default and stock offset. Masked or missing ranges stay unknown. A running kernel address may differ from initial placement due to relocation. Neither that address nor absence of a warning settles USB staging.

### Normalized diagnostic fixture (2026-12-24)

Both 2026-12-24 36,409,344-byte layouts have SHA-256 `4ace0e76643e7f770cb6503c7c0a9137be71ccb20048211a7825d03e5287dae7`.
The diagnostic Image declares `text_offset=0`, file size 35,821,576 and
effective size 36,831,232 bytes. Both modeled destinations fail base alignment.

- **Copy:** assuming a direct file copy from the reference staging address plus
  the 2,048-byte header page, source and destination share 34,244,616 bytes.
- **Reservation:** the effective kernel range intersects 35,256,320 bytes of
  the whole staged package if both remain live. This includes the header page
  and 1,009,656 bytes of extra kernel space beyond the file. These two overlap
  counts describe different lifetimes and must not be added together.
- **Literal fields:** the kernel covers all of `second`, the ramdisk and DTB.

The screen also checks the [DTB alignment](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/Documentation/arm64/booting.rst#L50-L53)
and a shared 1 GiB-aligned window of at most 32 GiB for kernel and initrd.
Neither check establishes usable DRAM or mapping attributes. The checker stays
in the existing offline Python parser: constant-size range arithmetic adds no
runtime code to the box or new dependencies. Tests cover touching and one-byte
overlaps, window boundaries and DTB alignment. No live addresses were measured.

### Live address measurements (2026-12-25, read-only ADB)

These replace the earlier guesses. All were read from the running stock system
as root; nothing was written, flashed or rebooted for them.

**Stored U-Boot environment** (`strings /dev/block/by-name/uboot`, matched to the
live `/proc/iomem` kernel origin): `kernel_addr_r=0x00a80000`,
`kernel_addr_c=0x04080000`, `kernel_addr_no_low_bl32_r=0x00280000`,
`fdt_addr_r=0x0a100000`, `ramdisk_addr_r=0x0a200000`. The live `Kernel code`
starts at `0x00280000`, matching `kernel_addr_no_low_bl32_r`, which shows the
strings describe the executing loader and are not stale.

**Stock `boot` partition header** (`unpack_bootimg`, SHA over the first MiB
`stock-boot-head.bin`): `ANDROID!`, header v2, page 2048,
kernel 31,318,024 @ `0x10008000`, ramdisk 822,484 @ `0x11000000`,
second 5,641,728 @ `0x10f00000`, tags `0x10000100`, dtb 108,583 @ `0x11f00000`.
The header addresses, not the U-Boot defaults, are what the stock boot used:
`/chosen/linux,initrd-start/end` decode to `[0x0a200000, 0x0a2c8cd4)` for the
ramdisk source staging and the header moves the components to `0x10f00000..`.

**Live `/proc/iomem` banks and reservations:** first bank
`00200000-083fffff`; main bank `09400000-efffffff`; high bank
`100000000-17fffffff`. In the main bank only `0a100000` (18,432 B),
`0a200000` (823,296 B), `10000000` (CMA, 8 MiB), `e9f00000` (DRM logo,
5,534,776 B), `eff00000`/`efff7000` (LUT/available) are reserved.
`MemTotal` 7,892,900 kB still double-counts the high bank.

**Why the existing fixture is BLOCKED (now exact):** the packed layout keeps
`kernel load address 0x10008000` and a 35,823,624-byte kernel, so the kernel
spans `0x10008000-0x12232008`. That crosses CMA `10000000-107fffff` (8,355,840
B), the header ramdisk `11000000`, second `10f00000` and dtb `11f00000`, and the
`text_offset=0` base `0x10008000` is not 2 MiB aligned (`0x14000000` would be).
The stock kernel was 31,318,024 bytes and fitted; the 6.1 diagnostic kernel is
4.5 MB larger, which is the whole conflict.

**Candidate relocation (host model only, not booted):** placing kernel
`0x14000000`, ramdisk `0x1a000000`, second `0x1b000000`, dtb `0x1c000000`
inside the main bank is 2 MiB aligned and overlaps no live reservation —
verified here by range arithmetic. It is **not** cleared to use: the packed
header, the loader's actual component handling, and relocation must still be
proven on hardware by the operator.

**Packed and screened (2026-12-25):** `boot-layout-lab.sh <kernel> <Image>
<ramdisk> <out> original relocated` emitted a 36,411,392-byte `layout.img`
SHA-256 `5b25daf737fbf30f1d66865ad098a7861f7bcb0bfc80ccc799315a5799849517`
declaring kernel `0x14000000`, ramdisk `0x1a000000`, second `0x1b000000`,
dtb `0x1c000000` (tags land at `0x14000000`; diagnostic boot passes no tags).
`check-boot-memory.py` now reads the declared addresses and printed
`PACKED PLACEMENT CLEAN` (exit 0) with zero literal conflicts, and
`smoke-packed.sh` verified all four payloads and reached PID 1/IDLE in QEMU.

**Superseded (2026-12-25):** the stored U-Boot does **not** read the v2 header
load addresses at all. See
[UBOOT_LOAD_PATH_AUDIT.md](UBOOT_LOAD_PATH_AUDIT.md). The "clean relocated
header" result above therefore proves only that the *artifact* is internally
consistent; it does **not** control where this board loads anything.
Placement follows the environment (`android_addr_r`, `ramdisk_addr_r`,
`fdt_addr_r`), and `android_addr_r` is unset in the default environment. Any
future placement screen must model that hypothesis instead.

### Post-policy diagnostic fixture (2026-12-25)

The fresh diagnostic Image (resolved config SHA-256
`afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`, Image
35,823,624 bytes SHA-256
`f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee`,
`text_offset=0`, effective size 36,831,232 bytes) packed with the pinned
262,243-byte ramdisk and the original FIQ lab DTB produced a 36,411,392-byte
`layout.img` SHA-256
`afa3e24dd850e40c49674e6d41be20b83cb7fb971acef9bb937fefcfac5aa0c4`
(`resource.img` `9221e572d389e0b02d17ecbe2e03fd7fba42069c19c26f92a20d258ac3f3f9c0`,
lab DTB `71ebb9b3621a9517ef98ff73dff4889879c14d8c41be0ad207cecaca30b40ef0`).
`check-boot-memory.py` again exited **1 (BLOCKED)**:

- **Copy:** reference staging overlap is 34,246,664 bytes.
- **Reservation:** effective kernel/staged-image overlap is 35,256,320 bytes.
- **Literal:** both bases fail 2 MiB alignment; the kernel overlaps `second` by
  159,744, ramdisk by 262,243, DTB by 158,519 and stock CMA by 8,355,840 bytes.
  The live measurements above explain why: `0x10008000` with a 35.8 MB kernel
  runs through CMA and the header ramdisk/second/dtb regions.

QEMU virt PID 1/IDLE passed for both raw and extracted payloads; no hardware
boot, transfer or write was attempted. Packing the same Image/ramdisk with the
`uart2` fallback profile produced a 36,411,392-byte `layout.img` SHA-256
`162166d7657095bbc4591b9687fb90a5457f4e2d2c6fa3d179c0b908627c5582`
(`resource.img` `1bd273f026cc118717cd0b357cb7365cefb93988e6f89d069879225782915794`,
lab DTB `54d71ae31db9cc2129cde45350e4a176a7e96a94a32caa5e07eaf4f31514ec1d`);
the checker again returned 1 (BLOCKED), with DTB overlap 158,571 bytes and the
other counts unchanged, and `smoke-packed.sh` passed (serial log SHA-256
`e00bb14d0090eac6ddb48d016cc79eab8457a0b9c3e990c5bf2594629472a5bc`). QEMU
does not exercise the UART2 device tree.

## Stock boot and connector evidence (2026-12-24 UTC)

Network ADB shell uid 2000: live `/chosen/linux,initrd-start` and `-end`
decode as `[0x0a200000, 0x0a2c8cd4)` (822,484 bytes). This agrees with
the [stock boot ramdisk length](../hardware/BOOT_CHAIN_ANALYSIS.md) and the
reference ramdisk destination. The chosen arguments report eMMC normal mode,
DTB/DTBO index zero, `ttyFIQ0` and early console MMIO `0xfe660000`.
The indices cannot distinguish the identical DTB copies. No USB handoff,
kernel destination, physical UART header or recovery transport is established.

Both `fe8a0000.usb2-phy` and `fe8b0000.usb2-phy` reported `USB=0`,
`USB-HOST=1`, `USB_VBUS_EN=1`. UDC state remained `not attached`. This is
stock software state, not a voltage measurement or physical port map. Avoid
powered host-to-host cables. No mode switch, USB transfer or reboot performed.

The offline placement screen compares both address hypotheses against all
three E6 memory banks and the four static stock reservation tuples (CMA,
ramoops, DRM logo and LUT). A region spanning a bank hole fails even if its
endpoints fall in RAM. Dynamic carveouts and handoff lifetimes are unknown.

### Diagnostic console (offline only)

The original lab tree keeps `ttyFIQ0` and disables UART2, while the reduced
kernel omits FIQ debugger. E6 and the compiled board tree both assign the FIQ
debugger and UART2 the same pin group (GPIO0 offsets 24 and 25, function 1),
serial ID 2 and debugger speed 1500000. Compare phandles within each tree only.
The pinned `8250_dw.c` reads the serial alias and `8250_core.c` uses its line
on Rockchip. The optional `uart2` packing profile checks the source mappings,
disables the debugger, enables UART2 and selects `ttyS2,1500000n8` in the lab
copy. Omitting the profile preserves the original packing experiment.

The DT cannot confirm the physical header, voltage, loader fixups, console
registration or usable output. QEMU uses PL011 and a different tree. Require
passive observation of stock startup before considering any board trial.

### Host-only lab isolation check

Both console profiles require the same 20 root paths for storage, wireless,
Ethernet, USB, SATA, PCIe and SPI in [lab-isolation.sh](../../scripts/build/lab-isolation.sh).
The helper checks exact paths before copying, so an addressed sibling cannot
stand in for a missing node. After packing, the lab verifies both embedded
copies against the normalized DTB and rechecks every required `status` on
that DTB. Each must contain exactly `disabled` followed by one NUL.

From the repository root with `dtc`, `fdtget` and `fdtput`, run the synthetic
test or check existing build VM artifacts offline (`LAB` is the layout output):

```bash
bash tests/build/test_lab_isolation.sh
bash scripts/build/lab-isolation.sh check "$LAB/rk-kernel.dtb"
```

To exercise the edits on the VM-built board DTB without packing, use a fresh copy:

```bash
scratch=$(mktemp -d)
bash scripts/build/lab-isolation.sh apply "$LAB/dt/rk3566-nexus-x88pro.dtb" "$scratch/lab.dtb"
bash scripts/build/lab-isolation.sh check "$scratch/lab.dtb"
```

An isolated `check` reads only the named DTB. The fixed list cannot detect
new controllers elsewhere or establish what the loader passes to Linux.
This check leaves the hardware gate blocked.

On 2026-12-24 it passed on both VM-built lab DTBs and on a fresh `apply`
copy of the VM-built board tree; the source board DTB stayed unchanged
(SHA-256 `bfc3942e81a016516a1f720d59fb8ec9233ae8ba86ae1c767933188904322144`).
Re-running the full `uart2` pack with the reduced diagnostic kernel and pinned
ramdisk reproduced `layout.img` SHA-256
`d27d0cfa4a1b9285b62b2b24cd2667b0670fb588fd1fc139473f4578a9f056d9`,
`resource.img` `1c68fcf699af5ee6245f8e9156724c3633e59b5fe9fddfbbcc72540082fd7ba4`
and `rk-kernel.dtb` `3b02f0a4e7acc2a3c0481ed6a19f5d5112e8b919187fd08585a5ebfe9fae05a6`.
Synthetic missing/ambiguous/tampered node tests passed locally and on the VM.

### Reduced profile result (2026-12-24)

The [reduced kernel](../../BUILD_HISTORY.md) passed the emulator smoke test.
Reference direct-copy overlap falls to 16,236,552 bytes; the effective kernel
still overlaps staging by 17,102,848 bytes. Both bases fail 2 MiB alignment.
Literal placement intersects second (159,744 bytes), ramdisk (262,243 bytes)
and stock CMA (8,355,840 bytes). **Placement remains blocked.**

`llvm-nm` found `dw8250_probe` and `pl011_probe` and no definitions for the
sampled `mmc_blk_probe`, `mmc_add_host`, `register_blkdev`, `usb_register_driver`,
`sock_register`, `pstore_register` or `watchdog_register_device`. Remaining
review includes linked RK808 RTC and OTP probes, RTC synchronization, enabled
OP-TEE, syscon reboot-mode and OTP nodes, and the final loader-modified tree.
Symbol presence alone cannot show that a driver probed or wrote anything.
Do not infer absence of persistent effects from this offline sample.

## Persistent effects to exclude

[E6](../hardware/HARDWARE_INVENTORY.md#stock-revisit-e6) also places the stock
DT's reusable `linux,cma` pool at `[0x10000000, 0x10800000)`. The literal
diagnostic kernel range intersects it by 8,355,840 bytes. Stock reports
`CmaTotal: 8192 kB` and the node has an `inactive` property. Treat this as
a conditional reservation conflict: neither the active pool address nor the
DT and reservations selected at a future handoff are established.

These are conditional source paths and review questions, **not observed writes on this unit**.

- **Entry and reset:** [reboot handlers](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/drivers/usb/gadget/f_fastboot.c#L552-L579) can write `boot-fastboot` or `boot-recovery` to the bootloader control block (BCB). [Mode selection](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/common/android_bootloader.c#L56-L120) distinguishes a RAM flag from consuming and clearing `bootonce-bootloader` on `misc`. The [saved misc inspection](BACKUP_RECORD.md#restore-test-2026-12-22-pass) records stale `boot-recovery` / `--wipe_all` at `0x4000`. Its interpretation depends on the active offset and recovery. Stop until resolved; do not clear it or try recovery as a probe.
- **Firmware state:** [board setup](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/arch/arm/mach-rockchip/board.c#L98-L135) can persist a generated LAN MAC. [FIT rollback protection](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/arch/arm/mach-rockchip/board.c#L934-L965) can write through Trusty. Even [AVB read callbacks](https://github.com/rockchip-linux/u-boot/blob/00fc4eee1a7fa3322621b793248769723baa97c1/lib/avb/libavb_user/avb_ops_user.c#L218-L307) can initialize rollback or lock state on certain TEE errors. Establish reachability, secure storage backend, environment saves, boot counters and failure handling for the actual build. A normal eMMC hash cannot rule out RPMB changes.
- **Payload and fallback:** a stock ramdisk, Android shutdown/startup, recovery, filesystem journal replay or watchdog fallback can write independently. Disabled nodes in a packaged DTB protect nothing before Linux or if a different tree is passed. A read-only root option alone is insufficient.

## Evidence required before reconsideration

All gates must close. Record dated, redacted evidence, build identifiers and hashes; any unknown keeps T13 blocked.

1. **Recovery:** verified accessible backups, proven board-specific recovery independent of Android, documented rollback and safe power/reset plan. [Backup record](BACKUP_RECORD.md): only `misc` write-back tested; `userdata` and RPMB excluded. [Loader and MaskROM restore](RESTORE_STOCK_FIRMWARE.md) remain untested. Resolve OTG port, power isolation, DRAM compatibility and recovery prerequisites first.
2. **Transport and policy:** matching firmware/configuration and approved passive UART evidence identifying active stages, safe entry/exit without BCB changes, bootloader fastboot identity (userspace false), `download` and `boot` support, actual transfer limit, Android v2 handler, image checks and permitted verification state. Require evidence for each, including error/reset paths. No unlock, verification changes or fallback to flashing.
3. **Image and memory:** record exact transferred bytes and SHA-256, full padded layout, ID, compression, effective arguments and DTB source. Check half-open ranges for staging, relocated header/kernel, decompression workspace/output, ramdisk, FDT growth, U-Boot, secure firmware and reserved memory against proven DRAM banks. Require safe alignment, available space and no conflicting live ranges.
4. **Isolation and observation:** review final DT after overlays, kernel drivers, built-in command line and minimal RAM-only `/init`. Exclude persistent storage access, normal Android init, mounts, networking, updates and automatic reboot. Require a verified passive serial console and distinct markers for candidate kernel, effective tree and diagnostic init, plus a bounded halt and approved return path. Plan independent write observation and before/after integrity checks; identical hashes alone miss transient writes.
5. **Authorization:** follow [engineering policy](../project/ENGINEERING_POLICY.md) and [backup gates](BACKUP_PLAN.md). Obtain separate maintainer approval for mode changes and each exact trial. Any possible persistent effect disqualifies the route as RAM-only. No speculative probes, loader swaps, environment saves, partition changes, lock or fuse operations.

If later evidence shows an unexpected mode, write, reset, timeout, missing marker, different DTB or integrity mismatch, stop further actions, preserve the log and follow only the preapproved recovery plan. Never infer support from a host layout pass, USB acknowledgement or return to stock.
