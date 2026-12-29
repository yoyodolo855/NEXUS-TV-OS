//! Read the facts that actually decide whether this unit can boot something.
//!
//! Every one of these has cost the project real time to establish by hand: the
//! kernel release, the kernel command line the loader actually passed, the DRAM
//! map including its holes, the SoC identity, the partition layout, thermal
//! headroom and whether a pstore record is waiting. Doing it by eye, through
//! half a dozen different tools and a chat window, is how a wrong conclusion gets
//! drawn from a stale file.
//!
//! This crate only *parses*. It reads files and formats them; it never writes,
//! mounts, or touches a device node, so it is safe to run as an unprivileged user
//! on a live Android system.
//!
//! The parsers are deliberately separated from the reading so that every one of
//! them can be tested against captured text, including the shapes that have
//! misled this project before: a `MemTotal` that double-counts a bank, an
//! `image_size` larger than the file, a `.config` describing a different build.

use std::fmt::Write as _;
use std::fs;
use std::path::{Path, PathBuf};

/// Where the facts come from. Real runs use `/`, tests use a fixture tree.
#[derive(Debug, Clone)]
pub struct Root {
    base: PathBuf,
}

impl Root {
    pub fn new<P: Into<PathBuf>>(base: P) -> Root {
        Root { base: base.into() }
    }

    fn read(&self, rel: &str) -> Option<String> {
        let path: PathBuf = self.base.join(rel.trim_start_matches('/'));
        fs::read(path).ok().map(|bytes| {
            // Device-tree properties are NUL-separated; /proc files are not, but a
            // trailing NUL costs nothing to strip and has bitten this project before.
            let text = String::from_utf8_lossy(&bytes).into_owned();
            text.trim_end_matches('\0').to_string()
        })
    }

    fn read_dir(&self, rel: &str) -> Vec<String> {
        let path: PathBuf = self.base.join(rel.trim_start_matches('/'));
        let mut names: Vec<String> = fs::read_dir(path)
            .map(|entries| {
                entries
                    .filter_map(|e| e.ok())
                    .map(|e| e.file_name().to_string_lossy().into_owned())
                    .collect()
            })
            .unwrap_or_default();
        names.sort();
        names
    }
}

/// One `(base, size)` region from a device-tree `reg` property.
#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub struct Region {
    pub base: u64,
    pub size: u64,
}

impl Region {
    pub fn end(&self) -> u64 {
        self.base.saturating_add(self.size)
    }
}

/// Parse a device-tree `reg` property: big-endian `(address, length)` cells.
///
/// The cell size is not fixed by the format — it comes from the parent node's
/// `#address-cells`/`#size-cells`. For `/memory` on this SoC both are 2, and that
/// is what this parses. Getting it wrong is not a cosmetic error: reading a 2-cell
/// property as 1-cell turns one 2 GiB bank into four nonsense ranges, which is
/// exactly the kind of mistake that produces a confident wrong answer.
pub fn parse_reg_2cell(bytes: &[u8]) -> Vec<Region> {
    let mut out = Vec::new();
    let mut i = 0;
    while i + 16 <= bytes.len() {
        let base = u64::from_be_bytes(bytes[i..i + 8].try_into().unwrap());
        let size = u64::from_be_bytes(bytes[i + 8..i + 16].try_into().unwrap());
        // A trailing all-zero pair is padding, not a region.
        if base != 0 || size != 0 {
            out.push(Region { base, size });
        }
        i += 16;
    }
    out
}

/// Read one string from a NUL-separated device-tree property.
pub fn parse_dt_strings(bytes: &[u8]) -> Vec<String> {
    bytes
        .split(|b| *b == 0)
        .filter(|s| !s.is_empty())
        .map(|s| String::from_utf8_lossy(s).into_owned())
        .collect()
}

/// `MemTotal` in kibibytes from `/proc/meminfo`.
///
/// This is the number that must *not* be trusted on this board on its own: the
/// project measured `MemTotal: 8124772 kB` on a machine whose real physical map is
/// three regions totalling ~5.7 GiB, and `MemTotal: 7892900 kB` on the same unit
/// under another kernel. It is reported here next to the device-tree map precisely
/// so the two can be compared instead of either being believed alone.
pub fn parse_mem_total_kb(text: &str) -> Option<u64> {
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix("MemTotal:") {
            return rest.split_whitespace().next()?.parse().ok();
        }
    }
    None
}

