# Rockchip's own path from Android 11/12 to 14 (kernel 6.1) on RK356x

Read 2026-12-31 from ArmSoM's reproduction of Rockchip document `RK-KF-YF-796 V1.0.0`
("Rockchip Android 12 to Android 14 OTA Upgrade Guide"), which describes the vendor's own
migration route. Recorded because it changes what this project should build for Phase 5.

**Class: REPORTED** — a secondary reproduction of a vendor document. No vendor SDK was
obtained and no hardware was validated. It is useful for direction, not as proof.

## What it says

- The Android 14 SDK covers RK3326/RK3399/**RK356x**/RK3588, with kernels **6.1**, 5.10 and
  4.19. So 6.1 on RK356x is a vendor-supported pairing, not something we are inventing.
- Migration needs **per-SoC patches** in `device/rockchip/common`, `build/make` and
  `device/rockchip/rk356x`. For this SoC the relevant one is `0002-Add-rk3566_s.patch`,
  which adds the **`rk3566_s` product** to `AndroidProducts.mk`.
- The build procedure is: **build `uboot` and kernel**, `lunch`, `make`, `make dist`,
  `./mkimage.sh ota`.

## Why this matters here

1. **There is a vendor product target for this SoC**, `rk3566_s` / `rk3566_t` /
   `rk3566_tgo`. Our platform build produced `generic_arm64`, which has no kernel to pack
   and therefore no `boot.img` — measured in `BUILD_HISTORY.md`. "AOSP builds" and "a
   device image exists" are different things, and the vendor target is what closes the gap.
2. **U-Boot is rebuilt as part of the vendor build.** That is consistent with our own
   finding that the installed boot chain is `U-Boot 2017.09` with ATF `v2.3`, and it means
   a 6.1 platform is expected to ship with its own boot chain rather than borrowing a
   4.19-era one. It does **not** by itself prove our bootloader is the reason 6.1 fails —
   the hand-off contract is unchanged and our own serial/LED test has not run yet.
3. **The migration is an OTA path, not a drop-in kernel swap.** Partition layout, dynamic
   partitions and the boot flow change between these releases. That is the strongest
   argument yet that swapping a kernel inside an Android 11 image was never going to be a
   fair test of "does 6.1 run on this hardware", and it reframes the Phase 4 result.

## What this does not establish

- That the vendor SDK supports **this retail box** rather than the demo board. The IO
  voltage difference already proved the retail unit is not the demo, so a device tree
  adaptation is still required either way.
- That a 6.1 kernel cannot run under the 4.19-era bootloader. That question is still open
  and is what the LED marker and the serial console exist to answer.
- Any version requirement on U-Boot. The document rebuilds it; it does not state a minimum.

## Consequence for the plan

The honest target is not "boot our 6.1 kernel from the stock Android 11 layout". It is
**a device target built from the vendor's Android 14 SDK for RK3566**, carrying this
board's device tree and its own boot chain, with our changes layered on top. Phase 4's
kernel experiments remain worth finishing — they are cheap and they answer a real question
— but they should be understood as diagnostics, not as the delivery mechanism.

## Addendum, same day: the manifest is public, the sources behind it are not

The chain was followed to the end, because "use the vendor SDK" is only useful if the
vendor SDK can actually be obtained.

1. `github.com/radxa/manifests` has a branch **`Android14-rkr6-rock3c`**. That is a real
   Android 14, rkr6 (kernel 6.1) manifest for a **RK3566** board, and it is public.
2. Its `rockchip-u1-release.xml` sets every Rockchip remote to
   **`https://gitlab.com/rockchip_android14_radxa_rkr6`**.
3. Anonymous `git ls-remote` against that path asks for credentials, which is what a
   missing or private repository looks like.
4. The GitLab API answers **200** for the group, so it exists, but it lists exactly
   **one** public project: `rktools`, on branch `radxa_andorid14_rkr6_u1`.

**Conclusion: the manifest is obtainable; the tree behind it is not, anonymously.** A
public Android 14 rkr6 source tree for RK3566 was not found through this route.

### Why this matters for D11

[D11](../../DECISIONS.md) accepts the Rockchip BSP 6.1 kernel and cites a "Radxa ROCK 3C
Android 14 manifest" as the reason it is achievable. That citation is **correct about the
manifest existing** and **silent about the sources being private**. The distinction matters:
the decision's premise is fine for the *kernel*, which is public at
`github.com/rockchip-linux/kernel` (branch `develop-6.1`, and already on the build host),
but the *platform* tree that would produce a device image is not publicly available at
that path.

### What this leaves

- **Kernel work is unblocked**, as it has been: `develop-6.1` is public and pinned.
- **A device-target platform build needs either** vendor access to that GitLab group,
  **or** the generic AOSP tree plus our own device configuration and vendor blobs taken
  from the unit's own partitions. The second is slower and entirely within our control.
- The earlier conclusion stands and is now better supported: this project's realistic route
  is AOSP + our own device target, not "sync the vendor SDK and build".
