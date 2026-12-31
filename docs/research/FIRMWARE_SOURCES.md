# Stock firmware sources for the X88 Pro 20 (RK3566)

Researched: 2026-12-31. Result: **nothing was downloaded.** No web source met the
bar for trust. The most trustworthy image of this unit's stock firmware is the
one the project already holds, taken from the unit itself on 2026-12-22.

This document records what was checked, what was found, how each candidate was
assessed, and why the answer is "do not download".

## What the package would have to contain

The unit is not a stock configuration of anything, so a candidate image only
counts if it matches all of the following (from
[HARDWARE_INVENTORY.md](../hardware/HARDWARE_INVENTORY.md)):

- RK3566, Android 11, non-A/B, `userdebug`, unlocked, SELinux permissive.
- 6 GiB physical DRAM behind a live device tree that ends at `0x1_8000_0000`;
  eMMC 116 GiB on `mmcblk2`.
- Wi-Fi Realtek RTL8821CS on SDIO (`024c:c821`), not Broadcom `ap6398s`.
- Device tree model `Rockchip RK3566 BOX DEMO V10 ANDROID Board`,
  compatible `rockchip,rk3566-box-demo-v10`.
- Kernel 4.19.172 with IKCONFIG enabled; graphics stack `g2p0-01eac0`.

A retail image that reports a 4 GB / 32 GB configuration, or that ships a
Broadcom Wi-Fi driver set, is a different hardware variant even if the product
name on the box is the same. The X88 Pro 20 name covers at least two board
designs; see the conflicts recorded in
[HARDWARE_INVENTORY.md](../hardware/HARDWARE_INVENTORY.md) and
[FIRMWARE_CANDIDATES.md](FIRMWARE_CANDIDATES.md).

## How sources were checked, and what could not be checked

Each web source below was fetched directly on 2026-12-31 and its download links
were requested, not assumed. HTTP status codes and the text of the error page are
recorded where they apply. Rank 1 was checked on the build server, and rank 3 is
the repository already pinned in [SOURCES.md](SOURCES.md) rather than something
re-fetched for this survey.

Search was severely restricted from the research host. Google, DuckDuckGo,
Yandex, Mojeek, Brave, Ecosia and the configured web-search tool all returned
bot walls or 403, and Bing returned results unrelated to the query, so no
general web index could be used. The consequence is that this document is a
survey of the sources that could be reached and verified, not a claim that no
other page exists. Sources that could not be reached are marked UNKNOWN rather
than "absent".

The following were unreachable from this host and remain UNKNOWN: `4pda.to`
(HTTP 403 bot wall), `freaktab.com` (no DNS A record), `chinagadgetsreviews.com`
(TCP connect timeout), `web.archive.org` (blocked by the local content filter),
`opensource.rock-chips.com` (blocked), `androidfilehost.com` (HTTP 403).

## Ranked sources

Ranked most trustworthy first. Rank 1 is not a download; it is included because
it is the answer to the question the download was meant to answer.