/// Kernel release from `/proc/version`, e.g. the first three fields plus any
/// `-suffix`. A stock 4.19 and our 6.1 diagnostic are distinguished by this.
pub fn parse_kernel_release(version: &str) -> Option<String> {
    let mut fields = version.split_whitespace();
    if fields.next()? != "Linux" {
        return None;
    }
    // `/proc/version` reads "Linux version <release> (...)", so the third field
    // is the release. Taking the fourth returns the compiler string instead,
    // which parses fine and is simply wrong.
    if fields.next()? != "version" {
        return None;
    }
    fields.next().map(|s| s.to_string())
}

/// `release=` from a `uname` line as printed by `uname -a`.
pub fn parse_uname_release(line: &str) -> Option<String> {
    let mut fields = line.split_whitespace();
    fields.next()?; // Linux
    fields.next()?; // hostname
    fields.next().map(|s| s.to_string())
}

/// Command-line tokens, plus the two that decide a diagnostic boot's fate.
#[derive(Debug, PartialEq, Eq, Default)]
pub struct Cmdline {
    pub tokens: Vec<String>,
    pub console: Option<String>,
    pub earlycon: Option<String>,
    pub panic: Option<String>,
    pub rdinit: Option<String>,
    pub reboot: Option<String>,
}

pub fn parse_cmdline(text: &str) -> Cmdline {
    let tokens: Vec<String> = text.split_whitespace().map(|s| s.to_string()).collect();
    let get = |name: &str| {
        tokens
            .iter()
            .find(|t| t.starts_with(name))
            .map(|t| t.to_string())
    };
    Cmdline {
        console: get("console="),
        earlycon: get("earlycon="),
        panic: get("panic="),
        rdinit: get("rdinit="),
        reboot: get("reboot="),
        tokens,
    }
}

/// Evidence from a pstore capture, using the same markers the diagnostic init
/// writes. Kept deliberately narrow: this reports what is present, and leaves the
/// verdict to `nexus-pstore`, which already owns that decision.
#[derive(Debug, PartialEq, Eq, Default)]
pub struct Pstore {
    pub entries: Vec<String>,
    pub has_console: bool,
    pub has_pmsg: bool,
}

pub fn parse_pstore_listing(listing: &[String]) -> Pstore {
    let has = |name: &str| listing.iter().any(|n| n == name);
    Pstore {
        has_console: has("console-ramoops-0"),
        has_pmsg: has("pmsg-ramoops-0"),
        entries: listing.to_vec(),
    }
}

/// Parse `/proc/self/mountinfo` for whether a given mount point is present.
///
/// Field 5 of each line is the mount point. Escapes (`\040` for space) are left
/// alone: none of the paths this asks about contain them, and silently rewriting
/// a path would be worse than reporting it unmatched.
pub fn mountpoints(mountinfo: &str) -> Vec<String> {
    mountinfo
        .lines()
        .filter_map(|line| line.split_whitespace().nth(4).map(|s| s.to_string()))
        .collect()
}

/// Parts-per-million-ish thermal reading in millidegrees, as `thermal_zone*`
/// exposes it.
pub fn parse_temp_millideg(text: &str) -> Option<i64> {
    text.trim().parse().ok()
}

/// A whole report, gathered once so the formatter is trivially testable.
#[derive(Debug, Default)]
pub struct Report {
    pub kernel_release: Option<String>,
    pub cmdline: Cmdline,
    pub mem_total_kb: Option<u64>,
    pub memory_regions: Vec<Region>,
    pub compatible: Vec<String>,
    pub model: Option<String>,
    pub pstore: Pstore,
    pub mounts: Vec<String>,
    pub thermal_c: Option<f64>,
    pub block_names: Vec<String>,
}

impl Report {
    /// Gather everything from a filesystem root. Missing files are absent fields,
    /// never errors: on a real unit some of these are expected to be unreadable.
    pub fn gather(root: &Root) -> Report {
        let version = root.read("/proc/version").unwrap_or_default();
        let cmdline = root.read("/proc/cmdline").unwrap_or_default();
        let meminfo = root.read("/proc/meminfo").unwrap_or_default();
        let mountinfo = root.read("/proc/self/mountinfo").unwrap_or_default();

        let memory_regions = root
            .read("/proc/device-tree/memory/reg")
            .map(|text| parse_reg_2cell(text.as_bytes()))
            .unwrap_or_default();

        let compatible = root
            .read("/proc/device-tree/compatible")
            .map(|text| parse_dt_strings(text.as_bytes()))
            .unwrap_or_default();

        let model = root
            .read("/proc/device-tree/model")
            .map(|text| text.trim_end_matches('\0').trim().to_string())
            .filter(|s| !s.is_empty());

        let pstore = parse_pstore_listing(&root.read_dir("/sys/fs/pstore"));

        let thermal_c = root
            .read("/sys/class/thermal/thermal_zone0/temp")
            .and_then(|t| parse_temp_millideg(&t))
            .map(|milli| milli as f64 / 1000.0);

        let block_names = root
            .read_dir("/dev/block/by-name")
            .into_iter()
            .filter(|n| !n.starts_with('.'))
            .collect();

        Report {
            kernel_release: parse_kernel_release(&version),
            cmdline: parse_cmdline(&cmdline),
            mem_total_kb: parse_mem_total_kb(&meminfo),
            memory_regions,
            compatible,
            model,
            pstore,
            mounts: mountpoints(&mountinfo),
            thermal_c,
            block_names,
        }
    }

