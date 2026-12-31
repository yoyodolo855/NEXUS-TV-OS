# Power-relevant differences between this box's stock device tree and Rockchip's 6.1 vendor tree

Date: 2026-12-31. Method: both DTBs parsed directly from the binary FDT format, with
phandles resolved to node paths. Only power-relevant properties were compared, because a
whole-tree comparison is dominated by noise: phandle numbers differ between any two
builds even when the hardware description is identical, and a naive resolver will
"translate" ordinary integers into unrelated node paths. The first attempt at this
produced 1023 spurious differences; the numbers below come from the narrowed scan.

Inputs:
- `stock.dtb` — read from the running unit (Linux 4.19.172, Android 11). **Ground truth
  for this hardware**, because this tree boots.
- `rk3566-box-demo-v10.dtb` — Rockchip's 6.1 tree, from `develop-6.1` in
  `github.com/rockchip-linux/kernel`.

## Result: 14 power-related value differences

Only one of them is a real defect of the vendor tree for this board, and it has already
been corrected without success (image G).

### 1. IO voltage domains — real, corrected, insufficient

| Property | Stock 4.19 (this box) | Vendor 6.1 |
|---|---|---|
| `vccio1-supply` | `vcc_1v8` | `vcc_3v3` |
| `vccio4-supply` | `vcc_1v8` | `vcc_3v3` |
| `vccio6-supply` | `vcc_1v8` | `vcc_3v3` |
| `pmuio1-supply` | `vcc_3v3` | **absent** |
| `pmuio2-supply` | `vcc_3v3` | `vcc_3v3` |

The three 1.8 V domains are the serious one: the vendor tree would drive them at 3.3 V.
This was corrected in image G (`1a5f4559…`), and **the box still lost power**, so it is
necessary to fix but not the cause of the failure being chased.

`pmuio1-supply` being absent in the 6.1 tree is worth noting separately: the 4.19 tree
declares it `vcc_3v3`. An absent supply means the driver leaves that domain as the
bootloader set it, which is not a power-off cause, but it does mean the two trees do not
describe identical hardware.

### 2. The rest are renames, not faults

The remaining differences fall into two groups that the path-matching exposes but does
not distinguish:

- **Paths that exist only in the 4.19 tree**, which on inspection are the same hardware
  under a different node name or nesting in 6.1: `power-management@fdd90000/power-controller`,
  `watchdog@fe600000`, `sdhci@fe310000`, `sfc@fe300000`, `usbdrd/dwc3@fcc00000`,
  `usbhost/dwc3@fd000000`, `i2c@fe5c0000/hym8563@51` (the RTC), `skykirin_led`.
- **`status` differences** on peripherals that are simply enabled in one tree and
  disabled in the other: `sata@fc800000` (disabled in 4.19, okay in 6.1), `i2c@fe5c0000`
  (okay in 4.19, disabled in 6.1), the MIPI D-PHYs, the two camera sensors.

Neither group can power a board off. Enabling a peripheral that is not populated
(`sata@fc800000`) can only fail a probe, and a renamed node is still found by its
compatible string.

Regulator GPIO differences (`vcc5v0-host-regulator`, `vcc5v0-otg-regulator`,
`vcc-camera-regulator`) are phandle renumbering only: the pin numbers are identical
(0x06 and 0x16) on both sides.

## What this leaves

The device tree is **not** a plausible explanation for the remaining failure. After
correcting the one real defect (IO voltages), a 6.1 kernel still powers the board off,
and no other power-relevant difference between the boards' trees is capable of doing
that.

The surviving hypothesis is the one the evidence has been pointing at for several tests:
**the stock U-Boot and ATF, from a 4.19-era Android 11 image, cannot hand off to a 6.1
kernel.** That is a different problem from packaging, tree content or kernel build
options, and it needs the bootloader's identity to make progress. See
`docs/research/BOOTLOADER_HANDOFF.md`.

## Reproducing this

`powerscan.py` (kept alongside this analysis in the session's working files, not tracked)
parses both DTBs and prints the comparison. The permanent version is the Rust
`tools/dt-compare` tool, which does the same job with tests.
