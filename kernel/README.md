# kernel

Kernel patch series (`patches/`) and config fragments (`configs/`). No kernel tree is stored here.

| Path | Contents |
|---|---|
| `configs/nexus_x88pro.config` | NEXUS fragment on top of `rockchip_defconfig` + `android-14.config` (Hardkernel `rk35_14.0.0_master`, 6.1). Build: `scripts/build/build-kernel-nexus.sh` |
| `configs/diagnostic-boot-4.19.config` | Host-only diagnostic-boot symbols (kexec, netconsole, pstore) for the unit's stock 4.19.172 config. Validate: `scripts/build/diagnostic-boot-config.sh`. See `docs/recovery/BOOT_LOG_CAPTURE.md` |
| `wifi/rtw88/Kbuild.nexus` | Builds only the RTL8821CS modules of `lwfinger/rtw88` (pinned). Build: `scripts/build/build-wifi-rtw88.sh` |

Results and candidate sources: `docs/kernel/KERNEL_EVALUATION.md`.
