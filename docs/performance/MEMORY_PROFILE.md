# X88 memory profile — experiment only

Use [E6](../hardware/HARDWARE_INVENTORY.md#stock-revisit-e6) as the starting
point. Stock managed memory is 5,790,344 KiB. Recalculate from managed pages
on every candidate kernel. Reject the stock MemTotal as a budget input. Do not
add compressed swap capacity to physical memory.

On 2026-12-24 the box reported LZ4, ZRAM disksize 4,038,397,952 bytes,
swappiness 100 and zero swap use. No memory PSI growth occurred during the
[frame sample](FRAME_PACING_INVESTIGATION.md). No tuning applied. This sample
cannot size swap for app switching or media playback.

## Candidate comparison on a recoverable development image

1. Retain Android's PSI-based lmkd defaults and kernel memory accounting.
   Record service state, PSI availability and process kills. Missing pressure
   telemetry invalidates a comparison. Avoid periodic cache drops or task killing.
2. Establish the platform-default baseline. Compare LZ4 with logical ZRAM
   sizes 25% and 50% of actual managed RAM rounded down to 4 MiB. For E6
   these are 1412 and 2824 MiB. Change one parameter per run. Disable writeback
   for the experiment. Measure `mm_stat` physical use and CPU cost separately.
3. Repeat identical cold launch, ten app switches, sustained playback and
   return-home sequences at a fixed display mode and comparable temperature.
   Record input-to-frame p95, player drops, PSI full stalls, swap traffic,
   launcher reloads, foreground kills, thermal limits and low-memory recovery.
4. Reject any foreground kill, playback regression or failure to recover.
   Keep the default unless repeated runs improve latency or reduce physical
   usage without a measurable regression. No build property or service is
   enabled by this document. The Rust observation core is host-tested only.
