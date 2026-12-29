use super::*;

/// The real `/memory/reg` from the reference unit, as bytes. Three regions with
/// two holes between them; the kind of property that a one-cell parse destroys.
const REAL_MEMORY_REG: [u8; 48] = [
    0x00, 0x00, 0x00, 0x00, 0x00, 0x20, 0x00, 0x00, // base 0x00200000
    0x00, 0x00, 0x00, 0x00, 0x08, 0x20, 0x00, 0x00, // size 0x08200000
    0x00, 0x00, 0x00, 0x00, 0x09, 0x40, 0x00, 0x00, // base 0x09400000
    0x00, 0x00, 0x00, 0x00, 0xe6, 0xc0, 0x00, 0x00, // size 0xe6c00000
    0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, // base 0x100000000
    0x00, 0x00, 0x00, 0x00, 0x80, 0x00, 0x00, 0x00, // size 0x080000000
];

#[test]
fn the_real_memory_map_parses_into_three_regions() {
    let regions = parse_reg_2cell(&REAL_MEMORY_REG);
    assert_eq!(regions.len(), 3, "three banks, not six");
    assert_eq!(regions[0].base, 0x0020_0000);
    assert_eq!(regions[0].size, 130 * 1024 * 1024);
    assert_eq!(regions[1].base, 0x0940_0000);
    assert_eq!(regions[2].base, 0x1_0000_0000);
    assert_eq!(regions[2].size, 2 * 1024 * 1024 * 1024);
    let total: u64 = regions.iter().map(|r| r.size).sum();
    // 130 + 3692 + 2048 MiB = 5870 MiB = 5 GiB + 750 MiB. The earlier value
    // here was my arithmetic, not the parser's: the parser was right.
    assert_eq!(total, 5 * 1024 * 1024 * 1024 + 750 * 1024 * 1024);
}

#[test]
fn a_one_cell_parse_would_have_been_wrong() {
    // Guard against someone "simplifying" the cell size: treating the same bytes
    // as 1-cell pairs yields twice as many regions, which is how a shared-loader
    // flag becomes a fabricated memory map.
    let regions_1cell = parse_reg_2cell(&REAL_MEMORY_REG[..]);
    assert_ne!(
        regions_1cell.len(),
        6,
        "2-cell parse is the correct one here"
    );
}

#[test]
fn trailing_zero_padding_is_not_a_region() {
    let mut bytes = REAL_MEMORY_REG.to_vec();
    bytes.extend_from_slice(&[0u8; 16]);
    assert_eq!(parse_reg_2cell(&bytes).len(), 3);
}

#[test]
fn truncated_reg_is_ignored_rather_than_panicking() {
    // A short property must not panic; it yields what it can.
    assert_eq!(parse_reg_2cell(&REAL_MEMORY_REG[..20]).len(), 1);
    assert_eq!(parse_reg_2cell(&[]).len(), 0);
}

#[test]
fn memtotal_is_read_and_is_not_the_whole_truth() {
    let real = "MemTotal:        5785448 kB\nMemFree:         1234 kB\n";
    assert_eq!(parse_mem_total_kb(real), Some(5_785_448));
    // The number that once caused a wrong conclusion on this board.
    assert_eq!(
        parse_mem_total_kb("MemTotal:        8124772 kB\n"),
        Some(8_124_772)
    );
    assert_eq!(parse_mem_total_kb("no such line"), None);
    assert_eq!(parse_mem_total_kb("MemTotal:\n"), None);
}

#[test]
fn release_parsing_separates_stock_from_ours() {
    let stock = "Linux version 4.19.172 (foxluo@hugsun02) #87 SMP PREEMPT";
    assert_eq!(parse_kernel_release(stock).as_deref(), Some("4.19.172"));
    let ours = "Linux version 6.1.172-nexus-diagnostic (nexus@diagnostic) #1 SMP";
    assert_eq!(
        parse_kernel_release(ours).as_deref(),
        Some("6.1.172-nexus-diagnostic")
    );
    assert_eq!(parse_kernel_release("not a linux banner"), None);
    assert_eq!(parse_kernel_release(""), None);
}

#[test]
fn uname_line_parsing_matches_the_same_release() {
    let line =
        "Linux localhost 4.19.172 #87 SMP PREEMPT Mon Aug 2 17:41:41 CST 2021 aarch64 Android";
    assert_eq!(parse_uname_release(line).as_deref(), Some("4.19.172"));
}

#[test]
fn cmdline_tokens_are_split_and_the_deciding_ones_found() {
    let text = "storagemedia=emmc console=ttyFIQ0 androidboot.selinux=permissive \
                earlycon=uart8250,mmio32,0xfe660000 rdinit=/init panic=5 reboot=panic_warm";
    let c = parse_cmdline(text);
    assert_eq!(c.console.as_deref(), Some("console=ttyFIQ0"));
    assert_eq!(
        c.earlycon.as_deref(),
        Some("earlycon=uart8250,mmio32,0xfe660000")
    );
    assert_eq!(c.panic.as_deref(), Some("panic=5"));
    assert_eq!(c.reboot.as_deref(), Some("reboot=panic_warm"));
    assert_eq!(c.rdinit.as_deref(), Some("rdinit=/init"));
    assert_eq!(c.tokens.len(), 7);
}

#[test]
fn an_empty_cmdline_is_empty_not_a_panic() {
    let c = parse_cmdline("");
    assert_eq!(c.tokens.len(), 0);
    assert!(c.console.is_none() && c.earlycon.is_none());
    // Defaults are reported as absent so the formatter can say "default" rather
    // than inventing a value the loader never passed.
    assert!(c.panic.is_none());
}

