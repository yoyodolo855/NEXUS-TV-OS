# ADR-005: Builds without a desktop PC, and one image for all X88 Pro 20 board variants

- Status: **Accepted, 2026-12-22.**
- Deciders: NEXUS TV OS maintainers.
- Supersedes: the "separate x86 Linux build host" assumption in ADR-001.

## Context

Development is done without a desktop PC. Code is written on an Android device, and builds run on a remote Linux build server plus GitHub Actions. An Android device is enough to write code and drive builds, but not to run them:

| Build | Needs (approx.) | Fits an Android device? |
|---|---|---|
| Kernel 6.1 + DTB | 3–5 GB disk, 30–90 min on 2–4 cores | No room to spare; possible but impractical |
| U-Boot, TF-A | under 2 GB | Possible, but a remote builder is simpler |
| Maintenance app (Gradle) | 4–8 GB | No |
| Full LineageOS / AOSP | 300+ GB disk, 32 GB+ RAM, hours on 16+ cores | **No** |

## Build options (sources read 2026-12-21)

| Option | Machine | Limits | Cost | Fits |
|---|---|---|---|---|
| GitHub Actions, private repo | 2 vCPU, 8 GB RAM, 14 GB SSD | 6 h per job; 2,000 min/month on Free plan | Free up to the allowance, then $0.006/min | Kernel, U-Boot, TF-A, app, CI checks. **Not** full Android (disk) |
| GitHub Actions, public repo | 4 vCPU, 16 GB RAM, ~25–29 GB free disk (more with cleanup) | 6 h per job | Free, unlimited | Same as above, faster. Still too small for full Android |
| foss.crave.io | Large shared build cluster, LineageOS ready | Request access on their Discord; meant for open-source ROM projects | Free | **Full LineageOS builds**; output can be uploaded to GitHub Releases |
| Rented cloud server (e.g. 16 vCPU / 64 GB / 400 GB) | Driven over SSH | Pay per hour; delete when done | Roughly a few euros per full build | Full builds, fully private |

Sources: GitHub Docs "GitHub-hosted runners" and "Actions limits" and "Actions runner pricing" (docs.github.com, read 2026-12-21); crave.io open-source page and foss.crave.io docs.

- **Project build server** (measured 2026-12-21, details in `docs/setup/HOST_REQUIREMENTS.md`): Ubuntu, 4 vCPU, 7.7 GiB RAM, about 400 GB free disk. Disk is enough. Kernel, U-Boot, TF-A and app builds: fine. Full LineageOS: needs at least 32 GB swap added; expected to take most of a day per clean build (estimate, NOT TESTED).

## Decision

1. **GitHub is the storage and the control panel.** Source, build scripts and workflows live in the repository. Releases (signed OTA zips) are published as GitHub Release assets of the same repository (ADR-002).
2. **GitHub Actions builds the small parts:** kernel + DTB, U-Boot + TF-A, the maintenance app, and all checks.
3. **Full Android builds** run on the project build server, or on foss.crave.io if access is granted. A rented larger server is the fallback if the build server is too slow.
4. **Production signing keys never go to any builder** (build server or CI). The VM orchestrates signing under independent policy (D20, ADR-006). Only disposable AVB rehearsal is operational.

## One image for all board variants

The X88 Pro 20 ships with different parts under the same name. Data from other units (REPORTED, community):

| Source | RAM | Wi-Fi/BT |
|---|---|---|
| This unit (E4/E5) | 6 GiB, DDR3 (REPORTED) | **RTL8821CS** (CONFIRMED) |
| androidpctv.com review | 4/8 GB DDR3 | AP6255 |
| github.com/metajemo/x88pro-android16 (board X88PRO-RK3566-4D32-V1.0) | 8 GB LPDDR4 | AP6398S (BCM4359) |

So a variant-proof image is useful, and doable:

| Part | How it stays flexible |
|---|---|
| RAM type | The Rockchip DDR init blob detects DDR3/DDR4/LPDDR3/LPDDR4/4X and size at power-on. Nothing else in the OS depends on RAM type |
| RAM size | Read from the memory controller at boot; the kernel uses what is there |
| Wi-Fi/BT | Build all three drivers as modules (rtw88_8821cs; brcmfmac for AP6255/AP6398S) with their firmware. The SDIO bus reports the chip ID; only the matching driver loads. BT picks btrtl or btbcm the same way |
| Storage size | Userdata grows to fill the eMMC on first boot |
| Display | HDMI EDID picks the mode |

Limits: only this unit can be tested. Other variants are NOT TESTED until someone runs them. Broadcom firmware has its own licence; recording it in `vendor/licenses/` is required before shipping.

## Resolved questions

- **Q1: Can the main repository (source, no keys, no blobs) become public? Answered 2026-12-22: yes, the repository is public.** That makes the larger free GitHub runners for public repositories available and makes the project eligible for free community build clusters such as foss.crave.io.
- **Q2: Release signing without a desktop PC. Answered: see ADR-006.**
