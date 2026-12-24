# RTL8821CS: offline module ABI check

Use Python 3.9+ and kmod (`modinfo` and `modprobe` on `PATH`) on a host with
existing build outputs. Pass the kernel output directory and the matching
directory printed by [build-wifi-rtw88.sh](../../scripts/build/build-wifi-rtw88.sh).
For example, from the repository root:

```sh
python3 -B scripts/build/check-wifi-abi.py /path/to/out /path/to/out.rtw88.qCl2FYGu
python3 -B -m unittest discover -s tests/build -p test_wifi_abi.py
```

Keep both `Module.symvers` files, the kernel's `include/config/kernel.release`,
and all four uncompressed `.ko` files together with their respective outputs.
Retain `firmware/rtw8821c_fw.bin` in the driver export. Its 139,472 bytes
must match the [upstream pin](../../vendor/firmware-inventory/rtl8821cs.sha256).
Only `rtw_8821c` should declare `rtw88/rtw8821c_fw.bin`. The checker also
compares `modinfo` dependencies with the expected module graph. This does
not copy firmware into an Android partition or establish runtime loading.
The checker reads module names, compares the release and full vermagic across
the arm64 modules, and requires the literal SDIO alias `sdio:c*v024CdC821*`
(case-insensitive) on `rtw_8821cs`.

`modprobe --show-modversions` lists each module's versioned imports, including
`module_layout`. The checker compares every CRC with the kernel or Wi-Fi export
table. It also compares `modprobe --show-exports` with the Wi-Fi table for
each provider. Both `rtw_sdio` and `rtw_8821c` import from `rtw_core`;
`rtw_8821cs` imports from both of them. Missing data, duplicate symbols within
a table, ambiguous providers, malformed rows and mismatches fail the check
with a nonzero exit status.

The existing `6.1.172-nexus` outputs (`out` and `out.rtw88.qCl2FYGu`) passed
with 179 kernel and 56 inter-module import entries. Counts include repeated
uses across modules and are informational. The check reads files only. It
does not load modules, verify signatures, check unversioned references, or
establish that firmware, SDIO probing or Wi-Fi work on the device.
