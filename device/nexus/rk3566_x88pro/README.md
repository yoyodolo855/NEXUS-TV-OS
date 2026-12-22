# device/nexus/rk3566_x88pro

AOSP device configuration. **Not started**: waits for confirmed hardware and the Phase 3 decision.

## Contents

| Path | Status |
|---|---|
| `dts/rk3566-nexus-x88pro.dts` | Board device tree, DRAFT. Compile PASS (2026-12-21), boot NOT TESTED. Do not flash. Notes: `docs/hardware/NEXUS_DT_NOTES.md` |

To build it, copy the file into a kernel tree's `arch/arm64/boot/dts/rockchip/` and add it to the Makefile there, or compile it outside the tree with `cpp` + `dtc` and the tree's include paths (method in `NEXUS_DT_NOTES.md`).