| Rank | Source and URL | Claimed version and variant | File name and size | Container | Checksums | Reports on this unit | Red flags | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | This unit's own eMMC, read over `adb root` on 2026-12-22; held at `~/nexus/private/emmc-backup-20261222/` on the build server. Record: [BACKUP_RECORD.md](../recovery/BACKUP_RECORD.md) | Exact build on the unit: Android 11, `RQ2A.210505.003`, patch 2021-06-05, `userdebug`, 6 GiB / 116 GiB | 39 files, 1.2 GB compressed, including `uboot`, `head`, `boot`, `dtbo`, `super`, `recovery`, `baseparameter`, `vbmeta`, `security`, `misc`, `logo`, `backup`, `cache`, `tail` | Raw partition images, gzip; not a flashable RKFW/RKAF container | SHA-256 per image in the record and in `FILES.sha256`; re-verified offline 2026-12-24 with 0 failures | It is this box | Single copy risk accepted (B3). Not a vendor `update.img`, so restore is a per-partition write, not a one-shot flash | **The only trustworthy source. Use this.** |
| 2 | Manufacturer or brand site: none exists | n/a | n/a | n/a | n/a | n/a | `x88box.com` is a Vietnamese betting-application portal (HTTP 200, unrelated product); `x88.pro` is a parked domain advertised for sale; `x88tv.com` returns 301 to `k1024k.com`; `hugsun.com` and `hugsuntech.com` do not resolve | No official firmware channel exists for this product. The brand name is not owned by the OEM that built the box |
| 3 | `https://github.com/rockchip-linux/rkbin` (reference only, already pinned in [SOURCES.md](SOURCES.md)) | Rockchip release binaries, not a retail image | Individual `rk35/rk3568_*_v*.bin` blobs | Raw Rockchip binaries | No published hashes; version strings inside the blobs | n/a | These are generic release blobs, not this OEM's build; licence is proprietary | **Usable as a version reference for U-Boot/ATF/DDR, never as a restore image.** Does not replace rank 1 |
| 4 | `https://archive.org` (searched 2026-12-31: "x88 pro 20", "x88pro20", "rk3566 firmware", "hugsun") | Nothing for this model | n/a | n/a | n/a | None | Nearest items are unrelated: X88 Pro 13, Pro 10, Pro X3 (S905X3), an X5m item, and `wxy-oec-RK3566-4G-dump` (an OEC-turbo board, DTS only) | **No copy archived.** The archive is a reputable host, but it has nothing to offer here |
| 5 | `https://androidpctv.com/firmware-x88-pro-20-rk3566/` | Android 11, "ROM 1.0.1" dated 2021-05-14; page claims 4/8 GB "DDR3", 32/64/128 GB, dual-band AC, BT 4.2 | Not stated on the page; link target is `14dx01V70W8ONYPMa2kGURuooJ_zZ_Scx` | Unknown (drive link only) | None published | None; page has no comments | Link is dead: HTTP 404, Drive page reads "the requested file does not exist". No size, no version file name, no hash. Page text conflicts with the unit (DDR type, RAM size) | **Dead link, unverifiable claim. Cannot be used** |
| 6 | `https://www.getdroidtips.com/x88-pro-20-tv-box-firmware/` | Android 11; package name `X88pro20_rk3566_4d32_11.0_ap6255_8821CS_20211122_r1`; page claims 8 GB RAM / 128 GB ROM | "910 MB"; three rows, two with links: `X88pro_rk3566_4d8_11.0_ap6255_20210424_r1` (no href at all), `..._4d32_..._20210730_r2` (`1f21_URvddrUoHLQPyHFMUguvEUY-ozn_`), `X88pro20_..._20211122_r1(X88pro20 open ADB).7z` (`14dx01V70W8ONYPMa2kGURuooJ_zZ_Scx`) | A `.7z` archive, contents unknown | None published | None found; comments are moderated and not visible | Both links dead: `1f21_…` returns HTTP 403 "this document has violated our Terms of Service" (a Google takedown, not a permissions quirk); `14dx01…` is the same deleted file as rank 5. The first row has no link. File names describe a 4 GB / 32 GB build with AP6255 or 8821CS Wi-Fi. Page directs the reader to download Windows "Rockchip Batch Tool v1.8" and "Driver Assistant v4" executables from the same site | **Dead links, one removed by Google, wrong configuration, and a Windows-executable download path. Not usable and not safe** |
| 7 | `https://4pda.to` (the usual place for full dumps of these boxes) | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | Site returns HTTP 403 to this host (bot wall). Nothing could be read or verified | **UNKNOWN. Not assessed, not trusted, not used** |
| 8 | `chinagadgetsreviews.com`, `freaktab.com`, `androidfilehost.com` and the general class of "firmware download" aggregators | Typically "Android 11 / 8 GB" with no build ID | Typically `update.img` or `update.zip` with no version in the name | Unknown | Almost never published; where published, unverifiable | No first-hand report found | Generic file hosts, interstitial ad pages, "download manager" installers, bundled Windows `.exe` tools, no build ID, no board revision, no hash, content copied between sites | **Rejected without download.** A `update.img` from an unknown party can carry a loader for different DRAM and can carry malware |

Note on ranks 5 and 6: both sites link the *same* Google Drive file
(`14dx01…`), and a second, independent-looking file (`1f21…`) was removed by
Google for a terms violation. Two sites citing one vanished file is not two
sources; it is one file copied between aggregators. That reduces confidence in
the whole class rather than adding to it.

## Container formats, and why the format matters here

A retail Rockchip image is normally one of:

- `update.img` in an **RKFW** header, containing an embedded **RKAF** partition
  set with the loader, `parameter.txt`, and each partition. This is what
  `RkBatchTool`/`upgrade_tool` consume and what a full flash rewrites.
- A **zip** of that image, or a `.7z`/`.rar` wrapper around it.
- Loose partition images (what rank 1 is). These are not flashable as a single
  unit, but they are exactly what is needed for inspection.

