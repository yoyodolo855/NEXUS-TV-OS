# kernel

Kernel patch series (`patches/`) and config fragments (`configs/`). No kernel tree is stored here.

| Path | Contents |
|---|---|
| `configs/nexus_x88pro.config` | NEXUS fragment on top of `rockchip_defconfig` + `android-14.config` (Hardkernel `rk35_14.0.0_master`, 6.1). Build: `scripts/build/build-kernel-nexus.sh` |
| `configs/diagnostic.config` | 6.1 diagnostic profile: PL011 for QEMU, FIQ `ttyFIQ0` console, PSTORE/ramoops, legacy KEXEC and NETCONSOLE; no MMC block/loader updates/SysRq. Enforced by `scripts/build/check-x88-config.py --diagnostic` in `build-diagnostic-kernel.sh` |
| `configs/diagnostic-boot-4.19.config` | Host-only diagnostic-boot symbols (kexec, netconsole, pstore) for the unit's stock 4.19.172 config. Validate: `scripts/build/diagnostic-boot-config.sh`. See `docs/recovery/BOOT_LOG_CAPTURE.md` |
| `configs/isolated-off.txt` | Symbols disabled on top of the resolved diagnostic `.config` for the host-only console-only candidate (no block/net/modules/pstore/kexec/FIQ). Checked by `scripts/build/check-x88-config.py --isolated` |
| `wifi/rtw88/Kbuild.nexus` | Builds only the RTL8821CS modules of `lwfinger/rtw88` (pinned). Build: `scripts/build/build-wifi-rtw88.sh` |

Results and candidate sources: `docs/kernel/KERNEL_EVALUATION.md`.
