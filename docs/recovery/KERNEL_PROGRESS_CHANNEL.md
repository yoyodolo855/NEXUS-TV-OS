# A progress channel without a serial console: the status LED

> **Status 2027-01-01: serial console is now the primary instrument.** The UART adapter
> captured the complete 6.1 diagnostic boot. The LED-marker kernel was built and booted
> (`6.1.172-nexus-led` reached 3.49 s), but the marker result was not needed once serial
> worked. This page is kept for the marker design and the alternatives table.

Prepared 2026-12-31. The problem this solves: we cannot tell whether a 6.1 kernel
**executes at all** on this unit, because every symptom looks the same on a screen that
shows the bootloader's own logo, and the unit is unreachable afterwards. The serial
console answers this, but we do not have the adapter yet and the question blocks
everything else.

This is a way to get the same one-bit answer from hardware that is already present.

## The idea

The board has two GPIO-driven LEDs described in its own device tree:

| Node | GPIO controller | Physical base | Pin | Notes |
|---|---|---|---|---|
| `work-led` | `/pinctrl/gpio@fdd60000` | **`0xfdd60000`** | **19** | trigger `none` |
| `ir-led` | `/pinctrl/gpio@fe770000` | `0xfe770000` | 21 | `default-state = "off"` |

A GPIO is a handful of memory-mapped registers. On Rockchip the bank layout puts the data
register at `+0x0000` and the direction register at `+0x0004`:

```
base + 0x0004 = direction   (1 = output)
base + 0x0000 = data        (1 = drive high)
```

So the whole channel is:

```
write 1<<19 to 0xfdd60000 + 4      # pin 19 becomes an output
write 1<<19 to 0xfdd60000 + 0      # drive it high -> LED on
```

**Why this works where a console does not:** these are plain physical-address writes with
no driver, no clock framework, no MMU translation, no userspace. They can be executed by
the kernel's **first instructions**, before anything that can fail. If the LED changes at
all, the CPU executed our code. If it never changes, it did not.

## Encoding more than one bit

One bit ("it started") is already the answer we lack. Counting gives progress:

| Blinks | Milestone |
|---|---|
| solid on | entered the kernel at `primary_entry` |
| 1 blink | reached C: `start_kernel` |
| 2 blinks | reached `setup_arch` completion |
| 3 blinks | reached driver init |
| steady | reached init |

A human watching counts them. That is a 3-bit progress counter delivered by a 2-dollar
part that is already soldered to the board.

## Where the code goes, and why there

**Before the MMU is enabled.** At `primary_entry` in `arch/arm64/kernel/head.S` the
kernel still runs at physical addresses with translation off, so `0xfdd60000` can be
stored to directly. After the MMU is on, that same store would fault: the linear map
covers RAM, not device MMIO, so a driver-less store is no longer possible until `ioremap`
works, which is far later.

Proposed patch, deliberately minimal and guarded:

```asm
/* arch/arm64/kernel/head.S, at primary_entry, behind a diagnostic Kconfig */
#ifdef CONFIG_NEXUS_LED_MARKER
	mov	x9, #0xfdd60000
	mov	w10, #(1 << 19)
	str	w10, [x9, #4]		/* direction: output */
	str	w10, [x9, #0]		/* data: high -> LED on */
#endif
```

Later milestones reuse the same two registers with a delay loop, or simply leave the LED
solid, since "solid" already proves execution.

## Risks, stated plainly

1. **The GPIO bank may not be clocked or powered at that point.** If its clock is gated,
   the store could fault or hang the bus. Mitigation: the loader already configured this
   bank for the LED, so it is very likely enabled; and the first test can be done from
   *Android* first (below) to prove the bank and pin are live before any kernel is built.
2. **The LED may not be populated on this chassis.** Some variants omit it.
3. **Active level is assumed high** because the device tree's `gpios` entry has flags 0.
   If the LED is wired active-low, the polarity is inverted but still informative.
4. **Writing the LED has no persistence**, so it proves "this boot", not "some boot".

## Test it first, harmlessly, from Android

Before any kernel change, the same pin can be exercised through the running system, which
costs nothing and is reversible:

```sh
adb shell 'ls /sys/class/leds/'
adb shell 'echo 1 > /sys/class/leds/work/brightness'   # LED on?
adb shell 'echo 0 > /sys/class/leds/work/brightness'   # LED off?
```

If the LED responds, the bank, pin and polarity are confirmed and the kernel patch is
worth building. If nothing happens, this channel is dead and we fall back to the others.

## The alternatives, and why they are worse

| Channel | Why not first |
|---|---|
| **serial console** | Needs an adapter and wiring; it is the right long-term answer |
| **pstore / ramoops** | Written by the kernel, but read only after a reboot, and the bootloader re-initialises DRAM, so the contents are lost — measured empty after a failed boot |
| **PMUGRF latch register** | Survives a warm reset and is readable from Android, but our failures were **power losses**, which clear it; useful only as a secondary, and it risks the reboot-mode register which U-Boot reads |
| **framebuffer paint** | Would prove execution and could carry more state, but depends on knowing the scanout address and pixel format the loader left behind; worth doing after the LED |
| **netconsole** | Needs Ethernet on the unit and only reports once the kernel reaches network init — the case we most want to observe is earlier |

## What this changes

If the LED lights when a 6.1 image is booted, then **the kernel executes**, the loader is
proven to hand over correctly, and the whole search moves to what the kernel does after
entry — which is a normal debug problem rather than a black box. If the LED stays dark
through every image, the hand-over is proven dead without a serial cable.

Either result is worth more than another image permutation.
