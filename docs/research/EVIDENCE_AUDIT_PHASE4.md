# Evidence audit: the Phase 4 boot investigation

Date: 2026-12-31. Mode: falsification and evidence grading, applied to the claims this
project has made about why a 6.1 kernel will not boot on this unit. Written because three
conclusions were announced during the session and later overturned by controls, so the
question is not "what do we believe" but "what is actually supported".

## Claims extracted

| # | Claim | Type | Evidence cited |
|---|---|---|---|
| 1 | The packer wrote a stale `recovery_dtbo_offset` into every earlier artifact | Causal | Header comparison: declared vs actual DTBO position on three images |
| 2 | A valid DTBO is **required** for the unit to boot at all | Causal | One control image: stock everything, DTBO removed, failed to boot |
| 3 | This retail box needs 1.8 V on `vccio1/4/6`, unlike Rockchip's demo tree | Comparative | Live device tree + runtime `regulator_summary`, two independent sources |
| 4 | Correcting those IO voltages is **not sufficient** to make 6.1 boot | Causal | Image G powered off |
| 5 | Kernel size is not the cause | Causal | Image D (16.99 MiB) failed like the 35.8 MiB builds |
| 6 | `0x10000000` is an acceptable load address | Existential | Image C (stock kernel there) reached the recovery UI |
| 7 | The bootloader is too old for 6.1 | Causal | **Refuted**: hand-off contract unchanged, Rockchip still ships 2017.09, ATF advertises PSCI 1.1 |
| 8 | Our hand-written device tree is fatal | Causal | `dtonly` and B: stock kernel + our tree, once without and once with a valid DTBO, both powered off |
| 9 | Our 6.1 kernel does not start | Existential | A and D: our kernel + stock tree + valid DTBO, both left the unit showing the bootloader screen |
| 10 | The loader uses its own addresses and ignores the header's | Causal | Initrd at `0x0A200000` while the header requests `0x11000000`; image C booting at a different kernel address than stock |
| 11 | Widevine L1 is unconfirmed and L3 likely (de-Googled builds lose streaming apps) | Predictive | Widevine HAL and TEE present, no keybox found in `/vendor` or `/system` |

## Falsification criteria

| Claim | What would disprove it | Test |
|---|---|---|
| 1 | Any earlier artifact with a correct offset | Re-read the header of each archived image |
| 2 | A DTBO-less image that boots | Repeat the control; ideally with two different kernels |
| 3 | A live tree or regulator table showing 3.3 V on those domains | Already read twice, both agree |
| 4 | An IO-corrected image that boots | **Done and failed** — the correction was necessary but not sufficient |
| 5 | A small kernel that boots while large ones fail | D failed, so size is not the discriminator |
| 6 | Any image that boots at that address | C booted there |
| 7 | A 6.1-specific hand-off requirement, or a vendor U-Boot newer than 2017.09 | Source read: neither exists |
| 8 | Our tree booting with a stock kernel | B powered off with a valid DTBO |
| 9 | A serial log showing our kernel executing | **Not yet possible** — this is the gap |
| 10 | Evidence that the loader does honour `kernel_addr` | The initrd address is suggestive, **not decisive** |
| 11 | A provisioned keybox readable by root, or a DRM test returning L1 | Not attempted |

## Evidence quality

| Claim | Grade | Key weakness |
|---|---|---|
| 1 | **A** | Direct measurement of files, reproduced on three images |
| 2 | **C** | **n = 1.** Only one such image was ever built and booted |
| 3 | **A** | Two independent sources agree, one of them runtime |
| 4 | **B** | One image, but a controlled build; the vendor tree differs from stock in other ways too |
| 5 | **B** | Only tests the *bootloader-failure* mode, not the power-off mode |
| 6 | **A** | A boot is decisive about the address |
| 7 | **B** | Inferred from source, not measured on this unit |
| 8 | **B** | Two runs, same tree — but see the competing explanation below |
| 9 | **D** | **Anecdote.** "The bootloader screen" is testimony, not a measurement; it is equally consistent with the kernel starting and dying instantly |
| 10 | **C** | Correlational; the addresses could be decided elsewhere |
| 11 | **C** | Absence of a keybox file is weak evidence — it may live in a secure partition |

## Bias check

