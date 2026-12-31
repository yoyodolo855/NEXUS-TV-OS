# Serial console: what to connect, what to capture, what it proves

Prepared 2026-12-31. This is the procedure for the first session with a USB-TTL adapter.
It exists because nine boot tests produced no usable evidence without one: a motionless
logo is consistent with "the loader never jumped to the kernel" and with "the kernel ran
and died", and those two causes need completely different work.

## The port and its settings

Read directly from the vendor device tree's `chosen` node:

```
earlycon=uart8250,mmio32,0xfe660000 console=ttyFIQ0
```

| Setting | Value | Why |
|---|---|---|
| UART | **UART2 at `0xfe660000`** | declared by Rockchip for this SoC |
| Baud | **1,500,000** | Rockchip's BSP default; unusual, and a common cause of "nothing on screen" |
| Frame | **8N1**, no flow control | standard for this SoC |
| Logic level | **3.3 V** | adapter must be 3.3 V, not 5 V |
| Wires needed | **GND, RX, TX** — three | see the warning below |

`serial@fe660000` reads `status = "disabled"` in **both** the stock 4.19 tree and the
vendor 6.1 tree. That is not a fault: the FIQ debugger owns that UART, which is why the
plain serial node is disabled. Our hand-written tree has **no `fiq-debugger` node at all**,
which is one more reason it produced no output anywhere.

## Wiring warning

**Do not connect the adapter's VCC to the board.** Connect only GND, and cross TX/RX
(board TX to adapter RX, board RX to adapter TX). The box is already powered by its own
supply; feeding 3.3 V into a powered board's rail is how hardware dies. If the header has
a VCC pin, leave it unconnected and use it only to confirm 3.3 V with a meter.

## Capture

On the owner's PC, 1,500,000 baud is the setting people most often get wrong. PuTTY:

```
Connection type: Serial
Serial line:     COM<n>
Speed:           1500000
Data bits 8, Stop bits 1, Parity None, Flow control None
```

Enable **Session logging to a file** before powering the box, so the earliest bytes are
not lost — the whole point is the first second. `picocom -b 1500000 /dev/ttyUSB0` with
`-l` logging is equivalent if a Linux machine is available.

## Test order, and why the control comes first

Three images are prepared with early console enabled. `earlycon` takes the UART address
explicitly, so it prints **before** the device tree is parsed and does not depend on any
console node being present or correct.

| Order | Image | Kernel | Tree | What it proves |
|---|---|---|---|---|
| 1 | **S3** | **stock 4.19** | stock | **The control. It must print.** If it does not, the adapter, baud, wiring or capture is wrong, and no other result can be trusted. |
| 2 | S1 | our 6.1 | stock | whether our kernel executes at all |
| 3 | S2 | vendor 6.1 | vendor, 1.8 V fixed | whether the vendor 6.1 kernel executes |

**S3 first is not optional.** Without a confirmed-working capture path, silence from S1 and
S2 means nothing — that exact mistake has already cost this project several tests.

## How to read the result

| Observation | Meaning |
|---|---|
| S3 prints, S1 prints | our kernel runs. Whatever fails, fails later, and the log says where. |
| S3 prints, S1 silent | **the loader never hands over to our kernel**, or the kernel dies before `earlycon`. This is the first genuinely decisive negative result available. |
| S3 silent | nothing is proven; fix the capture before drawing any conclusion |

The first lines of a working boot name the kernel version and the device tree model. If
the log stops mid-line rather than at a line break, note which line — that is usually
exactly where it died.

## What to send back

The raw captured text. Save to a file and paste it in full; do not summarise or trim the
first lines, and do not attempt to make it look tidy. If it is long, the first 200 lines
and the last 50 are enough, but say which part was cut.

## Windows walkthrough, start to finish

This is the whole procedure for the first session with the adapter. It assumes no prior
serial experience and no Linux machine.

### 1. What you need

| Item | Detail |
|---|---|
| USB-to-TTL adapter | **3.3 V** logic level. CH340, CP2102 or FT232 all work; avoid PL2303 clones at this baud. |
| Wires | 3 female-to-female dupont leads (GND, TX, RX) |
| Multimeter | optional but useful for finding ground |
| Software | PuTTY (single .exe, no install) |

**Do not connect the adapter's VCC pin.** The box has its own power supply. Feeding 3.3 V
into a powered board is how hardware gets damaged.

### 2. Find the debug header

Look on the board for a row of **3 or 4 unpopulated pads**, often near the SoC under the
heatsink or beside the eMMC, sometimes labelled `DEBUG`, `UART`, `GND/TX/RX`, or `J1`.

- **Ground** can be confirmed with a multimeter: continuity (or near-zero resistance) to
  the outer barrel of the DC jack, or to any large metal can/shield.