    /// Render the report. One fact per line, `key: value`, so it can be read by a
    /// person or diffed between two boots.
    pub fn render(&self) -> String {
        let mut out = String::new();
        let yesno = |b: bool| if b { "yes" } else { "no" };

        let _ = writeln!(
            out,
            "kernel: {}",
            self.kernel_release.as_deref().unwrap_or("unknown")
        );
        let _ = writeln!(
            out,
            "soc: {}",
            self.compatible
                .first()
                .map(String::as_str)
                .unwrap_or("unknown")
        );
        let _ = writeln!(out, "model: {}", self.model.as_deref().unwrap_or("unknown"));
        let _ = writeln!(
            out,
            "soc_family: {}",
            self.compatible.get(1).map(String::as_str).unwrap_or("-")
        );

        // Memory is reported as both halves on purpose. The device-tree map is
        // what the kernel was actually told; MemTotal is what it ended up with.
        let dt_total: u64 = self.memory_regions.iter().map(|r| r.size).sum();
        let _ = writeln!(out, "memory_regions: {}", self.memory_regions.len());
        for (i, region) in self.memory_regions.iter().enumerate() {
            let _ = writeln!(
                out,
                "memory_region_{}: 0x{:x}-0x{:x} ({} MiB)",
                i,
                region.base,
                region.end(),
                region.size / (1024 * 1024)
            );
        }
        let _ = writeln!(out, "memory_from_dt: {}", human_mib(dt_total));
        let _ = writeln!(
            out,
            "memory_memtotal: {}",
            self.mem_total_kb
                .map(|kb| human_mib(kb * 1024))
                .unwrap_or_else(|| "unknown".into())
        );
        if let Some(kb) = self.mem_total_kb {
            let dt_mib = dt_total as i64 / (1024 * 1024);
            let total_mib = (kb * 1024) as i64 / (1024 * 1024);
            let delta = total_mib - dt_mib;
            let _ = writeln!(out, "memory_memtotal_minus_dt_mib: {delta}");
        }

        let _ = writeln!(
            out,
            "console: {}",
            self.cmdline.console.as_deref().unwrap_or("none")
        );
        let _ = writeln!(
            out,
            "earlycon: {}",
            self.cmdline.earlycon.as_deref().unwrap_or("none")
        );
        let _ = writeln!(
            out,
            "panic: {}",
            self.cmdline.panic.as_deref().unwrap_or("default")
        );
        let _ = writeln!(
            out,
            "reboot: {}",
            self.cmdline.reboot.as_deref().unwrap_or("default")
        );
        let _ = writeln!(
            out,
            "rdinit: {}",
            self.cmdline.rdinit.as_deref().unwrap_or("init")
        );
        let _ = writeln!(out, "cmdline_tokens: {}", self.cmdline.tokens.len());

        let _ = writeln!(out, "pstore_entries: {}", self.pstore.entries.len());
        let _ = writeln!(out, "pstore_console: {}", yesno(self.pstore.has_console));
        let _ = writeln!(out, "pstore_pmsg: {}", yesno(self.pstore.has_pmsg));
        if self.pstore.entries.is_empty() {
            let _ = writeln!(
                out,
                "pstore_note: empty is not evidence of a failed boot; it is the absence of a record"
            );
        }

        let _ = writeln!(
            out,
            "thermal_c: {}",
            self.thermal_c
                .map(|t| format!("{t:.1}"))
                .unwrap_or_else(|| "unknown".into())
        );
        let _ = writeln!(
            out,
            "proc_mounted: {}",
            yesno(self.mounts.iter().any(|m| m == "/proc"))
        );
        let _ = writeln!(
            out,
            "sysfs_mounted: {}",
            yesno(self.mounts.iter().any(|m| m == "/sys"))
        );
        let _ = writeln!(out, "partitions: {}", self.block_names.len());
        out
    }
}

fn human_mib(bytes: u64) -> String {
    format!("{} MiB", bytes / (1024 * 1024))
}

/// Convenience for callers that only have a path.
pub fn gather_from<P: AsRef<Path>>(base: P) -> Report {
    Report::gather(&Root::new(base.as_ref()))
}

#[cfg(test)]
mod tests;