None of the web candidates could be downloaded, so for every one of them the
container format is UNKNOWN rather than "believed to be RKFW". This matters
because the loader inside an RKFW is the part that can make a box unbootable,
and it is the part an aggregator site is least likely to have kept correct for
a given hardware revision.

## Safety

A firmware image is not data. It is code that runs before the operating system,
with full access to DRAM timing, the boot chain and the partition table.

- **Loader and DDR mismatch.** The idblock at offset 32 KiB of a Rockchip image
  carries DDR init and the SPL loader. Init written for 4 GB of a different DRAM
  type will not train this box's 6 GiB. The result ranges from a hang to a
  boot loop; recovery then depends on MaskROM being reachable on the OTG port,
  which is still INFERRED for this unit (the physical port mapping was
  established, the MaskROM path was not tested).
- **Partition table damage.** An `update.img` carries its own `parameter.txt`.
  Flashing it repartitions the eMMC to the layout of the source board. On this
  unit the current layout holds the only verified copy of the stock system.
- **Bootloader and TEE.** `uboot` on this box is a FIT image that appears to
  contain U-Boot together with TF-A BL31 and OP-TEE. On this unit `trust`,
  `mmcblk2boot0` and `mmcblk2boot1` are all zeros, so that FIT holds the only
  copy of the trusted-firmware stage. Writing a foreign FIT replaces the
  bootloader and the TEE that Keymaster, Gatekeeper and Weaver depend on, and
  there is nothing underneath to fall back to.
- **Malware.** Aggregator images are an established malware vector, and this
  product family is not clean by reputation: the sister model X88 Pro 10 is
  named in BADBOX reporting as a device shipped with firmware-level malware
  (REPORTED by the community project
  `github.com/metajemo/x88pro-android16`, not independently verified here). The
  stock image on this unit already contains components the project has flagged:
  a vendor `abc` daemon with `persist.sys.rootservice=1`, an Adups FOTA client
  and an app-market client (RISKS R22 and R23). Reflashing an unknown image does
  not remove that class of component; it adds an unaudited one.
- **Tooling.** The instructions on both aggregator pages require running
  Windows executables obtained from the same site. Those are unaudited binaries
  with system-level USB access. Nothing from a firmware page is to be executed,
  installed or run, on the build VM or anywhere else.
- **Never flash.** No candidate here may be written to the device. Extraction of
  files from a package is acceptable; running vendor binaries out of a package
  is not.

## Recommendation

1. **Do not download a firmware image.** No reachable source is trustworthy, and
   the two that are most often cited are dead, one of them removed by Google.
2. **Use what is already held.** The verified eMMC backup of this exact unit
   already provides every artefact the download was wanted for:
   - bootloader: `uboot.img.gz` (FIT with U-Boot, BL31 and OP-TEE, INFERRED) and
     `head.img.gz` (GPT plus the `RKNS` idblock at sector 64, CONFIRMED);
   - partition table: the GPT in `head.img` and its backup in `tail.img`;
   - vendor kernel config: already read from the running kernel, which has
     IKCONFIG enabled (CONFIRMED, inventory item 15a);
   - stock device tree: already captured from the live tree (E5/E6) and
     reconciled in [LIVE_DT_RECONCILIATION.md](../recovery/LIVE_DT_RECONCILIATION.md).
   Extracting version strings from those images is a local, read-only operation
   with no download and no device access.
3. **If a second, independent image is ever genuinely needed**, obtain it through
   a channel that can be held responsible: the seller or OEM, in writing, with a
   build ID that matches `RQ2A.210505.003` or a documented successor; or a dump
   from a trusted maintainer of an identical 6 GiB / 128 GiB / RTL8821CS unit,
   published with a SHA-256. A 4 GB / 32 GB image is not a substitute even if it
   boots, because it does not describe this hardware.

## What would change this verdict

A source becomes usable only when all of the following hold, and they are
checkable before anything is run:

- A build ID or package name that encodes the 6 GiB / 128 GiB / RTL8821CS
  configuration, and a stated board revision.
- A published SHA-256 that matches after download, from a host that is not an
  ad-funded file locker.
- The container is inspectable without execution: the loader, `parameter.txt`
  and device tree can be read out and compared against rank 1 before any write.
- At least one first-hand report of the same image on the same variant, with the
  build fingerprint quoted.

Until then, the answer is the backup the project already has. It was taken from
this box, it is checksummed, and it has been re-verified offline.
