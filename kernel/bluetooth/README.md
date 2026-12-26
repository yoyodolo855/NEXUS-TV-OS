# RTL8821CS UART identification experiment

Opt-in, compile only. The product configuration, board DTS and normal build
do not consume this patch. **Controller identity and device operation are
unverified.**

The [upstream UART row](https://github.com/torvalds/linux/blob/0c2bc7e77f8a46125d6da37a048612fe7dd4be24/drivers/bluetooth/btrtl.c#L200-L207)
matches LMP subversion `0x8821`, HCI revision `0x000c`, HCI version `0x08`
and bus `HCI_UART`. It requires a config and sets the ROM version and
Microsoft extension flags. USB has the same version tuple and a distinct
8821C entry. [Hardkernel 6.1.172](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/drivers/bluetooth/btrtl.c#L792-L821)
uses the firmware name verbatim, adds `.bin` to the config stem (optionally
with a board postfix), and lacks `hw_info`. The patch adapts only this row.
Existing `MODULE_FIRMWARE` declarations alone cannot verify selection.

## Reproduce on the Linux build host

From the repository root with a host C compiler, Git, GNU tar, Clang/LLVM
and the kernel build dependencies installed:

```sh
bash scripts/build/check-bt-uart.sh ~/nexus/kernel-hk-a14
```

The script requires HEAD `3d9a2eac47af7496d54715c33045d89e9a27213b`,
exports that commit into a fresh `~/nexus/work/bt-uart.XXXXXXXX` directory
and retains the source and output there. Local checkout edits are ignored.
It runs `tests/build/test_bt_uart.sh` first. To run only that test, pass
the same source path to it. The test compiles the pinned driver's table
and matcher twice on the host, using synthetic inputs. It checks the
baseline miss, patched UART selection, unchanged USB selection and misses
when each tuple field changes. It does not execute the kernel loader.

After applying the patch in the export, the script merges `rockchip_defconfig`,
`android-14.config` and `nexus_x88pro.config`, enables serdev, its TTY port
controller and Realtek HCI UART, then checks `olddefconfig` output including
H5, serdev, BT_RTL and Rockchip rfkill. Kbuild uses arm64 LLVM, nice 19,
`-j1` and explicit Bluetooth object targets only. No kernel link or boot.

### VM result, 2026-12-24

PASS with Clang 18.1.3. The baseline missed UART; the patched matcher chose
`rtl_bt/rtl8821cs_fw.bin` and required `rtl_bt/rtl8821cs_config` (stem).
USB retained 8821C and all four negative cases passed. All nine required
symbols resolved to `y`. `btrtl.o`, `hci_h5.o`, `hci_ldisc.o` and
`hci_serdev.o` compiled. Warnings were confined to `cyttsp5/Kconfig`
choice definitions at lines 55, 61 and 68.

| Input or output | SHA-256 |
|---|---|
| Resolved `.config` | `329c40243c5dd444255c0efd752cbc7c20225e4018a412610a0b0822531ef086` |
| Patched `btrtl.c` | `ea71162f3bcf66427233fb111b04e9084c4f1478f0bfa855f0085bf8ab680748` |
| This build's `btrtl.o` | `ec348b8eb0e3751a805325811e11459b5703513c982dcb44af41955301ea1e75` |

## Offline UART config comparison (2026-12-24)

**Both UART fields match the supplied stock reference.** At linux-firmware
`b50f6f2c307df1b7338fae0122ba8fc37df819e7`, `WHENCE` links
`rtl_bt/rtl8821cs_config.bin` to `rtl8761b_config.bin`. The catalogue and
25-byte target matched the [inventory checksums](../../vendor/firmware-inventory/rtl8821cs.sha256).
The target SHA-256 is `6ddeb15f23588053e00cb08d25588bd7cf98d60fa93d9478efcef4ae8064a7ac`.

The 16-byte entry at offset `0x000c` has little-endian code `0x04928002`
and bit 2 of payload byte 12 set (zero-based). [Hardkernel's UART parser](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/drivers/bluetooth/btrtl.c#L956-L1061)
maps these to **1,500,000 baud, flow control enabled**. This describes
configured settings only. A read-only ADB stream of the actual 79-byte stock
`/vendor/etc/firmware/rtl8821cs_config` passed the same checker (SHA-256
`30642bc57010f0be2a3676d7fbae4151408ab8e4e8450f6d061d6d313806e792`).
The files differ. Bluetooth was ON and ttyS1 active, but the accessible logs
did not establish actual loading, cold-start speed or negotiated operation.

After [verifying the checkout](../../vendor/firmware-inventory/README.md#verify-a-local-source-tree),
run from the repository root:

```sh
python3 tests/build/test_bt_config.py
python3 scripts/build/check-bt-config.py "${LINUX_FIRMWARE:?}/rtl_bt/rtl8761b_config.bin"
```

The offline checker prints size and SHA-256 for separate provenance checks.
Exit 0 means both UART fields match, 1 means a mismatch, and 2 indicates
invalid input or a read error. It accepts at most a six-byte header plus
65,535 payload bytes, requires exact length and one UART entry, and checks
all record boundaries. Like the driver, it treats a missing flow byte as off.

## Before any board integration

The board DT build now checks the compiled serial1 alias, enabled UART,
GPIO2 controller, reset/wake/host-wake/RTS values and both Wi-Fi control
lines against [the live stock DT](../../docs/hardware/HARDWARE_INVENTORY.md#stock-revisit-e6).
The check runs before the packing lab disables wireless nodes. It does not
drive pins, add a serdev child or authorize two drivers to control the same pin.

* [Stock evidence](../../docs/kernel/KERNEL_EVALUATION.md#rtl8821cs-bluetooth)
  identifies H5 on `/dev/ttyS1`. Obtain the actual cold controller version
  response, initial UART speed, flow control and negotiated speed. The
  driver's 115200 opening speed is an implementation detail.
* [The pinned H5 OF table](https://github.com/hardkernel/linux/blob/3d9a2eac47af7496d54715c33045d89e9a27213b/drivers/bluetooth/hci_h5.c#L1099-L1112)
  lacks an RTL8821CS match. Establish binding, power/reset and wake timing,
  polarity and pin ownership before changing the DTS. Rockchip
  `bluetooth-platdata` already manages control lines. Avoid double ownership
  with serdev; no compatible substitution or GPIO assignment is proposed.
* Confirm the loaded firmware and board config. The [inventory](../../vendor/firmware-inventory/README.md#rtl8821cs-upstream-candidates)
  records different stock hashes. Upstream `rtl_bt/rtl8821cs_config.bin`
  is an installation alias to `rtl8761b_config.bin`; board suitability and
  stock redistribution rights remain unresolved. No blobs are included.
* Pairing, audio, suspend/resume and concurrent Wi-Fi traffic need hardware
  validation before choosing a transport or enabling this in a product.