| Bias | Where | Impact |
|---|---|---|
| **Confirmation bias** | Claims 2, 8, 9 | Each was announced as settled within minutes of a single observation, twice before the control that later overturned it |
| **Anchoring** | Claim 7 | The "bootloader is too old" hypothesis survived several contrary observations before source evidence displaced it |
| **Availability** | Claim 2 | The DTBO defect was vivid and recent, so it was promoted to "the" explanation |
| **Sunk cost** | The whole session | Ten image permutations were built before the cheap discriminating measurements were taken |

## Competing explanations

| Evidence | Proposed explanation | Alternatives |
|---|---|---|
| Unit shows the bootloader screen after a 6.1 image | The loader never jumped to the kernel (#9) | 1. The kernel started and faulted within milliseconds; the SoC reset and U-Boot re-ran, producing the same screen. 2. The loader rejected the image for a header/size reason we have not checked. **All three are visually identical.** |
| Our tree + stock 4.19 kernel powers off (#8) | Our tree is fatal | 1. Our tree was compiled from a 6.1 kernel's sources, so it may be *incompatible with 4.19* rather than universally fatal. 2. A 6.1 binding the 4.19 kernel misinterprets could program a clock or domain wrongly. |
| Rockchip's own kernel and tree also power off | The tree is not the issue | 1. The demo tree is for a different board (IO voltages proved this). 2. Both trees share a 6.1-era structure the 4.19-era boot path mishandles. |
| Initrd lands at `0x0A200000`, not the header's `0x11000000` | The loader ignores header addresses (#10) | 1. The loader honours `kernel_addr` but chooses the initrd address itself. 2. The kernel relocates and the DT records the relocated value. |

## Verdict

**Overall evidence strength: moderate for what is eliminated, weak for what remains.**

Solid: the packer was broken (#1), the unit needs 1.8 V there (#3), the address is fine
(#6), size is not the discriminator (#5), the bootloader generation is not the cause (#7).

**Not solid, and acting on them as if they were is what made today expensive:**

- **#9 is grade D.** "It did not boot" is not evidence about the kernel, because the two
  candidate mechanisms are visually identical. Every conclusion layered on it inherits
  that weakness.
- **#2 is n = 1.** A required DTBO is a surprising claim and deserves a second image.
- **#8 is likely true but narrower than stated.** "Fatal" may really mean "incompatible
  with a 4.19 kernel", which changes what to fix.

## Recommendations, in order

1. **Serial console, control first.** S3 (stock kernel) proves the capture path, then S1
   distinguishes "loader never jumped" from "kernel died instantly". That single
   observation converts #9 from grade D to grade A and decides everything downstream.
2. **Say which mechanism, not just "it failed".** From now on a result is recorded as
   `booted` / `power-off` / `no-serial-output` / `bootloader-screen`, and the last is
   explicitly marked ambiguous until serial exists.
3. **Re-test #2 with a second image** when convenient — it is cheap and it is currently a
   one-observation claim carrying a lot of weight.
4. **Retest #8 against a 6.1-capable kernel**, since "fatal" and "incompatible with 4.19"
   demand different work.

## Post-audit correction, same day

While looking for statements elsewhere in the repository that this session had
contradicted, the answer was already recorded and I had missed it. `RAM_BOOT_READINESS.md`
and `BUILD_LEDGER.md` carry a disassembly finding: this board's `boot_android` path reads
**`kernel_addr_r`** (value `0x00a80000`) and rounds it down to `0x00a00000`. `android_addr_r`
is not used.

That corrects claims #6 and #10 above, and it corrects how they should be worded:

| Claim | Recorded as | Correct statement |
|---|---|---|
| #6 | "`0x10000000` is an acceptable load address" | The header's `kernel_addr` is **ignored**, so image C booting says nothing about that address. It says the field is unused. |
| #10 | "The loader probably uses its own addresses" | **Confirmed by disassembly**, not by inference from the initrd address. The loader places the kernel at `0x00a00000` regardless of the header. |

Two consequences:

1. **Every experiment that varied `kernel_addr` was meaningless.** That includes the
   earlier effort reasoning about 2 MiB alignment of that field, and it includes
   `layout-stockaddr` versus `layout`. The field can be set to anything without effect.
2. **The `final61` power-off was never caused by its address**, and neither was anything
   else attributed to placement. The "loader destination" question that Phase 4 was said to
   be blocked on was answered before this session began, and the artefacts were built
   against a value the loader overwrites.

This is a second instance of the same failure mode the audit is about: a conclusion drawn
from one system's behaviour without checking what the project had already measured.
