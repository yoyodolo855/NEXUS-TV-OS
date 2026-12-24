# Read-only hardware intake packet

Use this packet only when the owner is beside the box. It authorizes no flash,
reboot, bootloader change, recovery write, package change or setting change.
The host must be on the same trusted isolated LAN. Keep the raw inventory
private; do not commit it or paste serials, MAC addresses, keys or full logs into
public issues.

## Before connecting

1. Confirm the box is running stock and record the visible time.
2. Require an already authorized isolated connection. Stop if setup is needed.
3. Do not connect powered USB-A ports. OTG wiring is unknown.
4. Confirm the repository checkout and scripts are trusted. Run the collector
   from the repository root.

## Commands

```sh
adb start-server
adb devices -l
```

Confirm the exact reference unit and set `SERIAL` locally to its ADB identifier.
Do not request root, restart adbd or change settings. For UART, record only
existing documentation or owner-provided photos. Leave pads disconnected until
pinout, voltage and a separate observation procedure are reviewed.

```sh
umask 077
bash scripts/host/collect-inventory.sh --serial "${SERIAL:?confirm device first}" --out "$HOME/nexus-review/inventory"
```

## Immediate review

Set `RUN` to the exact timestamped output directory printed by the collector,
containing `sections/`. Keep the summary private pending redaction.

```sh
python3 -I -B scripts/host/summarize-inventory.py "${RUN:?select collection directory}"
```

Check only for: exact RAM map, board/PCB clues, `/proc/iomem`, kernel command
line, bootloader properties, DTB identity, UART/Bluetooth clues, VINTF/HAL
services, SELinux state, ADB state, graphics nodes, MPP devices and thermal
readings. Compare against the evidence records and mark conflicts. A read-only
inventory does not prove boot, recovery, rendering, media playback or security
enforcement.

## Stop conditions

- Any prompt requests `flash`, `wipe`, `erase`, `reboot`, `fastboot`,
  `rkdeveloptool`, `dd`, `setprop`, `settings put`, package installation or a
  partition write.
- The box is not clearly the reference unit.
- ADB is exposed beyond the isolated LAN.
- The collector reports partial or failed sections that affect the requested
  conclusion.

Leave debugging settings to the owner. Preserve raw data privately and record only hashes and
reviewed conclusions in the repository.
