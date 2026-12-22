# Firmware inventory

Proprietary files are **not** stored here. For each required external binary, add a row:

| File | Purpose | Source (URL / partition) | Version | SHA-256 | Licence / redistribution | Status |
|---|---|---|---|---|---|---|
| `/vendor/etc/firmware/rtl8821cs_fw` | RTL8821CS Bluetooth firmware | vendor partition of stock firmware (E5, read via ADB) | Stock 2021-08 (vendor fingerprint RQ2A.210505.003) | `8234cb7c7181789e9104361d9a32dccb50b6eb453c0fd507b544174dc1278b0a` | Realtek, terms unknown; do not commit | STOCK-OBSERVED |
| `/vendor/etc/firmware/rtl8821cs_config` | RTL8821CS Bluetooth config | vendor partition of stock firmware (E5, read via ADB) | Stock 2021-08 (vendor fingerprint RQ2A.210505.003) | `30642bc57010f0be2a3676d7fbae4151408ab8e4e8450f6d061d6d313806e792` | Realtek, terms unknown | STOCK-OBSERVED |
| `/vendor/etc/firmware/wifi_efuse_8821cs.map` | RTL8821CS Wi-Fi efuse map | vendor partition of stock firmware (E5, read via ADB) | Stock 2021-08 (vendor fingerprint RQ2A.210505.003) | `10509c94df27c5fbce9ce1fab9ac8bcb90fc239ee3ad51b67c2a2cfbd57b15a5` | Realtek, terms unknown | STOCK-OBSERVED |
| `/vendor/lib/modules/8821cs.ko` | RTL8821CS Wi-Fi driver (built for stock 4.19; reference only, must be rebuilt from source for 6.1) | vendor partition of stock firmware (E5, read via ADB) | Stock 2021-08 (vendor fingerprint RQ2A.210505.003) | `709723fe6554cedd7f752889481b57e56948745a743e0c9e1865d3ff8277540a` | GPL-2.0 module; source needed | STOCK-OBSERVED |
| `/vendor/lib64/egl/libGLES_mali.so` | Mali-G52 userspace driver | vendor partition of stock firmware (E5, read via ADB) | Stock 2021-08 (vendor fingerprint RQ2A.210505.003) | `01a4a8b58d3720a9b94112a1a831e84bdf717c93497935067059d6b0f1e3bd2f` | ARM proprietary; use SDK copy matching the 6.1 kbase | STOCK-OBSERVED |
| `/vendor/lib64/libmpp.so` | Rockchip MPP video codec library | vendor partition of stock firmware (E5, read via ADB) | Stock 2021-08 (vendor fingerprint RQ2A.210505.003) | `12aa9e18817a7fcd7f2a3fb501a857e277d286116928d1f0850a051d4256bb1f` | Rockchip (MPP source is Apache-2.0/LGPL upstream) | STOCK-OBSERVED |
| `/vendor/lib64/librga.so` | Rockchip RGA 2D library | vendor partition of stock firmware (E5, read via ADB) | Stock 2021-08 (vendor fingerprint RQ2A.210505.003) | `3face779df2a627c7839fa09c4e8bd8915a305f1201b5a6ff42d9cd07ee18bd9` | Rockchip | STOCK-OBSERVED |

Status values: STOCK-OBSERVED (seen on the device), CANDIDATE (from rkbin etc.), SELECTED.

The full stock list (213 firmware files and modules, most for chips this box does not have) is kept privately in `backups/inventory/run2/…/extra/firmware_modules_sha256.txt`. Only the files this unit uses are listed above.
