# WiFi on kernel 6.1: what this box needs

Prepared 2026-12-31 from the pinned kernel trees, the running unit, and mainline. This is
the wireless counterpart of the device-tree findings: a hardware fact the platform build
has to satisfy, not a preference.

## The hardware

The unit's WiFi is **`rtl8821cs`** — the **SDIO** variant of the Realtek 8821C. It is not a
USB or PCIe part, and that distinction decides everything below.

## What the stock firmware does

| Evidence | Finding |
|---|---|
| `/proc/config.gz` | `# CONFIG_WLAN_VENDOR_REALTEK is not set` — **no in-tree Realtek driver** |
| `lsmod` on the unit | module **`8821cs`**, 2,600,960 bytes |
| `/vendor/lib/modules` | **`8821cs.ko`** |

So the stock Android 11 firmware drives WiFi with a **Rockchip out-of-tree module built for
4.19.172**. A module is tied to the kernel ABI it was built against; this one cannot load on
6.1, and its source is not in the public trees.

## What our 6.1 trees have

Both `kernel-hk-a14` and `kernel-6.1` (Rockchip `develop-6.1`):

| Check | Result |
|---|---|
| `rtw88/sdio.c` | **absent** |
| `rtw88_8821cs` build target | **absent** |
| `rtw88_8821ce` (PCIe variant) | present |

**Conclusion: neither pinned 6.1 tree can drive this WiFi chip.** A NEXUS build on 6.1 would
come up with **no wireless**.

## The fix exists upstream

Mainline `torvalds/linux` master contains:

- `drivers/net/wireless/realtek/rtw88/sdio.c` (51,079 bytes)
- `CONFIG_RTW88_8821CS` → `rtw88_8821cs.o`, an SDIO module for exactly this chip

So rtw88 gained SDIO support after 6.1. Getting wireless on our kernel is therefore a
**backport**, not a research problem.

## Options, ranked by cost

| Option | Cost | Risk |
|---|---|---|
| **Backport `rtw88` SDIO + 8821CS into the pinned 6.1 tree** | Moderate: `sdio.c`, `rtw8821cs.c`, Kconfig/Makefile, and whatever SDIO core changes they depend on | Backports of this size sometimes drag in newer core APIs; needs build and on-device testing |
| Vendor `8821cs` driver for 6.1 from Rockchip's SDK | Low if obtainable | **Not obtainable publicly** — see [Rockchip path](ROCKCHIP_ANDROID14_PATH.md): the GitLab group publishes only `rktools` |
| Ethernet only (`gmac1` works and is already configured) | Zero | Loses wireless, which for a TV box is usually the only network |
| USB WiFi dongle with mainline support | Low | Extra hardware on a device meant to be self-contained; must be tested |

Firmware is also required: `rtw88` loads `rtw88/rtw8821c_fw.bin` from linux-firmware, which
must be shipped in `/vendor/etc/firmware` — the stock command line already points there
(`firmware_class.path=/vendor/etc/firmware`).

## What this means for the plan

- **Wireless is a Phase 4/5 dependency, not a Phase 6 nicety.** A platform that cannot
  associate has no store, no updates and no remote diagnostics.
- The decision of *which* option is the owner's, but the cheapest defensible path is the
  **rtw88 SDIO backport**, because the chip is supported upstream and the code is open.
- Until it exists, any test that depends on the network must use **Ethernet**, and the
  netconsole idea in `KERNEL_PROGRESS_CHANNEL.md` inherits that requirement.

## Not established

- Whether the backport applies cleanly to 6.1 without pulling newer `cfg80211` or SDIO core
  APIs. That is a build-time question, answerable on the VM without the device.
- Whether the SDIO controller path (`mmc1`, `dwmmc@fe2b0000`) needs board-specific
  properties we have not verified. The stock boot log shows `mmc1: new ultra high speed
  SDR50 SDIO card`, so the controller works under 4.19; 6.1 uses the same `dw_mmc` driver.

## Hardware status on 6.1 (2027-01-01)

The 6.1 diagnostic boot reached SDIO enumeration on `mmc1`:

```
dwmmc_rockchip fe2c0000.dwmmc: allocated mmc-pwrseq
mmc_host mmc1: card is non-removable.
[WLAN_RFKILL]: wlan_platdata_parse_dt: enable wifi power control.
[WLAN_RFKILL]: wlan_platdata_parse_dt: wifi power controled by gpio.
[WLAN_RFKILL]: rfkill_set_wifi_bt_power: 1
mmc1: new ultra high speed SDR50 SDIO card at address 0001
```

So the 6.1 device tree, `mmc-pwrseq` and rfkill power GPIOs get the card to enumerate
at SDR50 (50 MHz). The tree still carries `wifi_chip_type = ap6398s`; that string is the
generic ODM value and did not stop the RTL8821CS from enumerating. What remains
untested is the rtw88 driver itself: module load, firmware download, probe and association.
The backport modules (see [RTW88_SDIO_BACKPORT.md](RTW88_SDIO_BACKPORT.md)) are built and
ABI-checked against `6.1.172-nexus-x88-test`; no initramfs has loaded them on the unit yet.
