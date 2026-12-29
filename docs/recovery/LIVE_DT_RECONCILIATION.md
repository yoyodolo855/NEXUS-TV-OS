# Live DT vs repo DTS reconciliation (diagnostic RAM boot)

Status: **REVIEWED against the compiled 6.1 draft DTB · compiled only, NEVER BOOTED · no boot image built or flashed · no partition written.**
Date: 2026-12-25. Branch: `feature/phase4-host`.
Scope: reconcile the live stock device tree captured from this unit against
`device/nexus/rk3566_x88pro/dts/rk3566-nexus-x88pro.dts` as compiled with the
pinned Hardkernel 6.1 tree, and record what is still missing before a RAM-only
diagnostic kernel could use it.

The dated capture record (inputs, commands and hashes) is in
[EVIDENCE_LOG.md § 2026-12-25 live device tree and memory reconciliation](EVIDENCE_LOG.md#2026-12-25--live-device-tree-and-memory-reconciliation);
gate status and the RAM-boot conclusion are in
[RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md). This page records the
reconciliation itself.

## Inputs (not re-pulled)

| Input | Path | Class |
|---|---|---|
| Live decompiled DTS | `$WORKDIR/live/live.dts` | E5 live tree, after U-Boot fixups |
| Live raw FDT | `$WORKDIR/live/live.fdt` | same content, binary |
| Live `/proc/iomem` | `$WORKDIR/live/iomem.txt` | E6 runtime map |
| Repo DTS | `device/nexus/rk3566_x88pro/dts/rk3566-nexus-x88pro.dts` | SHA-256 `a80e9e85667514f97326b90138be7cba498c9c5ed8761b68a9fc4f52910dddf3` |
| Compiled 6.1 DTB | `scripts/build/build-nexus-dtb.sh` against Hardkernel `3d9a2eac47af7496d54715c33045d89e9a27213b` | 158,427 bytes, SHA-256 `96838dc9f11fa99d1511eea7db5f912b7bb97282ae60dc2471e8761283a00568`; PASS |
| Boot facts | `docs/android/KERNEL_BASE.md` | kernel/Image build context |
| RAM boot gates | `docs/recovery/RAM_BOOT_READINESS.md` | T13 decision checklist |
| Board facts | `docs/hardware/DEVICE_TREE_ANALYSIS.md`, `docs/hardware/HARDWARE_INVENTORY.md` | E5/E6 |

The live decompile is `dtc -I dtb -O dts` output, so all labels, numeric phandles
and `/memreserve/` entries are post-fixup. `dtc` 1.8.1 was used for inspection
only; nothing was written back to the device. The repo DTB is built from source
by `cpp` + `dtc 1.7.0 -@`; it is a host artifact and has not been booted.

The repo DTS is not standalone.
It includes `rk3566.dtsi` and `rk3568-android.dtsi` from the pinned 6.1 tree, and
those files supply `/chosen`, `/aliases`, `fiq-debugger`, the
`reserved-memory` container (`linux,cma`, `ramoops`) and the two labels
previously reported as unresolved. The comparisons below now use the compiled
DTB, not only the board file text.

## Summary table — current state after the board DTS patch

Gaps are ordered by whether they would stop a diagnostic boot. "Enumeration"
means the driver probes and the device appears in `/proc`/dmesg; it does not
assert that the peripheral works.

| # | Area | Live DT | Compiled 6.1 DTB from repo DTS | Effect on a diagnostic boot | Status |
|---|---|---|---|---|---|
| 1 | `/memory` node | Three banks, top `0x1_8000_0000` (plus zero padding) | Same three banks in `/memory/reg`; verified by the build script | Board 6 GiB geometry is stated explicitly, not the SoC template | **Resolved in DTB** (was blocker) |
| 2 | `fiq-debugger` + UART2 console | `fiq-debugger` okay on `serial-id = 2`, `uart2` disabled, 1.5 Mbaud | Same node inherited from `rk3568-android.dtsi`; verified in DTB | `console=ttyFIQ0` exists only if the kernel keeps `CONFIG_FIQ_DEBUGGER` + Rockchip FIQ driver; pinned 6.1 has the driver and `rockchip_defconfig` enables it | **Resolved for pinned 6.1 config** (was blocker) |
| 3 | `/chosen` | `bootargs` with `console=ttyFIQ0`, `earlycon=uart8250,mmio32,0xfe660000` | Minimal string `earlycon=uart8250,mmio32,0xfe660000 console=ttyFIQ0` inherited from dtsi; verified | Early console is available before `ttyFIQ0` registers | **Resolved in DTB** (was blocker) |
| 4 | `&mipi_csi2_hw` / `&dmc_fsp` labels | Not in stock 4.19 live tree | Both labels exist in 6.1 `rk356x.dtsi`: `mipi_csi2_hw` line 1623, `dmc_fsp` line 2316 | DTS compiles; overrides keep both disabled as intended | **Resolved** (was blocker) |
| 5 | `reserved-memory` | CMA, ramoops, drm-logo, drm-cubic-lut, disabled rknpu pool | CMA/ramoops inherited; board DTS sets logo `0xedf00000+0x547036` and LUT `0xeff00000+0x8000`; all verified in DTB | Diagnostic kernel will not allocate over live logo/LUT/ramoops/CMA ranges | **Resolved in DTB** (was high) |
| 6 | `aliases` (serial2, mmc2, ethernet1) | Full table | Inherited `rk3568-android.dtsi` table (`mmc2 = &sdhci`, etc.); `serial2` and `gpio2` verified by the build script | Stable console and `/dev/mmcblk*` naming | **Resolved** (inherited) |
| 7 | `sdhci` eMMC | `bus-width 8`, `supports-emmc`, `non-removable`, `okay` | `bus-width 8`, `supports-emmc`, `no-sd`/`no-sdio`, `non-removable`, `okay`; verified | eMMC enumerates via `non-removable` + `bus-width`; `supports-emmc` is kept for stock parity but 6.1 mmc core has no parser for it | **Resolved in DTB** (parity only) |
| 8 | `gmac1` + `mdio1` | RGMII, m1 pins, delays `0x4f/0x2d`, PHY@0, `local-mac-address` | Matches except **`local-mac-address` absent** (stock value redacted) | Ethernet enumerates identically; the bootloader/firmware supplies a MAC | Low, accepted |
| 9 | `usbdrd_dwc3` (OTG) | `dr_mode=otg`, `maximum-speed=high-speed`, `extcon`, 6 vendor quirks | Five supported quirks inherited from 6.1 dtsi; stock's `snps,xhci-trb-ent-quirk` is not parsed by 6.1 and is omitted; extra 6.1 dtsi quirks are present | OTG enumerates; one vendor-only 4.19 quirk is not applicable to 6.1 | Low, documented |
| 10 | `dmc` | `okay`, `auto-freq-en = 0`, `auto-min-freq` fixed | **`disabled`** (deliberate) | None for diagnostics; DDR stays at the loader-trained rate (safer) | None (intended) |

### Nodes or properties present in live but not in the compiled DTB

These are stock-vendor, debug-only or disabled items. Listed so each omission
or addition is explicit.

| Live item | Purpose | Treatment |
|---|---|---|
| `ddr_timing` | Stock DDR timing table for the vendor `dmc` driver | Omitted unless `dmc` is re-enabled (T29) |
| `rockchip_system_monitor` | Vendor system-status → DMC frequency | Already disabled on stock; omitted |
| `debug@fd904000`, `cspmu@fd90c000` | Vendor core debug/CPU PMU access | Omitted (mapping cores via SMC is not wanted in a diagnostic boot) |
| `skykirin_led` (`skykirin-ht1628`) | Front-panel display, bit-banged | Omitted (no 6.1 driver; documented D17) |
| `vcc_camera` | Demo-board camera rail, GPIO0_C5 | Omitted; confirm nothing else is on C5 (Q-DT2) |
| `rknpu_reserved: rknpu` in `reserved-memory` | Disabled 512 MiB `shared-dma-pool` (live `status = "disabled"`) | Omitted; disabled node reserves no memory. The 6.1 `rknpu` device itself stays disabled |
| `local-mac-address` on `gmac1` | Stock MAC (value redacted) | Omitted; firmware/U-Boot supplies a MAC |
| `snps,xhci-trb-ent-quirk` on `dwc3` | Vendor 4.19 OTG quirk | Omitted; not parsed anywhere in the pinned 6.1 `drivers/usb` tree |
| `ebc`, `eink`, `dsi0/1`, `edp`, `can*`, `nandc0`, `sata1/2`, `pcie2x1`, `sdmmc2` | Demo/unused peripherals | Left disabled |
| `nandc@fe330000` | SPI NAND controller | Disabled; **do not enable** (storage map in `bootargs`) |

The inverse difference also exists: 6.1 `rk3568-android.dtsi` adds a zero-size
`vendor-storage-rm@00000000` reservation (`reg = <0 0 0 0>`; live stock 4.19
does not have it). A zero-size region reserves nothing, so it is harmless.

## 1. Gaps, detail

### 1.1 `/memory` — resolved in the compiled DTB

Live (post-fixup) `/memory/reg`, decoded (`#address-cells = 2`, `#size-cells = 2`):

| Bank | Base | Size | End | Note |
|---|---|---|---|---|
| 1 | `0x00200000` | `0x08200000` (130 MiB) | `0x083fffff` | Leaves hole at `0x0`–`0x1fffff` (persistent_ram / FIQ) |
| 2 | `0x09400000` | `0xe6c00000` (3.605 GiB) | `0x0efffffff` | Gap `0x08400000`–`0x093fffff` reserved |
| 3 | `0x100000000` | `0x80000000` (2.000 GiB) | `0x17fffffff` | Above-4 GiB bank |
| — | `0x00000000` ×4 | `0x0` | — | Zero-size padding entry, ignored |

**Top of mapped DRAM is `0x1_8000_0000`.** The 6.1 dtsi chain has no `/memory`
node, so the board DTS now states the three live banks explicitly, and
`scripts/build/build-nexus-dtb.sh` rejects a DTB whose `/memory/reg` differs.
The compiled DTB matches live for the three real banks; the trailing all-zero
entry is omitted because it describes no memory.

### 1.2 Serial console: `ttyFIQ0` is UART2, not UART0

This was the most likely place to lose the console, and it now depends on a
kernel-configuration condition rather than a DTB gap.

- Live `fiq-debugger`: `rockchip,serial-id = <2>`, `rockchip,baudrate = <0x16e360>`
  (=1,500,000), IRQ `0xfc` mode 1, `pinctrl-0` → `uart2m0-xfer`, `status = "okay"`.
- Live `uart2` is `status = "disabled"`. The Rockchip FIQ debugger owns the port
  and the `console=ttyFIQ0` device is created by the vendor driver.
- Console pins are `uart2m0` = GPIO0 pin 24 / 25, mux 1, pull-down: **RK_PC0 / RK_PC1**.
- `earlycon=uart8250,mmio32,0xfe660000` matches UART2 (`reg = 0xfe660000`, len 0x100).

The repo DTS inherits the identical node, alias and console bootargs from
`rk3568-android.dtsi`, so their values are identical to live and the build
script checks them. The earlier concern about "mainline-style 6.1" was valid
for mainline Linux but not for the pinned target tree: Hardkernel 6.1 carries
`drivers/soc/rockchip/fiq_debugger/` (compatible `rockchip,fiq-debugger`), and
`arch/arm64/configs/rockchip_defconfig` enables `CONFIG_FIQ_DEBUGGER`,
`CONFIG_FIQ_DEBUGGER_NO_SLEEP`, `CONFIG_FIQ_DEBUGGER_CONSOLE`,
`CONFIG_FIQ_DEBUGGER_CONSOLE_DEFAULT_ENABLE` and
`CONFIG_FIQ_DEBUGGER_TRUST_ZONE` (lines 953–957). The diagnostic kernel build
uses `rockchip_defconfig`, and `kernel/configs/diagnostic.config` now
explicitly pins all five FIQ debugger settings (plus `ROCKCHIP_FIQ_DEBUGGER`).
`scripts/build/check-x88-config.py --diagnostic`, invoked by
`build-diagnostic-kernel.sh` before and after compilation, also requires
`ttyFIQ0`, PSTORE/ramoops, `CONFIG_KEXEC=y` and `CONFIG_NETCONSOLE=y` while
forbidding `KEXEC_FILE`, `CRASH_DUMP`, `NETCONSOLE_DYNAMIC` and block access.
The recorded 2026-12-25 VM build passes this checker before and after
compilation and records resolved config SHA-256
`afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`
(Image 35,823,624 bytes, SHA-256
`f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee`);
QEMU reached PID 1 and IDLE. Physical boot remains untested.

Two fallback / validation notes:

1. **`earlycon` only** — the MMIO early console at `0xfe660000` is mainline and
   needs no DT node beyond `chosen/bootargs`; it shows the earliest crash.
2. **`console=ttyS2`** — if a derived profile disables FIQ (for example the
   host-only `kernel/configs/isolated-off.txt` experiment), use
   `scripts/build/diagnostic-console.sh` on a *copy* of the lab DTB. It requires
   `serial2`, `uart2` disabled, `fiq-debugger` okay, the pinctrl handle and the
   exact `chosen/bootargs`; the compiled repo DTB satisfies all of those
   (exercised by `tests/build/test_build_guards.sh`).

### 1.3 `/chosen`

Live `bootargs` (the parts that matter here, verbatim from the decompile):

```
console=ttyFIQ0
earlycon=uart8250,mmio32,0xfe660000
androidboot.console=ttyFIQ0
storagemedia=emmc androidboot.storagemedia=emmc
androidboot.boot_devices=fe310000.sdhci,fe330000.nandc
```

Also `/memreserve 0x0a100000 0x1b000` and `/memreserve 0x0a200000 0xc8cd4` (DTB
staging and ramdisk, U-Boot fixups) and `chosen/linux,initrd-start/end` =
`[0x0a200000, 0x0a2c8cd4)`. These are U-Boot-provided; do not hard-code them in
the repo DTS. A diagnostic kernel needs its own bootargs (early console, no
Android init, no verity) supplied at handoff, not from this file. The repo DTB
contains the minimal diagnostic console string from `rk3568-android.dtsi`, as
checked by the build script.

### 1.4 Ethernet (`gmac1`)

The board-specific values in the repo DTS are **correct and complete** against live:

| Property | Live | Repo | Match |
|---|---|---|---|
| `phy-mode` | `rgmii` | `rgmii` | yes |
| `clock_in_out` | `input` | `input` | yes |
| `tx_delay` / `rx_delay` | `0x4f` / `0x2d` | `0x4f` / `0x2d` | yes |
| reset GPIO | `0x6d 0x12 0x01` = GPIO4_C2 low | `gpio4 RK_PC2 ACTIVE_LOW` | yes |
| reset delays | `<0 0x4e20 0x186a0>` | `<0 20000 100000>` | yes |
| pin groups | `gmac1m1_*` ×6 | `gmac1m1_*` ×6 | yes (verified all six against `rockchip,pins`) |
| clock parents | `SCLK_GMAC1_RGMII_SPEED`, `&gmac1_clkin` | same | yes |
| PHY | `phy@0`, `ethernet-phy-ieee802.3-c22` | same | yes |
| `local-mac-address` | present (value redacted) | absent | **differs** |

`gmac1m1_rgmii_bus` reaches GPIO3 pins 30/31, i.e. it uses the vccio5 (3.3 V) domain pins
as well as GPIO4. The live `pmu_io_domains` are pmuio1/2 + vccio3/5/7 = 3.3 V and
vccio1/4/6 = 1.8 V, which the repo copies exactly. **No change needed for the pin muxes
to be electrically safe.**

### 1.5 USB OTG (`dwc3@fcc00000`)

| Property | Live | Compiled 6.1 DTB | Match |
|---|---|---|---|
| `dr_mode` | `otg` | `otg` | yes |
| `maximum-speed` | `high-speed` | `high-speed` | yes |
| `extcon` | `<usb2phy0>` | `<usb2phy0>` | yes |
| phy | `usb2-phy` only | `usb2-phy` only (from 6.1 dtsi) | yes |
| `snps,dis_enblslpm_quirk` | present | present (inherited `rk356x.dtsi`) | yes |
| `snps,dis-u2-freeclk-exists-quirk` | present | present (inherited) | yes |
| `snps,dis-del-phy-power-chg-quirk` | present | present (inherited) | yes |
| `snps,dis-tx-ipgap-linecheck-quirk` | present | present (inherited) | yes |
| `snps,dis_u2_susphy_quirk` | present | present (inherited `rk3566.dtsi`) | yes |
| `snps,xhci-trb-ent-quirk` | present | **absent** — vendor 4.19 only | differs, no 6.1 parser |
| extra 6.1 dtsi quirks | absent | `dis-u1-entry`, `dis-u2-entry`, `dis_rxdet_inp3`, `loa-filter-en`, `parkmode-disable-hs/ss`, `quirk-skip-phy-init`, `usb2-lpm-disable` | newer 6.1 additions |
| VBUS | `vcc5v0_otg` on GPIO0_C6 | same | yes |
| parent `usbdrd30` | `okay` | `okay` | yes |

The build script verifies the five supported quirks and two board values.
`snps,xhci-trb-ent-quirk` was searched across the pinned 6.1 `drivers/usb` and
`include` trees and has no parser there; it is an out-of-tree vendor 4.19
property. Unknown DT properties are ignored by the 6.1 driver, but adding a
dead property would overstate parity, so it is deliberately omitted and
recorded in the DTS comment.

### 1.6 eMMC (`sdhci@fe310000`)

| Property | Live | Repo | Match |
|---|---|---|---|
| `bus-width` | 8 | 8 | yes |
| `non-removable` | yes | yes | positive |
| `supports-emmc` | yes | now present | yes (parity only) |
| `no-sd` / `no-sdio` | absent | present | harmless difference |
| `status` | `okay` | `okay` | yes |
| assigned clocks | from dtsi | from dtsi | — |

`supports-emmc` was added to the board node and is checked in the compiled DTB.
It is a stock/Rockchip convention; the pinned 6.1 `drivers/mmc` tree has no
parser for this property, and `no-mmc` is not set, so enumeration still relies
on `non-removable` plus `bus-width = <8>`. Keeping the property is harmless and
preserves stock document parity.

### 1.7 Labels `&mipi_csi2_hw` and `&dmc_fsp` — resolved

Both labels exist in the pinned Hardkernel 6.1 `rk356x.dtsi`:

| Repo label | 6.1 definition | Compiled result |
|---|---|---|
| `mipi_csi2_hw` | `rk356x.dtsi:1623`, `mipi-csi2-hw@fdfb0000` (also referenced at `rk356x.dtsi:409`) | node present, `status = "disabled"` |
| `dmc_fsp` | `rk356x.dtsi:2316`, `dmc-fsp` | node present, `status = "disabled"` |

The labels are absent from the stock 4.19 live tree because that tree is an
older BSP, not because the repo DTS is malformed. `cpp` + `dtc` resolves all
labels and compiles the board file without an unresolved-label failure.

## 2. Memory and reserved-memory vs `iomem.txt`

### 2.1 DRAM size — the 8 GB claim is contradicted by the live map

An earlier assumption reported 8 GB of DRAM. The live data does **not** support that. Summing the
three banks gives `0x16ee00000` = **5.732 GiB usable / 6.0 GiB physical**, with the top of
DRAM at `0x1_8000_0000`. Live `/proc/meminfo` (`MemTotal` 7,887,496 kB) exceeds
managed RAM by exactly 2,097,152 kB because the vendor accounting double-counts
the >4 GiB bank; the kernel boot log reports `Memory: 5785448K/6010880K available`.
`HARDWARE_INVENTORY.md` already resolved this to **6 GiB, INFERRED (strong)** from
the DT map, the kernel boot map, `/proc/zoneinfo` present pages (6,010,880 KiB),
CommitLimit, GPU heap and the firmware name (`...6g`). The seller's "8 GB" is
REPORTED and contradicted.

A diagnostic kernel must therefore be told the **6 GiB** geometry in §1.1. Telling it
8 GiB would map non-existent DRAM above `0x1_8000_0000`; that is the fastest way to a
silent crash with no console. If physical 8 GiB is ever confirmed by chip markings or a
DDR banner, `DDR3_speed_bin = 0x15` (live `ddr_timing`) and the `dmc` table would also
need revisiting — out of scope here.

### 2.2 Static reserved regions — all inside declared RAM, all must be avoided

| Region | Range | Size | Live reserved-memory | Compiled DTB | In `iomem.txt`? |
|---|---|---|---|---|---|
| ramoops | `0x000110000`–`0x0001fffff` | 960 KiB | yes (`ramoops@110000`) | yes, same reg/sizes | inside bank 1, not separately listed (kernel-internal) |
| CMA (`linux,cma`) | `0x010000000`–`0x0107fffff` | 8 MiB | yes | yes, same reg | yes, `reserved` |
| drm-logo | `0x0edf00000`–`0x0ee447035` | 5,404 KiB | yes | **yes, fixed in board DTS** | yes, merged into `0x0e9f00000`–`0x0ee447fff` |
| drm-cubic-lut | `0x0eff00000`–`0x0eff07fff` | 32 KiB | yes | **yes, fixed in board DTS** | yes |
| dyndbg | `0x0efff7000`–`0x0efffefff` | 32 KiB | no (runtime) | no (runtime) | yes |
| OP-TEE / ATF | `0x0effff000`–`0x0efffffff` | 4 KiB | no | no | yes |
| rknpu pool | 512 MiB, live `status="disabled"` | — | declared but disabled | omitted, device disabled | absent (correct) |
| vendor-storage-rm | `reg = 0` | 0 | absent (stock 4.19) | present zero-size (6.1 dtsi) | absent |

The `0x0e9f00000`–`0x0ee447fff` block in `iomem.txt` is larger than the logo range
(≥ `0xe9f00000`), indicating additional kernel/ION carves at runtime. Conservative rule
for a diagnostic kernel: **treat `0x0e9f00000`–`0x0efffffff` (≈72 MiB) as do-not-use.**
The ramoops, logo and LUT nodes have no `no-map` property (matching live), so the kernel
reserves them as normal memory and pstore persistence semantics match stock; the
ability to survive a cold power cycle remains untested.

### 2.3 The diagnostic kernel must avoid (address map)

**Do not place kernel, initrd, FDT or DMA buffers in any of these:**

| Range | Reason |
|---|---|
| `0x00000000`–`0x001fffff` | persistent_ram (3 regions) — pstore/FIQ buffers |
| `0x00280000`–`0x0228bfff` | stock kernel code/data — irrelevant after handoff, but ramoops at `0x110000` is inside this band |
| `0x0a100000`–`0x0a2c8cd4` | U-Boot DTB (`0xa100000`) and ramdisk (`0xa200000`, 803 KiB) staging |
| `0x010000000`–`0x0107fffff` | CMA |
| `0x0e9f00000`–`0x0efffffff` | drm-logo, LUT, dyndbg, OP-TEE |
| `0x10000000` (in the repo's lab fixtures) | avoided by the CMA overlap above |
| `0x179000000`–`0x17fffffff` | top of bank 3: ~152 MiB of carves/IOMMU/firmware |
| Entire hole `0x08400000`–`0x093fffff` and other regions above `0x180000000` | not RAM |

Safest placement window
for a diagnostic image, clear of all of the above:
`0x03000000`–`0x08000000` (bank 1 tail) or `0x0c000000`–`0x0e000000` (bank 2 early), and
anything below `0x160000000` in bank 3 away from `0x179000000`. Re-verify on the host with
`scripts/build/check-boot-memory.py` before any handoff; that checker already encodes the
static reservations and fails a range that spans a bank hole. The placement that applies
is the environment hypothesis, supplied with `--env-addr android_addr_r=… (and
ramdisk_addr_r=…, fdt_addr_r=…)`; without `android_addr_r` the screen exits 1
(UNDETERMINED), and the literal (header) and reference (U-Boot default) lines are
comparison output only. See
[RAM_BOOT_READINESS.md § Offline placement screen](RAM_BOOT_READINESS.md#offline-placement-screen).
No relocation is authorized by this page.

## 3. Patch status for the repo DTS

P0 = required before a diagnostic DTB can be built; P1 = required for the
peripherals named in the diagnostic goal; P2 = parity/accuracy.

| Pri | Change | Status / evidence |
|---|---|---|
| **P0-1** | Resolve `&mipi_csi2_hw` and `&dmc_fsp` | **Done.** Both labels exist in pinned 6.1 `rk356x.dtsi` (1623, 2316); DTS compiles |
| **P0-2** | Add `/memory` node with the three live banks | **Done.** Explicit in board DTS; verified `/memory/reg` in compiled DTB and guarded by build script |
| **P0-3** | Ensure `reserved-memory` declares ramoops, CMA, drm-logo, drm-cubic-lut | **Done.** CMA/ramoops inherited from `rk3568-android.dtsi`; logo/LUT regs set in board DTS; all verified in compiled DTB. Disabled rknpu pool omitted |
| **P0-4** | Ensure `chosen` has `earlycon=uart8250,mmio32,0xfe660000` | **Done.** Inherited from `rk3568-android.dtsi`; verified with `console=ttyFIQ0` in compiled DTB |
| **P1-5** | `fiq-debugger` node and UART2 pinctrl contract | **Done.** Inherited; compiled DTB passes `diagnostic-console.sh` contract in tests. Kernel config must keep FIQ enabled (pinned 6.1 `rockchip_defconfig` does; diagnostic fragment does not disable it) |
| **P1-6** | `aliases` (`serial2`, `mmc2`, `ethernet1`, GPIOs) | **Done.** Inherited from `rk3568-android.dtsi`; `serial2`/`gpio2` checked in compiled DTB |
| **P1-7** | Add `supports-emmc` | **Done.** Added to `&sdhci`; checked in compiled DTB (parity only in 6.1) |
| **P1-8** | Five supported live `snps,*` quirks | **Done (inherited).** Present in compiled DTB from `rk356x.dtsi`/`rk3566.dtsi`; verified by build script. `snps,xhci-trb-ent-quirk` is vendor-only and has no 6.1 parser; documented omission |
| **P2-9** | Decide on `local-mac-address` | Open, low; stock value redacted, firmware supplies MAC |
| **P2-10** | Document that `&dmc` stays disabled | Done in DTS comment; compiled DTB has `status = "disabled"`, guarded |
| **P2-11** | Keep `vcc_camera` omission (Q-DT2) and `skykirin_led` omission explicit | Documented; no change |

None of these touch a boot partition. All are edits to tracked source files in
the working tree.

## 4. Is the repo DTS ready for a RAM diagnostic boot?

**The static DTB requirements are now satisfied; a boot is still NOT TESTED
and the hardware path remains blocked.**

- The DTS **compiles** against pinned Hardkernel 6.1 (`3d9a2eac…`), and the
  compiled DTB contains the 6 GiB memory map, reserved ranges, `chosen`
  console, `fiq-debugger`, aliases, eMMC identity and supported OTG quirks.
  The build script rejects DTBs with wrong memory/reserved geometry, console
  ownership, IO-domain voltages or disabled-state mistakes.
- The earlier blockers (unresolved labels, missing `/memory`, missing console
  nodes, missing reserved-memory) were artifacts of comparing the board DTS
  against the stock 4.19 live tree without including the 6.1 dtsi chain, plus
  genuinely missing `/memory`, logo/LUT reservations and `supports-emmc` that
  are now fixed.
- **Config precondition:** the diagnostic kernel must retain `CONFIG_FIQ_DEBUGGER`
  and `CONFIG_FIQ_DEBUGGER_CONSOLE`, or the DTB's `console=ttyFIQ0` will not
  produce a console (earlycon still gives early output). The pinned 6.1
  `rockchip_defconfig` enables them, `kernel/configs/diagnostic.config`
  explicitly pins them, and `check-x88-config.py --diagnostic` rejects a
  resolved diagnostic config that drifts. The fresh 2026-12-25 VM build
  passed the checker before and after compilation and recorded resolved
  config SHA-256
  `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9` and
  Image SHA-256
  `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee`.
  QEMU reached PID 1/IDLE; physical boot is still untested.
- **Remaining gates are not DT gaps:** hardware RAM-boot path (no USB fastboot
  host bridge or serial console has been available; the stock kernel lacks
  `CONFIG_KEXEC`), a cleared boot-memory placement, and actual runtime
  validation of the 6.1 DTB (UART, pstore/ramoops, cold-cycle persistence,
  recovery return). The placement situation is stated once in
  [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md); do not represent a compiled DTB
  as a successful boot.

What is **already correct and should not be changed**: all IO-domain voltages,
the gmac1 board timing/pin values, the USB VBUS rails, the eMMC bus
width/removability, the 1.8 V sDHCI-capable pin domains, and the deliberate
`dmc`/`rknpu` disablement.

## 5. Action items

Completed on `feature/phase4-host` (uncommitted working-tree edits at time of
review; see git log for commit):

1. [x] Resolve `&mipi_csi2_hw` and `&dmc_fsp` against pinned 6.1
      (`rk356x.dtsi:1623`, `:2316`); DTS compiles.
2. [x] Add `/memory` three-bank geometry to the board DTS.
3. [x] Set drm-logo and drm-cubic-lut reserved-memory regs from live; verify
      inherited CMA/ramoops/chosen/fiq-debugger/aliases.
4. [x] Add `supports-emmc`; verify inherited OTG quirks and document the
      vendor-only `snps,xhci-trb-ent-quirk` omission.
5. [x] Build with `scripts/build/build-nexus-dtb.sh <hardkernel-checkout> <out>`
      (DTB SHA-256 `96838dc9f11fa99d1511eea7db5f912b7bb97282ae60dc2471e8761283a00568`)
      and enforce the reviewed values in the script and its guarded test.
6. [x] Exercise the `diagnostic-console.sh` UART2 fallback contract against the
      compiled DTB via `tests/build/test_build_guards.sh`.
7. [x] Rebuild the 6.1 diagnostic kernel under the `--diagnostic` policy and
      record the resolved `.config` (SHA-256
      `afe3d2f06da48a918bce8c68eae8b97d8f8c72049e561cd4c3982e6b42567bc9`),
      Image (35,823,624 bytes, SHA-256
      `f6d334173dd6ab4bf758cdcbf52476ee6704dcc41c746e86f59cafe98910e4ee`)
      and QEMU PID 1/IDLE smoke. Keep `earlycon` as the no-FIQ fallback.

Still open:

8. [ ] Obtain `android_addr_r` and re-run `scripts/build/check-boot-memory.py`
      with `--env-addr` for the candidate layout; without that value the screen
      is UNDETERMINED. No boot transfer without owner risk acceptance.
9. [ ] Establish a hardware handoff path (Route A requires a human operator
      with PC + USB cable; Route B is impossible on stock 4.19 because
      `CONFIG_KEXEC` is absent). Capture UART/pstore on the actual diagnostic
      boot; cold power-cycle pstore persistence stays unverified.
10. [ ] Decide whether to store a per-unit `local-mac-address` (redacted in this
       repo) or leave MAC assignment to firmware.
11. [ ] Do not flash or write any persistent partition; see
       [CABLE_RAM_BOOT_PROCEDURE.md](CABLE_RAM_BOOT_PROCEDURE.md).

Evidence class: live rows are CONFIRMED as live DT / `/proc/iomem` content from
the saved capture; 6.1 rows are CONFIRMED as host compile output from source at
the pinned commit. Nothing was measured electrically or booted; no device
access was performed while producing this document.

## Three different device trees, and why conflating them wastes time

This project has now used three distinct forms of this board's device tree, and they
are not interchangeable. Keeping them apart matters because a wrong DTB is one of
the live hypotheses for why the diagnostic artifact does not boot.

| Form | Where it comes from | What it proves |
|---|---|---|
| **Compiled from our DTS** (`device/nexus/rk3566_x88pro/dts/`) | built with the 6.1 tree | what we *intend* to pass; never executed on this silicon |
| **Firmware DTB** (`stock.dtb`, 108,583 bytes) | extracted from the `second` component of the backup's `boot` image | the tree the stock kernel was given at *that* boot |
| **Live FDT** (`/sys/firmware/fdt`) | readable from the running system over ADB | the tree the loader actually passed to the running kernel, **including any loader fixups** |

The distinction is not academic: the loader merges its own command line and may fix
up properties before handing the tree over, so the live FDT can differ from the file
stored in the image. When asking "would our kernel boot with the tree this board
really uses", only the live FDT answers it.

Extraction, read-only, no root required:

```sh
adb exec-out cat /sys/firmware/fdt > runtime.dtb
dtc -I dtb -O dts -o runtime.dts runtime.dtb   # validate before use
```

`/proc/device-tree` and `/sys/firmware/devicetree/base` are *filesystem views* of
the same tree, not a DTB file; copying the directory does not produce a valid blob.

**Status of the live FDT on this project: NOT YET EXTRACTED.** It is the next input
worth having, and the box was offline when this was written.
