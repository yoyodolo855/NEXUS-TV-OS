# Inventory reports

- How to run the tool: [HOW_TO_RUN_INVENTORY.md](HOW_TO_RUN_INVENTORY.md)
- Sections collected: `scripts/device/inventory-sections.txt`
- Keep raw files, archives and serial-bearing folder names private and outside the repository. Store only manually reviewed, sanitized findings in `reports/<YYYY-MM-DD>-<short-id>/`.

## Offline review after collection

From the repository root, use Python 3.10+ on the host. Point it at one private collector directory containing `sections/` (not the archive or its parent):

```sh
python3 -B scripts/host/summarize-inventory.py "$INVENTORY_DIR"
```

The script prints Markdown to stdout. It never runs ADB, extracts archives, writes reports or needs a connection. It reads selected text sections plus `section-status.txt` and `skipped.txt`. It emits fixed labels, comparisons and a decoded memory address; it omits raw field values, filenames containing serials, logs, addresses of network devices and fingerprints. Review output privately before sharing. Use a trusted, stationary directory; this is not an archive or checksum verifier.

- `MATCH` and `DIFF` compare individual observations to the [documented stock unit](../HARDWARE_INVENTORY.md). Investigate differences privately in the named section. A match cannot establish PCB revision or authorize flashing.
- `UNKNOWN` means no recognized evidence. Skips, failures, byte-count mismatches, empty files, links and sections over 8 MiB are excluded. Text without a status row is flagged as unverified. Partial inventories still return 0; invalid directory usage returns 2.
- A full collection provides `devicetree_props` (`--skip-large` omits it). The decoder needs root address/size cell widths and `/memory*/reg`. The highest exclusive address supports a capacity inference only. Stock `MemTotal` is misleading. Keep DRAM type open until chip markings or a UART DDR banner are reviewed; photograph PCB markings separately.
- HDMI modes depend on the sink. Root-only `drm_debug` may be missing; offered modes cannot establish active refresh. GPU, OMX and Bluetooth signals are clues. Verify actual frame cadence, hardware playback and radio operation separately.

- The Bluetooth check accepts Realtek's `BtDeviceNode=?/dev/ttyS1:H5` syntax. It compares complete `Bluetooth: hci…: RTL: examining` records in `dmesg` and `dmesg_root` to the HCI version, HCI revision and LMP subversion in the [Linux driver table](../../kernel/KERNEL_EVALUATION.md#rtl8821cs-bluetooth). USB 8821C and UART 8821CS share those three fields. A match alone cannot identify the bus or prove which firmware loaded. `CONFLICTING` means distinct tuples were seen; check controller indices and boot context privately. The stock Android Bluetooth stack may never emit this Linux message.

Synthetic tests: `python3 -B -m unittest discover -s tests/host -p 'test_summarize_inventory.py' -v`.

## Reviewed reports

| Date | Report | Tool version | Root mode | Reviewed by |
|---|---|---|---|---|
| (none yet) | | | | |
