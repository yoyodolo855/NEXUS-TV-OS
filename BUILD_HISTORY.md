# Build history

| Date | Build ID | Commit | Manifest | Result | Notes |
|---|---|---|---|---|---|
| 2026-12-21 | kernel-toolchain-1 | Rockchip `develop-6.1` `77168c8d` | `rockchip_defconfig` | PASS (compile only) | Linux 6.1.172, clang/LLVM, 33:42 wall, 1.8 GB peak RSS. Toolchain check, not a product build. Boot NOT TESTED |
| 2026-12-21 | kernel-android14-1 | Hardkernel `rk35_14.0.0_master` `3d9a2eac` | `rockchip_defconfig` + `android-14.config` | PASS (compile only) | Linux 6.1.172, clang 18.1.3, 39:46 wall, 2.36 GB peak RSS, `Image` 36,827,144 bytes, 4 modules. Boot NOT TESTED |
| 2026-12-22 | kernel-nexus-1 | Hardkernel `rk35_14.0.0_master` `3d9a2eac` | `rockchip_defconfig` + `android-14.config` + `nexus_x88pro.config` | PASS (compile only) | `6.1.172-nexus`, `Image` 35,956,744 bytes, peak RSS 2.29 GB. Plus rtw88 SDIO modules (`lwfinger/rtw88` `f1dd7c3a`): 4 modules, 0 warnings. Boot NOT TESTED |
