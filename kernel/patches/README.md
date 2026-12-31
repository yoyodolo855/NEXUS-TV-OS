# Kernel patches

Patches against the pinned kernel trees. **None are applied by default**: the pinned trees
are kept exactly as their upstreams ship them, and a patch is applied only for a specific
build whose purpose is recorded here.

## Files

| Patch | Applies to | Purpose | Licence of the code |
|---|---|---|---|
| `0001-led-boot-marker.patch` | `kernel-hk-a14`, `arch/arm64/kernel/head.S` | Diagnostic-only: drives `work-led` (GPIO bank `0xfdd60000`, pin 19) high from the kernel's first instructions, as a boot-progress channel with no serial console | Original to this project, Apache-2.0 |
| `0002-rtw88-sdio-8821cs-backport.diff` | `kernel-hk-a14`, `drivers/net/wireless/realtek/rtw88/` and `include/linux/mmc/sdio_ids.h` | The 111-line core delta that lets mainline's `rtw88` SDIO implementation build on 6.1 | GPL-2.0, as part of the Linux kernel |
| `0003-rtw88-sdio-8821cs-imported-files.patch` | same tree, adds three files | `sdio.c`, `sdio.h` and `rtw8821cs.c` taken from Linux tag `v6.4` (`6995e2de6891`) | GPL-2.0, as part of the Linux kernel |

**On licensing.** This repository's original work is Apache-2.0. `0001` is original and
carries that licence. `0002` and `0003` are patches against, and contain, Linux kernel
sources that are **GPL-2.0**; they are carried here because a kernel patch cannot be
anything else, and they are kept as a patch series rather than merged into the tree so that
the distinction stays visible. Anyone shipping a kernel built with them is shipping GPL-2.0
code and must meet its obligations.

## Provenance

The originals are pinned by content, not by hope:

- `0002` was generated from a build that resolved every symbol and produced
  `rtw88_8821cs.ko` with vermagic `6.1.172` and the SDIO alias for 8821C.
- `0003`'s three files carry SHA-256 values recorded in
  [RTW88_SDIO_BACKPORT.md](../../docs/research/RTW88_SDIO_BACKPORT.md), which also records the
  upstream tags and commits.

## Applying

```sh
cd /path/to/kernel-hk-a14
git apply kernel/patches/0001-led-boot-marker.patch        # or whichever is wanted
# ... build ...
git checkout -- .                                          # leave the tree clean again
```

The pinned tree must be clean after every build. A build that leaves it modified will
silently contaminate the next one, and this has already happened once: an interrupted
session left the LED patch applied and the following build raced with it.

## Verification (2026-12-31)

Against the pinned tree at `3d9a2eac4`, with the tree clean beforehand:

| Check | Result |
|---|---|
| `git apply --check 0001-led-boot-marker.patch` | applies |
| `git apply --check 0002-... 0003-...` as one series | applies |
| Tree state afterwards | unchanged, 0 modified files |
| `0001` compiled | `head.o` built; marker confirmed in the disassembly and in the linked Image |
| `0002` + `0003` compiled | four modules, `rtw88_8821cs.ko` with vermagic `6.1.172` |

`git apply --check` reads the patches without writing them, so the tree is not touched by the
verification itself. Note that a patch staged under `/tmp` by one user and read by another
must be mode `644`; a `600` file makes `git apply` report "does not apply", which looks like a
content problem and is not.
