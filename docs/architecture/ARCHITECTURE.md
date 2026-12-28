# NEXUS TV OS architecture (target; nothing implemented)

```
+--------------------------------------------------------------+
| NEXUS Launcher (Views/Kotlin) | TV Settings | system apps     |
+--------------------------------------------------------------+
| AOSP framework (Android 17 QPR2 target), ART, SystemUI (TV)   |
+--------------------------------------------------------------+
| HALs (AIDL): graphics (gralloc/HWC), Codec2 (MPP), audio,     |
| Wi-Fi, Bluetooth, health, thermal, keymint/gatekeeper (TEE?)  |
+--------------------------------------------------------------+
| Vendor: Mali userspace or Mesa | MPP | RGA | firmware files   |
+--------------------------------------------------------------+
| Kernel: GKI-compatible (candidate Rockchip 6.1) + vendor mods |
| Device tree for this exact PCB                                |
+--------------------------------------------------------------+
| Boot: BootROM -> DDR blob -> SPL -> BL31 (+BL32) -> U-Boot    |
|       -> AVB -> boot/vendor_boot/init_boot                    |
+--------------------------------------------------------------+
| Hardware: RK3566, LPDDR2/3/4/4X (which TBD), eMMC, RTL8821CS    |
+--------------------------------------------------------------+
```

## Principles

- Separation: AOSP and kernel come from pinned manifests; this repo holds only device config, patches, original code and docs.
- Vendor blobs are referenced by name + SHA-256 (`vendor/firmware-inventory/`), never committed.
- Update strategy (A/B, virtual A/B or recovery) is chosen after the partition layout and bootloader are known.
- Security features are claimed only after on-device tests.
- Google apps are not included. The build keeps standard AOSP interfaces so licensed GMS could be added by an authorised party.
