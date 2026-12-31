# TV input: remotes, keylayouts and what our build must carry

Prepared 2026-12-31 from primary sources: LineageOS's ATV device configuration and a
read-only inspection of the running unit.

**Status: partially known. The unit's own remote mapping is NOT resolved and needs a
physical test.**

## What a TV build actually spends its app list on

Reading `lineage_atv.mk` from `github.com/LineageOS/android_device_lineage_atv`
(branch `lineage-24.0`) is instructive: the bulk of it is **not** launcher or UI, it is
**remote and controller support** — dozens of `Vendor_XXXX_Product_XXXX.kl` (keylayout)
and `.idc` (input device configuration) files for specific hardware:

- Nvidia Shield controllers and remotes
- Onn 2021 remote family
- Chromecast/Sabrina remote
- Dynalink 4K remote, Freebox Pop remote
- ADT-2/ADT-3 reference remotes
- Stadia and Xbox controllers, Steam Controller wireless adapter

The platform apps it adds are few: `TvSettingsTwoPanel` (TV settings), `DocumentsUI`, a
priv-app permission allowlist, and a setup overlay pair used only when GMS is added.

**Implication for NEXUS:** input support is a hardware-compatibility problem, not a UI
problem. A build that boots and shows a launcher but cannot decode the remote is not
usable, and that failure looks exactly like "the OS is broken".

## What this unit actually has

Read from `/proc/bus/input/devices` and the live device tree:

| Input | Detail |
|---|---|
| `fe700030.pwm` | Rockchip **`remotectl-pwm` v2.0**, IR receiver. `rockchip,remote_pwm_id = 3`, `remote_support_psci = 0`, `handle_cpu_id = 1` |
| `adc-keys` | physical buttons via SARADC |
| `/vendor/etc/remote.txt` | a **Bluetooth** remote config: `VENDOR_ID:0x1d5a`, `PRODUCT_ID:0xc081`, BLE audio-key report, `DYNAMIC_BLE:1` |
| Android keylayouts | the standard AOSP set only (Xbox pads, generic HID). **No `Vendor_1d5a_Product_c081.kl`** |

Two things follow, and neither is settled:

1. **The device tree's IR keymap is empty.** The node carries `ir_key1`, `ir_key2`,
   `ir_key3`, `ir_key5`, `ir_key6`, `ir_key12`…`ir_key19` — thirteen properties — but every
   one of them is **zero length**. So the keymap is not in the tree, and our hand-written
   tree has only a single one of those placeholders. Whatever supplies the actual codes,
   a replacement tree will not carry it by accident.
2. **`0x1d5a:0xc081` is a known remote family.** That exact pair appears in LineageOS's
   ATV keylayout list (`Vendor_1d5a_Product_c081.kl`), while this box has no such file.
   So if the shipped remote is the BLE one, the mapping comes from the vendor layer and
   will not exist in an AOSP-based build unless it is added deliberately.
3. **No BLE remote is currently bonded** — the only bonded devices are two audio
   endpoints — so at the time of inspection the box was not being driven by that remote.

## The test that settles it

On the unit, press buttons on the shipped remote while watching the input device:

```sh
adb shell getevent -l /dev/input/event0     # the pwm IR receiver
adb shell getevent -l                       # all devices, if unsure which
```

- **Events appear on `event0`** → the remote is IR, and the codes come from the driver or
  a vendor table. That table must be identified and reproduced.
- **No events on `event0`, but events on another device after pairing** → it is the BLE
  remote, and `Vendor_1d5a_Product_c081.kl` plus the `remote.txt` BLE configuration must
  ship.
- **No events anywhere** → the remote is unpaired or flat; pair it first.

Until that runs, the remote mapping is **UNKNOWN**, and this document should not be used
to claim remote support is solved.

## What to carry into the build regardless

- Ship the **standard AOSP keylayout set** and add vendor layouts only for hardware we
  can test.
- Keep `/vendor/etc/remote.txt` if the BLE remote path is used, since that is the vendor's
  own configuration for it.
- Treat "remote works" as a release gate alongside boot, because it fails in a way that
  looks like a broken OS.
- Candidate input helpers on F-Droid are listed in [default app candidates](DEFAULT_APPS_CANDIDATES.md).
