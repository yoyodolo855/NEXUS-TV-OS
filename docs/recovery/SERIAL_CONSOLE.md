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