- If there are 4 pads and one reads a steady 3.3 V against ground, that is VCC — **leave it
  unconnected**.
- The other two are TX and RX. You will not know which is which until you try; swapping them
  is harmless.

Work with the box **unplugged** from power while attaching wires.

### 3. Install the adapter driver

Plug the adapter into the PC. Open **Device Manager** (Win+X → Device Manager).

- Under **Ports (COM & LPT)** you should see something like `USB-SERIAL CH340 (COM5)`.
- If you see an unknown device with a yellow mark, install the vendor driver for the chip
  (CH340 → WCH, CP2102 → Silicon Labs, FT232 → FTDI).
- **Note the COM number.** That is what goes into PuTTY.

### 4. Wire it up

| Adapter | Board |
|---|---|
| GND | GND |
| RX | board **TX** |
| TX | board **RX** |
| VCC | **not connected** |

TX and RX cross over: the adapter listens on the board's transmit line.

### 5. Configure PuTTY

1. Session → Connection type: **Serial**
2. Serial line: `COM5` (whatever Device Manager said)
3. Speed: **1500000**
4. Connection → Serial: Data bits **8**, Stop bits **1**, Parity **None**, Flow control
   **None**
5. **Session → Logging**: choose *All session output*, set a filename such as
   `C:\nexus-evidence\serial-<date>.log`, and pick *Always append*

**Set logging before you power on.** The interesting part is the first two seconds, and a
log started afterwards is missing exactly that.

### 6. Capture a normal boot first — this is the control

With the adapter connected and PuTTY open and logging, **power the box on normally** (no
test image, ordinary Android boot).

You should see the bootloader's banner and then kernel messages. This step proves the
adapter, the baud rate, the wiring and the logging all work. **Without it, silence later
means nothing** — that mistake has already cost this project several tests.

What a good capture looks like, in order:

1. a line naming U-Boot and its build date
2. memory and storage detection
3. `earlycon: uart8250 at MMIO32 0xfe660000`
4. `Linux version 4.19.172` and `Machine model: Rockchip RK3566 BOX DEMO V10`
5. driver messages, then Android starting

### 7. Then capture the test

Only after step 6 succeeds. Tell me you are ready; I flash the test image over adb and
trigger it, and you capture that boot the same way.

The result is read like this:

| What the log shows | Meaning |
|---|---|
| U-Boot banner, then **nothing** | the loader never handed over, or the kernel died before `earlycon` |
| U-Boot banner, then **kernel messages that stop at a specific line** | the kernel started and failed at that line — the log is the diagnosis |
| **Recovery UI or Android up** | it booted |

### 8. Send me the log

Save the file from step 5 and send it whole. Do not trim the beginning. If it is large,
the first 200 lines and the last 50 are enough — say which part was cut.

### Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Nothing at all, not one character | TX/RX the wrong way round, or no ground | swap TX and RX; check GND |
| Garbage characters (`�`, `ÿ`) | wrong baud | confirm **1500000**; if still garbage try **115200** |
| Text appears only after Android starts | adapter connected too late, or logging started too late | set logging first, then power on |
| Works until it doesn't, then nothing | loose dupont wire | reseat; these are friction fit only |
| Adapter gets hot | VCC connected to something | disconnect VCC immediately |

## Why SSH and adb cannot replace this

This question comes up every session, so it is answered here once. The limit is not the
transport — adb and SSH are both fine — it is **when each channel exists**.

| Phase of a boot | adb | SSH | network | serial |
|---|---|---|---|---|
| U-Boot / loader | no | no | no | **yes** |
| Kernel before drivers | no | no | no | **yes** |
| Kernel after network comes up | no | no | maybe | **yes** |
| Android running | **yes** | **yes** | yes | yes |
| Hung, or powered off | no | no | no | **yes**, because the adapter is independent |

Everything logged in from a running Android system is available over adb or SSH, and has
been used: the vendor kernel configuration (`/proc/config.gz`), the live device tree
(`/sys/firmware/fdt`), `/proc/iomem`, the regulator, power-domain and clock summaries,
partitions, the IR and LED nodes, and the Widevine/TEE state. None of that needed a console.

**The data that is missing comes from a boot that fails.** A 6.1 image that does not boot
produces no `adbd`, no `sshd` and no network stack, because those are all part of the
system that failed to start. Nothing can be extracted remotely from a machine whose network
is not up — that is not a tooling gap, it is the definition of the failure.

The serial adapter works where the others cannot because it is **out of band**: it does not
depend on the software that is failing. That is what it is for.

A second, cheaper out-of-band channel exists and needs no hardware at all — the status LED,
driven by the kernel's first instructions. See
[KERNEL_PROGRESS_CHANNEL.md](KERNEL_PROGRESS_CHANNEL.md).
