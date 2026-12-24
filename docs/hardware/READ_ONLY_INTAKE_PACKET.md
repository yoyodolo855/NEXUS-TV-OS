# Read-only hardware intake packet

Use this packet only when the owner is beside the box. It authorizes no flash,
reboot, bootloader change, recovery write, package change or setting change.
The host must be on the same trusted isolated LAN. Keep the raw inventory
private; do not commit it or paste serials, MAC addresses, keys or full logs into
public issues.

## Before connecting

1. Confirm the box is running stock and record the visible time.
2. Use wireless debugging if paired. Legacy network ADB is acceptable only on
   the isolated LAN and must be disabled after collection.
3. Do not connect powered USB-A ports. OTG wiring is unknown.
4. Confirm the repository checkout and scripts are trusted. Run the collector
   from the repository root.

## Commands

```sh
adb start-server
adb devices -l
./scripts/host/collect-inventory.sh --out "$HOME/nexus-review/inventory"
```

If the collector's actual `--help` output differs, stop and use that documented
syntax. Do not improvise ADB commands. The normal collector is read-only and
records its own section status. Do not use `--adb-root` unless the owner
explicitly approves that read-only ADB-service restart.

Optional approved root-only evidence:

```sh
./scripts/host/collect-inventory.sh --adb-root --out "$HOME/nexus-review/inventory-root"
```

## Immediate review

```sh
python3 scripts/host/summarize-inventory.py "$HOME/nexus-review/inventory"
python3 scripts/host/summarize-inventory.py "$HOME/nexus-review/inventory-root"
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

Turn off debugging and remove the ADB authorization after collection according
to the box's settings. Preserve raw data privately and record only hashes and
reviewed conclusions in the repository.
