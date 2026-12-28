# U-Boot load-path audit — supporting page

Status: offline disassembly of the stored payload only.
Scope: the evidence trail for how this board's U-Boot chooses Android component
destinations, and for what the fastboot `boot` verb does. It does not restate the
conclusions; those are recorded once, in
[RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md):

- [§ The loader ignores v2 header addresses](RAM_BOOT_READINESS.md#the-loader-ignores-v2-header-addresses)
- [§ `fastboot boot` only arms a reboot](RAM_BOOT_READINESS.md#fastboot-boot-only-arms-a-reboot)

The measurement record is in
[EVIDENCE_LOG.md § 2026-12-25 U-Boot load-path audit](EVIDENCE_LOG.md#2026-12-25--u-boot-load-path-audit-offline-disassembly).

Independently spot-checked: the `0xa84c20` boot-mode write and the absent header
address constants were re-verified by hand on the same binary.

## Scope and question

Read-only static disassembly of the stored U-Boot payload on the build VM. The
question was whether `fastboot boot <layout.img>` honors the load addresses in an
Android v2 boot header (`0x10008000`, `0x11000000`, `0x10f00000`, `0x11f00000`),
or uses the fixed U-Boot environment addresses (`kernel_addr_r=0x00a80000`,
`ramdisk_addr_r=0x0a200000`, `fdt_addr_r=0x0a100000`).

## 0. Artifact and method

* Binary: the U-Boot payload extracted from the stored stock FIT (`uboot`
  partition, first payload at byte `0xe00`, length `0x1218b0`).
* **SHA-256:** `18481342b0aff97e0a1014a18765a03b33fb640af184b8c3f0a2668145333c6f`
* **Size:** `1185968` bytes
* **Identity:** `board=evb_rk3568`, `vendor=rockchip`, `soc=rockchip`,
  `cpu=armv8` (from the embedded default env at file offset `0xabce28`:
  `board=evb_rk3568`, `board_name=evb_rk3568`)
* Raw ARM64 image, load VA base **`0xa00000`** (`--adjust-vma=0xa00000`).
  All VAs below = file offset + `0xa00000`. (`strings -t x` prints file
  offsets; VAs quoted here already have `0xa00000` added.)

Tooling: `aarch64-linux-gnu-objdump -D -b binary -m aarch64 -EL`, plus a custom
ADRP+ADD xref resolver and jump-table decoder.

## 1. Fastboot command table

Fastboot upload parser at `0xa880d0` scans a command table at `0xabc320`
(stride 16 bytes: `{name_ptr, handler_ptr}`):

```
entry  4 @0xabc360: name="boot"      handler=0xa88998
entry  2 @0xabc340: name="download:" handler=0xa88b50
entry  0 @0xabc320: name="reboot"    handler=0xa89e48
```

`"boot"` → **`0xa88998`**:

```
  a88998: adrp x0, 0xb74000            ; &fastboot global client struct
  a8899c: ldr  x0, [x0, #568]
  a889a0: ldr  x1, [x0, #152]
  a889a4: adrp x0, 0xa87000
  a889a8: add  x0, x0, #0xe48          ; {tx} state
  a889ac: str  x0, [x1, #32]           ; install .boot callback
  {
  a889b0: adrp x0, 0xae2000
  a889b4: add  x0, x0, #0x466          ; "FAIL"  (0xae2466)
  a889b8: b    0xa87f90                ; fastboot_response("FAIL", ...)
  }
```

The `boot` verb sets up the fastboot transfer state and, in the download path,
drives transfer completion `0xa88c28`, which calls the device boot callback
`[x0+0x20]` = `0xa84c20`.

**`0xa84c20`:**

```
  a84c20: str   wzr, [x1, #512]
  a84c24: cmp   w0, #0x3
  a84c28: mov   w0, #0xc300
  a84c2c: movk  w0, #0x5242, lsl #16    ; w0 = 0x5242c300  (magic)
  a84c30: csel  w0, w0, w2, ne
  a84c34: dmb   sy
  a84c38: mov   x1, #0x200
  a84c3c: mov   x3, #0x0
  a84c40: movk  x1, #0xfdc2, lsl #16    ; x1 = 0x00000000fdc20200
  a84c44: mov   w2, #0x0
  a84c48: str   w0, [x1]                ; *(u32*)0xfdc20200 = 0x5242c300
  a84c4c: mov   x1, #0x0
  a84c50: mov   x0, #0x0
  a84c54: b     0xa4c158                ; tail-call with all-zero args
```

`0xfdc20000` is the RK3568 **`pmugrf`** syscon (confirmed against `uboot-fdt.dts`
line 106, `syscon@fdc20000`, `compatible="rockchip,rk3568-pmugrf"`, reg
`0xfdc20000` len `0x10000`). `0xa4c158` → `0xa4c100` runs a bootm state dispatcher
with a NULL image pointer; the handler lookup fails and it resets.

Everything the fastboot path does with a downloaded image is a transfer into a
fixed staging buffer (`0xa88b50`/`0xa88c28`); there is no "honor header addresses
and jump" path.

## 2. The Android image loader — the only code that touches header fields

The only routine family that parses the `ANDROID!` v0/v1/v2 header and copies
components into RAM is reached exclusively from `bootm` (`boot_get_*`), not from
fastboot:

* Android format detector: `0xa26404` (checks magic `0x56190527`, then
  `"ANDROID!"` via `0xa27674`); returns **3** = Android.
* bootm dispatch: `0xa193d8` → format 3 → `0xa19730` → `0xa27474` (full Android
  load) / `0xa27318` (per-component `.load`).
* **Callers of `0xa27474` in the entire image: exactly one — `0xa19750` (the
  bootm Android branch).**

  ```
  a19750: bl 0xa27474        ; android_image_load(images, addr, &start, &end)
  ```

* Callers of `0xa27318` (`android_image_load_components`): `0xa27860`,
  `0xa2794c` (both inside the Android load flow).

### 2.1 Per-component copy engine `0xa26c70`

`0xa26c70(w0=component, x1=hdr, x2=hdr_img_size, x3=dest_out, x4=?)` dispatches
on `w0` via a jump table at `0xad7cf0`:

| component | jump target | role | source-size field read | destination address source |
|---|---|---|---|---|
| 0 | `0xa26cf0` | kernel | header off **8** (`kernel_size`, 0x08–0x0b) | **`env_get_addr("android_addr_r")`** |
| 1 | `0xa26ee0` | ramdisk | header off **16** (`ramdisk_size`, 0x10–0x13) | **`env_get_addr("ramdisk_addr_r")`** |
| 2 | `0xa26ff8` | second | header off **24** (`second_size`, 0x18–0x1b) | `malloc` buffer (`brk`/`malloc` at `0xa24f98`), not a header address |
| 3 | `0xa27094` | (dtbo in-image) | header off 1632 (`0x660` recovery_dtbo size) | `malloc` buffer |
| 4 | `0xa27208` | dtb/fdt | — | **`env_get_addr("fdt_addr_r")`** (compared to `state->images.ft_addr[0]`) |
| 5 | `0xa27138` | (dtbo secondary) | header off 1648 (`0x670`) | `malloc` buffer |

Component handler bodies:

**Kernel (type 0) `0xa26cf0`:**

```
  a26cf0: ldrb w21,[x19,#8]             ; kernel_size bytes 0..3
  a26cf8: ldrb w0, [x19,#9]
  a26d04: ldrb w21,[x19,#10]
  a26d0c: ldrb w21,[x19,#11]            ; -> x21 = kernel_size (v0 8..0xb)
  a26d14: adrp x0, 0xae4000
  a26d1c: add  x0, x0, #0x4a8           ; x0 = "android_addr_r"  (0xae44a8)
  a26d20: bl   0xa1611c                 ; env_get_addr("android_addr_r")
  a26d24: add  x21, x21, x24            ; offset += (page-1)
  a26d28: mov  x28, x0                  ; dest = env value
  a26d34: udiv x21, x21, x26            ; page-round index
  a26d40: mul  x2, x26, x21             ; src_off = page * index
  a26d50: mov  x1, x28                  ; x1 = DEST = android_addr_r
  a26d60: bl   0xa9b8e0                 ; copy(type=0xb, dest, src_off, size)
```

**Ramdisk (type 1) `0xa26ee0`:**

```
  a26ef4: ldrb w20, [x19,#10]
  a26efc: ldrb w20, [x19,#11]           ; ramdisk_size (off 0x10..0x13)
  a26f34: adrp x0, 0xadb000
  a26f38: add  x0, x0, #0x55e           ; "ramdisk_addr_r" (0xadb55e)
  a26f3c: bl   0xa1611c                 ; env_get_addr("ramdisk_addr_r")
  a26f90: add  x28, x28, x0             ; (v>2) += header_off
  a26f98: tst  x28, x24                 ; align dest
  a26fe0: bl   0xa9b8e0                 ; copy(type=8, dest=ramdisk_addr_r, ...)
```

**dtb (type 4) `0xa27208`:**

```
  a27210: adrp x0, 0xae4000
  a27214: add  x0, x0, #0x826           ; "fdt_addr_r" (0xae4826)
  a27218: bl   0xa1611c                 ; env_get_addr("fdt_addr_r")
  a2721c: ldr  x1, [x18, #192]          ; state->images.ft_addr[0]
  a27220: cmp  x1, x0                   ; compare against board fdt addr
```

`0xa1611c` = `env_get_addr()`: calls `env_get(name)` (`0xa15978`) then
`simple_strtoull(value,NULL,16)` (`0xab5030`); returns 0 if the variable is absent.

### 2.2 Exhaustive header-offset read audit (load region `0xa26c70`–`0xa27474`)

Decoding every `ldr/ldrb [x19, #N]` in the Android load region and
de-duplicating:

```
offset   8 (0x08) .. 11 (0x0b): 6× each  -> kernel_size
offset  16 (0x10) .. 19 (0x13): 6× each  -> ramdisk_size
offset  24 (0x18) .. 27 (0x1b): 3× each  -> second_size
offset  36 (0x24) .. 39 (0x27): 1× each  -> page_size
offset  40 (0x28) .. 43 (0x2b): 4× each  -> header_version
offset 1632 (0x660) .. (0x663): 2× each  -> recovery_dtbo size
offset 1648 (0x670) .. (0x673): 1× each  -> dtb size
offset 1664 (0x680) .. (0x687):          -> header/recovery offsets
READS OF ADDRESS FIELDS 0xc / 0x14 / 0x1c / 0x3c (kernel_addr, ramdisk_addr,
second_addr, dtb_addr):  NONE
```

The `0x10008000`/`0x11000000`/`0x10f00000`/`0x11f00000` values likewise do not
appear as code immediates anywhere.

## 3. The `0x10008000` sentinel question

Searched the whole 1,185,968-byte image for:

* the 32-bit literal `0x10008000` (LE `00 80 00 10`) in data/literal pools →
  **0 hits**
* the string `10008000` in the full disassembly → **0 hits**

The Rockchip "header+page" behaviour found in some trees is a *fastboot download
staging* heuristic, not an address sentinel in this build, and plays no role in
choosing a load destination here.

## 4. Reservation / Sysmem / LMB rejection on relocation

* The copy primitive used by every component is `0xa9b8e0` → `0xa9aed0` (an
  `image_read`/block-read into a caller-supplied destination). It copies to the
  given pointer; it is not an allocator and does not validate or reject the
  destination.
* This build uses Rockchip's **Sysmem/Bidram** allocator, not LMB. Present
  strings: `Sysmem Error: … alloc is overlap with existence`, `Bidram Error: …`,
  `LMB.reserved[]…` (debug print only). No `arch_lmb_reserve`/`lmb_reserve`
  gating was found on the Android component-copy path.
* Component destinations are taken verbatim from `env_get_addr(...)`; the loader
  does not call a reserve/check before `0xa9b8e0`. The `malloc`-backed
  second/dtbo buffers are separate.

## 5. Confidence table

| # | Claim | Confidence | Basis |
|---|-------|-----------|-------|
| **a** | Header load addresses (`kernel_addr`, `ramdisk_addr`, `second_addr`, `dtb_addr` @ 0xc/0x14/0x1c/0x3c) are honored | **CONFIRMED = NO** | Exhaustive offset-read audit of `0xa26c70`–`0xa27474` shows **zero** reads of 0xc/0x14/0x1c/0x3c; header read only for sizes/version. |
| **b** | Component copy destinations | **CONFIRMED** | kernel → `env_get_addr("android_addr_r")` (`0xa26d14`/`0xa26d20`); ramdisk → `env_get_addr("ramdisk_addr_r")` (`0xa26f38`/`0xa26f3c`); dtb → `env_get_addr("fdt_addr_r")` (`0xa27214`/`0xa27218`); second/dtbo → `malloc` (`0xa24f98`). |
| **c** | `0x10008000` treated as `header+page` sentinel | **CONFIRMED = NO** | 0 occurrences of the constant `0x10008000` or literal bytes `00 80 00 10` in the entire image; no such branch. |
| **d** | Any reservation (Sysmem/LMB/`arch_lmb_reserve`) rejecting the relocated destination | **STRONG INFERENCE = none on the copy path** | Copy primitive `0xa9b8e0`→`0xa9aed0` is a plain read-into-destination; no reserve/validate call precedes it; Sysmem overlap checks exist only inside the Sysmem allocator (not invoked for env-sourced dests). Not exhaustively proven for every bootm sub-state. |
| **e** | `fastboot boot` boots the downloaded buffer in place via `bootm` | **CONFIRMED = NO** | `0xa84c20` writes boot-mode magic `0x5242c300` to `pmugrf+0x200` (`0xfdc20200`) and tail-calls `0xa4c158(0,0,0,0)`; it arms a reboot, it does not `bootm` the RAM buffer. |
| **f** | Whether `fastboot boot` even reaches the Android loader | **STRONG INFERENCE = via the subsequent reboot into staged layout only** | The Android loader `0xa27474` has exactly one caller (`0xa19750`, bootm `boot_get_*`); no fastboot path calls it directly. The actual load therefore happens on the next boot (e.g. `boot_android`/`bootcmd`), and that path uses env addresses. |
| **g** | Default env address values on this board | **CONFIRMED** | `kernel_addr_r=0x00a80000`, `ramdisk_addr_r=0x0a200000`, `fdt_addr_r=0x0a100000`, `kernel_addr_c=0x04080000` (file offset `0xbced7`/`0xbcf09`/`0xbce9c`/`0xbcef0`). `android_addr_r` has **no** default in the embedded env (only its name string `0xae44a8`; no `android_addr_r=` literal anywhere). |
| **h** | Where `android_addr_r` is set at runtime | **UNKNOWN** | No `android_addr_r=` literal and no `env_set("android_addr_r")` xref exists in the image (only 3 read sites in the loader). It must be injected at runtime (board env import / resource partition / script), which is outside this binary. If left unset, the kernel component takes the `"No memory for image(%d)"` error path at `0xa26ec0`. |

## 6. Boundaries of this audit

- The audit covers the stored payload only. Whether the fastboot `boot` handler
  and the Android image handler are reachable in the `2017.09-gda9cccb-210610`
  build, and what the download staging limit is, are NOT TESTED. The public
  Rockchip `u-boot` snapshot at
  [00fc4eee](https://github.com/rockchip-linux/u-boot/commit/00fc4eee1a7fa3322621b793248769723baa97c1)
  is a different revision and is INFERRED reference behaviour only.
- Conclusion (a), together with that the header addresses are inert on this board,
  invalidates any placement argument built on them, including the "clean
  relocated header" screen result. What replaces such an argument is recorded in
  [RAM_BOOT_READINESS.md](RAM_BOOT_READINESS.md#what-a-handoff-requires). The
  host-built artifact whose declared fields repeat the destinations above is
  named, with hashes, in
  [HARDWARE_HANDOFF_STEPS.md § Handoff artifact](HARDWARE_HANDOFF_STEPS.md#3-handoff-artifact);
  the agreement between its fields and `boot_android` is a property of the
  values, not evidence that the loader reads them.

## Appendix — key exact snippets relied on

`env_get_addr` (`0xa1611c`):
```
  a1611c: ... bl 0xa15978        ; env_get(name)
  a16134: cbz x0, 0xa1614c        ; absent -> return 0
  a16148: b  0xab5030             ; simple_strtoull(val,NULL,16)
```

Kernel dest (`0xa26d14`):
```
  a26d14: adrp x0, 0xae4000
  a26d1c: add  x0, x0, #0x4a8     ; "android_addr_r"
  a26d20: bl   0xa1611c
```

Ramdisk dest (`0xa26f34`):
```
  a26f34: adrp x0, 0xadb000
  a26f38: add  x0, x0, #0x55e     ; "ramdisk_addr_r"
  a26f3c: bl   0xa1611c
```

dtb dest (`0xa27210`):
```
  a27210: adrp x0, 0xae4000
  a27214: add  x0, x0, #0x826     ; "fdt_addr_r"
  a27218: bl   0xa1611c
```

Fastboot `boot` boot-mode write (`0xa84c20`):
```
  a84c28: mov  w0, #0xc300
  a84c2c: movk w0, #0x5242, lsl #16   ; 0x5242c300
  a84c40: movk x1, #0xfdc2, lsl #16   ; 0x00000000fdc20200  (pmugrf+0x200)
  a84c48: str  w0, [x1]
  a84c54: b    0xa4c158
```

## `boot_android` disassembly (2026-12-26, read from the live partition)

Saturday 2026-12-26: the `uboot` partition was read over root ADB and its first
payload at byte `3584` (length `1185968`) hashed to
`18481342b0aff97e0a1014a18765a03b33fb640af184b8c3f0a2668145333c6f`, identical
to the copy audited above. The live loader is therefore the analysed binary.

The compiled `boot_android` command is found through the command table row at
`0xb1ce20` (name `0xaebfae`, handler `0xa08580`). Its disassembly settles the
question that this page previously left UNKNOWN.

```
a085ec: adrp x0, 0xadb000
a085f0: add  x0, x0, #0x550        ; "kernel_addr_r"
a085f4: bl   0xa15978              ; env_get("kernel_addr_r")
a085f8: cbz  x0, 0xa08644          ; unset -> fallback below
a085fc: mov  w2, #0x10
a08600: mov  x1, #0x0
a08604: bl   0xab5030              ; simple_strtoull(value, NULL, 16)
a08608: and  x20, x0, #0xfffffffffff80000   ; round DOWN to 2 MiB
...
a08644: mov  x0, #0x800
a08648: movk x0, #0xc0, lsl #16    ; 0x00c00800, the fallback base
a0864c: b    0xa08608              ; also rounded down
...
a08650: mov  x1, x20
a08654: bl   0xa29d04              ; load the Android image at that base
```

Findings, each CONFIRMED from the disassembly:

1. **`boot_android` reads `kernel_addr_r`, not `android_addr_r`.** The
   `android_addr_r` name that appears once in the payload is used only by the
   `bootm` Android loader examined earlier. The normal boot path this board
   actually runs (`bootcmd=boot_fit;boot_android ${devtype} ${devnum}`) uses
   `kernel_addr_r`.
2. **The base is rounded down to a 2 MiB boundary**, which satisfies the ARM64
   `text_offset` alignment rule for a relocatable `text_offset=0` image.
3. **`kernel_addr_r=0x00a80000` rounds to `0x00a00000`**, and the unset
   fallback `0x00c00800` rounds to `0x00c00000`.

Consequences for the diagnostic kernel:

| Placement | Kernel span | Verdict |
|---|---|---|
| `kernel_addr_r` present, `0x00a80000` -> `0x00a00000` | `0x00a00000`-`0x02c2a008` | Fits bank 1 (`0x00200000`-`0x083fffff`) and avoids the staging buffers, CMA and both bank holes. |
| `kernel_addr_r` unset -> `0x00c00000` | `0x00c00000`-`0x02e2a008` | Same bank, still clear of everything reserved. |

The stock 31,318,024-byte kernel at `0x00a00000` ends at `0x027de008`, also
clear. The earlier "blocked" result came from screening the **header** address
`0x10008000`, which this path never reads.

**This reduces, but does not close, gate 6.** Placement is now understood from
the loader's own code. Still unproven: whether the loader accepts an image of
this size at that base (reservation, relocation and `bootm`-versus-`boot_android`
component handling), and whether the board returns to Android after a failed
run. Those need a hardware attempt, not more static analysis.
