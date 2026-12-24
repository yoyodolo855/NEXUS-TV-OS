# Build history

| Date | Build ID | Commit | Manifest | Result | Notes |
|---|---|---|---|---|---|
| 2026-12-21 | kernel-toolchain-1 | Rockchip `develop-6.1` `77168c8d` | `rockchip_defconfig` | PASS (compile only) | Linux 6.1.172, clang/LLVM, 33:42 wall, 1.8 GB peak RSS. Toolchain check, not a product build. Boot NOT TESTED |
| 2026-12-21 | kernel-android14-1 | Hardkernel `rk35_14.0.0_master` `3d9a2eac` | `rockchip_defconfig` + `android-14.config` | PASS (compile only) | Linux 6.1.172, clang 18.1.3, 39:46 wall, 2.36 GB peak RSS, `Image` 36,827,144 bytes, 4 modules. Boot NOT TESTED |
| 2026-12-22 | kernel-nexus-1 | Hardkernel `rk35_14.0.0_master` `3d9a2eac` | `rockchip_defconfig` + `android-14.config` + `nexus_x88pro.config` | PASS (compile only) | `6.1.172-nexus`, `Image` 35,956,744 bytes, peak RSS 2.29 GB. Plus rtw88 SDIO modules (`lwfinger/rtw88` `f1dd7c3a`): 4 modules, 0 warnings. Boot NOT TESTED |
| 2026-12-22 | npu-module-experiment | Hardkernel `3d9a2eac` | Server-only NPU module | FAIL | `modpost`: undefined `iommu_get_dma_cookie` in `rknpu.ko` (server build log 2). |
| 2026-12-22 | npu-builtin-experiment | Hardkernel `3d9a2eac` | Server-only NPU built in, NPU enabled in DT | PASS (compile only) | Server run 3: `Image` 35,958,792 bytes, SHA-256 `51540600f1c543fc6e844737c1b4af3c072a85e980d772d5f1c579f9e7d73a3a`. Same release string as `kernel-nexus-1`. Keep separate from the NPU-off repository configuration. Boot NOT TESTED. |
| 2026-12-24 | dtb-guards-1 | Hardkernel `3d9a2eac`, NEXUS DTS `e61f118` | [Board checks](scripts/build/README.md), dtc 1.7.0 | PASS (compile only) | 158,305 bytes, SHA-256 `bfc3942e81a016516a1f720d59fb8ec9233ae8ba86ae1c767933188904322144`. 16 warnings in included SoC files. A disposable DTS with `vccio1` on 3.3 V was rejected. Boot NOT TESTED. |
| 2026-12-24 | bt-h5-objects-1 | Hardkernel `3d9a2eac` | [Isolated serdev + Realtek H5 experiment](docs/kernel/KERNEL_EVALUATION.md#rtl8821cs-bluetooth) | PASS (four objects only) | UART controller ID and DT matching unresolved. Kernel link and device NOT TESTED for this config. |