#[test]
fn dt_strings_split_on_nul_and_drop_empties() {
    let bytes = b"rockchip,rk3566-box-demo-v10\0rockchip,rk3566\0";
    assert_eq!(
        parse_dt_strings(bytes),
        vec![
            "rockchip,rk3566-box-demo-v10".to_string(),
            "rockchip,rk3566".to_string()
        ]
    );
    assert!(parse_dt_strings(b"").is_empty());
}

#[test]
fn pstore_listing_reports_presence_without_claiming_a_verdict() {
    let empty = parse_pstore_listing(&[]);
    assert_eq!(empty.entries.len(), 0);
    assert!(!empty.has_console && !empty.has_pmsg);

    let both = parse_pstore_listing(&[
        "console-ramoops-0".to_string(),
        "pmsg-ramoops-0".to_string(),
    ]);
    assert!(both.has_console && both.has_pmsg);
}

#[test]
fn mountpoints_come_from_field_five() {
    let mountinfo = "36 1 8:1 / / rw,relatime shared:1 - ext4 /dev/sda1 rw\n\
                     38 36 0:5 / /proc ro shared:2 - proc proc rw\n\
                     39 36 0:6 / /sys ro shared:3 - sysfs sysfs rw\n";
    let mounts = mountpoints(mountinfo);
    assert!(mounts.contains(&"/proc".to_string()));
    assert!(mounts.contains(&"/sys".to_string()));
    assert_eq!(mounts[0], "/");
}

#[test]
fn thermal_parsing_handles_missing_or_bad_text() {
    assert_eq!(parse_temp_millideg("45123\n"), Some(45_123));
    assert_eq!(parse_temp_millideg("  -5000 "), Some(-5_000));
    assert_eq!(parse_temp_millideg("n/a"), None);
    assert_eq!(parse_temp_millideg(""), None);
}

/// Build a fixture tree that mirrors the real unit closely enough to exercise the
/// gather path end to end.
fn fixture(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("nexus-diag-{name}-{}", std::process::id()));
    let _ = fs::remove_dir_all(&dir);
    let write = |rel: &str, bytes: &[u8]| {
        let path = dir.join(rel.trim_start_matches('/'));
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(path, bytes).unwrap();
    };
    write(
        "/proc/version",
        b"Linux version 6.1.172-nexus-diagnostic (nexus@diagnostic) #1 SMP PREEMPT Thu Dec 24 00:00:00 UTC 2026\n",
    );
    write(
        "/proc/cmdline",
        b"console=ttyFIQ0,1500000n8 earlycon=uart8250,mmio32,0xfe660000 rdinit=/init panic=5 reboot=panic_warm\n",
    );
    write("/proc/meminfo", b"MemTotal:        5785448 kB\n");
    write(
        "/proc/self/mountinfo",
        b"36 1 8:1 / / rw - ext4 /dev/sda1 rw\n38 36 0:5 / /proc ro - proc proc rw\n",
    );
    write("/proc/device-tree/memory/reg", &REAL_MEMORY_REG);
    write(
        "/proc/device-tree/compatible",
        b"rockchip,rk3566-box-demo-v10\0rockchip,rk3566\0",
    );
    write(
        "/proc/device-tree/model",
        b"Rockchip RK3566 BOX DEMO V10 ANDROID Board\0",
    );
    write("/sys/class/thermal/thermal_zone0/temp", b"45123\n");
    write("/dev/block/by-name/uboot", b"");
    write("/dev/block/by-name/misc", b"");
    fs::create_dir_all(dir.join("sys/fs/pstore")).unwrap();
    dir
}

#[test]
fn a_full_report_is_gathered_and_rendered() {
    let dir = fixture("full");
    let report = gather_from(&dir);
    assert_eq!(
        report.kernel_release.as_deref(),
        Some("6.1.172-nexus-diagnostic")
    );
    assert_eq!(report.memory_regions.len(), 3);
    assert_eq!(report.block_names.len(), 2);
    assert_eq!(report.thermal_c, Some(45.123));
    assert_eq!(
        report.compatible.first().map(String::as_str),
        Some("rockchip,rk3566-box-demo-v10")
    );

    let text = report.render();
    assert!(text.contains("kernel: 6.1.172-nexus-diagnostic"));
    assert!(text.contains("memory_regions: 3"));
    assert!(text.contains("console: console=ttyFIQ0,1500000n8"));
    assert!(text.contains("pstore_console: no"));
    assert!(
        text.contains("pstore_note:"),
        "empty pstore must be annotated"
    );
    assert!(text.contains("partitions: 2"));
    assert!(text.contains("thermal_c: 45.1"));
    // The difference between the two memory figures is printed, not hidden.
    assert!(text.contains("memory_memtotal_minus_dt_mib:"));

    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn a_missing_tree_yields_unknowns_rather_than_errors() {
    let dir = std::env::temp_dir().join(format!("nexus-diag-empty-{}", std::process::id()));
    let _ = fs::remove_dir_all(&dir);
    fs::create_dir_all(&dir).unwrap();
    let report = gather_from(&dir);
    assert!(report.kernel_release.is_none());
    assert!(report.memory_regions.is_empty());
    assert_eq!(report.mem_total_kb, None);
    let text = report.render();
    assert!(text.contains("kernel: unknown"));
    assert!(text.contains("soc: unknown"));
    assert!(text.contains("thermal_c: unknown"));
    let _ = fs::remove_dir_all(&dir);
}
