# NEXUS TV OS built-in application set

Product requirement: the NEXUS TV image ships a small, TV-first, de-Googled set of
apps; every other app is installed by the user from F-Droid.  This is a research
and selection record (2027-01-01), not a claim that any package is built or tested
on the unit yet.  All version, licence and maintenance facts need re-checking at
the pinned build/manifest revision before release.

## Selected and researched components

| Role | Selection | Licence | Notes / source |
|---|---|---|---|
| App store | **F-Droid Basic 2.0.3** (`org.fdroid.basic`) | GPL-3.0-or-later | https://github.com/f-droid/fdroidclient — F-Droid 2.0 removed Privileged Extension installation support; Session Installer handles later updates after the first user-approved install. Keep the official repo only by default. |
| Performance + security centre | **NEXUS Center** (own Kotlin/Compose-for-TV UI + Rust system daemon `nexus-perfd`) | Own code | Reference UX only from Samsung Device care / Game Booster and Xiaomi Game Turbo/Security (proprietary; no code/assets used). Cleaning/storage references: SD Maid SE code (GPL-3.0-only, assets excluded), DiskUsage (GPL-2.0-or-later), LTE Cleaner FOSS (GPL-3.0). |
| DNS ad/tracker/malware filtering | **AdGuard Home** daemon (loopback DNS + API), NEXUS TV UI over its API | GPL-3.0-only | https://github.com/AdguardTeam/AdGuardHome — AdGuard for Android itself is proprietary and must not be bundled. Keep query logs off/limited; measure RAM and latency on 6 GB RK3566. |
| Malware / app scan | **Hypatia** (MaintainTeam fork) | AGPL-3.0-or-later (verify fork licence) | https://github.com/MaintainTeam/Hypatia — signature/malware scan + permission/tracker audit signals; ClamAV (GPL-2.0) is a heavier optional engine. Anti-phishing is primarily DNS blocklists + safe browser behaviour; no strong FOSS URL-reputation equivalent to Google Safe Browsing exists. |
| Firewall | **AOSP netd firewall for per-UID policy** + optional Rust **`nexus-firewalld`** using an isolated nftables table | Apache-2.0 (netd) / own code | Do not replace netd iptables chains. Kernel must enable `CONFIG_NF_TABLES`/needed `CONFIG_NFT_*`; firewall UI is inside NEXUS Center. Optional user-space fallback: RethinkDNS+Firewall (Apache-2.0) or NetGuard (GPL-3.0-only). |
| File explorer | **Material Files 1.7.5** | GPL-3.0-or-later | https://github.com/zhanghai/MaterialFiles — FTP, SFTP, SMB, WebDAV, archives, root/Shizuku; test D-pad focus. Fallback: Amaze File Manager (GPL-3.0-or-later). |
| Gallery | **Aves 1.15.14** | BSD-3-Clause | https://github.com/deckerst/aves — explicit Android TV integration, broad formats/metadata; Flutter runtime and maps/network permissions need an offline/privacy build. Fallback: Fossify Gallery (GPL-3.0-only). |
| Camera | **Open Camera 1.57.1** + **AOSP external camera provider** | GPL-3.0-or-later / Apache-2.0 | Open Camera (Camera2) enumerates USB UVC cameras exposed by the external provider; enable `CONFIG_USB_VIDEO_CLASS`/V4L2 in kernel. **Bluetooth webcams are not a standard Android path — unsupported unless a vendor IP-camera app is explicitly supplied.** Fallback: UVCCamera library port (Apache-2.0, stale). |
| Calculator | **OpenCalc 3.2.1** | GPL-3.0-only | https://github.com/Darkempire78/OpenCalc — lightweight scientific calculator, no unnecessary permissions. Fallback if freshness matters: Fossify Calculator (GPL-3.0-only). |
| Password vault | **KeePassDX 4.6.3** | GPL-3.0-or-later | https://github.com/Kunzisoft/KeePassDX — offline KDBX 1–4, biometrics/TOTP/autofill, no cloud dependency; remote/keyboard UX needs testing. Optional self-host path: Bitwarden Android + Vaultwarden (AGPL-3.0-only server). |
| Browser | **Brave** as default browser role | MPL-2.0 source; official APK has trademark/proprietary service components | Interim: unmodified official `Bravearm64Universal.apk` (1.101.68, arm64) via `android_app_import` with presigned certificate and `config_defaultBrowser` set to `com.brave.browser`. Production: rebranded build from `brave/brave-core` with MPL notices, TV/D-pad patches, proprietary VPN/Guardian and unwanted features disabled; legal/trademark clearance required. No mature FOSS Android TV browser was found. |

## NEXUS Center requirements

- **Performance modes** (discover sysfs paths at runtime, never let UI pass arbitrary
  paths/commands): Standard, Gaming, Movie, AI. CPU `cpufreq` policy0
  (schedutil/performance/min/max, respect OPP table), GPU `fde60000.gpu` devfreq
  governor/range, DDR dmc devfreq where present, NPU devfreq. Use Android
  `GameManager` `GAME_MODE_STANDARD`/`PERFORMANCE` per game package; keep vendor
  thermal throttling authoritative and fall back on thermal warnings.
- **Cleanup**: one-tap safe Optimise = app cache/log/temp/empty-dir scan via framework
  storage APIs (`StorageStatsManager`, package cache APIs), large/duplicate file
  report, RAM "Clean now" optional with excluded-app list; never silently delete
  user media. Do not integrate fake RAM boosters or disable vendor thermal policy.
- **Security dashboard**: AdGuard Home status, firewall rules, Hypatia scan state,
  app permission/tracker findings, F-Droid update status, network/DNS indicators.
  Privilege model: platform-signed privileged app + system-UID Rust daemon with own
  SELinux domain, allowlisted sysfs and APIs; no root shell.
- **UX**: 10-foot D-pad/OK/Back focus model, responsive animations, Compose for TV
  or equivalent, accessible contrast/sizing, no hidden destructive actions.

## Integration rules

- Prebuilt apps that are FOSS forks/edits must carry source, licence and notices
  (GPL/AGPL copyleft obligations). Do not copy Xiaomi/Samsung or SD Maid assets.
- Prefer F-Droid APKs for release, but pin exact versions/signatures and record
  provenance. Default-browser role is assigned per product build; browser search
  engine/home defaults remain app-level settings unless patched from source.
- The default application set beyond this list (launcher, media player, settings
  extensions) is still the owner's decision.
