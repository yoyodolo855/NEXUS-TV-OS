//! Verify a built Android boot image before it is written to a partition.
//!
//! This exists because `scripts/build/repack-boot-image.py` copied
//! `recovery_dtbo_offset` from its base image instead of recomputing it. That
//! field is an absolute file offset to the recovery DTBO, and it is only correct
//! while every section keeps its original size. Replacing the kernel with a
//! larger one moved the DTBO by megabytes and left the header pointing into zero
//! padding, so the loader was handed an empty DTBO on every artifact built for
//! hours. Nobody noticed until the header fields were compared by hand.
//!
//! A round-trip test cannot catch that: a round-trip does not move anything. This
//! checks the header and the bytes it describes with the same arithmetic the
//! loader uses, in one second, and it reports the offending offsets instead of a
//! verdict that has to be trusted.
//!
//! Only `std` is used, and nothing here panics on bad input: a malformed image is
//! a list of failed checks with positions in it. The image is read whole into
//! memory by the caller; every offset below is an offset in that buffer, which is
//! also what the bootloader sees.
//!
//! The layout this checks, from `docs/recovery/EVIDENCE_LOG.md`:
//!
//! ```text
//! 0x000                       header page (1660 bytes for v2, zero padded)
//! page_size                   kernel, padded
//! page_size + pad(kernel)     ramdisk, padded
//! ... + pad(ramdisk)          second (Rockchip RSCE resource image), padded
//! ... + pad(second)           recovery DTBO (header_version 1 and 2), padded
//! ... + pad(dtbo)             v2 dtb block (header_version 2), padded
//! ```

use std::fmt;
use std::fmt::Write as _;
use std::path::PathBuf;

/// The eight bytes at offset 0 of every Android boot image.
pub const ANDROID_MAGIC: &[u8; 8] = b"ANDROID!";

/// `0xd7b7ab1e`, big-endian, the first four bytes of an Android DTBO image.
pub const DTBO_MAGIC: u32 = 0xd7b7_ab1e;

/// `0xd00dfeed`, big-endian, the first four bytes of a flattened device tree.
pub const FDT_MAGIC: u32 = 0xd00d_feed;

/// The arm64 kernel `Image` magic, stored at offset 0x38 of the kernel.
pub const ARM64_MAGIC: &[u8; 4] = b"ARM\x64";

/// The Rockchip resource image magic, which is how `second` begins on this board.
pub const RSCE_MAGIC: &[u8; 4] = b"RSCE";

/// One 512-byte entry in a Rockchip resource image's index table.
pub const ENTR_MAGIC: &[u8; 4] = b"ENTR";

/// A version 0 boot image header is 1632 bytes.
pub const BASE_HEADER_LEN: usize = 1632;
/// A version 1 header adds three fields and ends at 1648 bytes.
pub const HEADER_V1_LEN: usize = 1648;
/// A version 2 header adds two more fields and ends at 1660 bytes.
pub const HEADER_V2_LEN: usize = 1660;

/// Fixed offsets of the fields this reads, from the packed AOSP `boot_img_hdr`.
pub const HEADER_VERSION_OFFSET: usize = 40;
pub const PAGE_SIZE_OFFSET: usize = 36;
pub const RECOVERY_DTBO_SIZE_OFFSET: usize = 1632;
pub const RECOVERY_DTBO_OFFSET_OFFSET: usize = 1636;
pub const HEADER_SIZE_OFFSET: usize = 1644;
pub const DTB_SIZE_OFFSET: usize = 1648;
pub const DTB_ADDR_OFFSET: usize = 1652;

/// Within the kernel, `text_offset` is a little-endian `u64` at 8 and the arm64
/// `Image` magic is at 0x38.
pub const ARM64_TEXT_OFFSET_OFFSET: usize = 8;
pub const ARM64_MAGIC_OFFSET: usize = 0x38;

/// An arm64 `Image` with `text_offset == 0` must be placed on this boundary.
pub const KERNEL_ALIGNMENT: u64 = 2 * 1024 * 1024;

/// The DTBO table header is 64 bytes, so a smaller `recovery_dtbo_size` cannot be
/// a DTBO at all.
pub const MIN_DTBO_SIZE: u32 = 64;

/// The page sizes a boot image may use.
pub const MIN_PAGE_SIZE: u32 = 512;
pub const MAX_PAGE_SIZE: u32 = 65536;

/// A Rockchip resource image: a 512-byte header, an entry table from 0x200 with
/// one 512-byte block per file, then the data blocks, each 512-byte aligned.
pub const RESOURCE_ENTRY_TABLE_OFFSET: usize = 0x200;
pub const RESOURCE_ENTRY_LEN: usize = 512;
pub const RESOURCE_ENTRY_NAME_LEN: usize = 220;
pub const RESOURCE_ENTRY_HASH_OFFSET: usize = 224;
pub const RESOURCE_ENTRY_HASH_LEN: usize = 20;
/// The entry's data size is the last of three `u32`s after the name and hash.
pub const RESOURCE_ENTRY_SIZE_OFFSET: usize = 264;
pub const RESOURCE_DATA_ALIGNMENT: usize = 512;

/// Outcome of one check. `Warn` never changes the exit status.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Status {
    Pass,
    Warn,
    Fail,
}

impl Status {
    pub fn label(self) -> &'static str {
        match self {
            Status::Pass => "PASS",
            Status::Warn => "WARN",
            Status::Fail => "FAIL",
        }
    }
}

/// One line of the report, plus values that only print under `--verbose`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Check {
    pub id: &'static str,
    pub status: Status,
    pub message: String,
    pub detail: Vec<String>,
}

impl Check {
    fn with_detail(mut self, line: impl Into<String>) -> Check {
        self.detail.push(line.into());
        self
    }

    fn with_details(mut self, lines: Vec<String>) -> Check {
        self.detail.extend(lines);
        self
    }
}

fn check(id: &'static str, status: Status, message: String) -> Check {
    Check {
        id,
        status,
        message,
        detail: Vec::new(),
    }
}

/// Why an image could not be checked at all. This is exit code 2, not a failed
/// check: a file too short to hold a header has no header to disagree with.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum VerifyError {
    TooShort { len: usize, needed: usize },
}

impl fmt::Display for VerifyError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            VerifyError::TooShort { len, needed } => write!(
                formatter,
                "image is {len} bytes, too short to hold a boot image header (at least {needed} bytes are needed)"
            ),
        }
    }
}

impl std::error::Error for VerifyError {}

/// Everything the checks found, in the order they belong in the report.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Report {
    checks: Vec<Check>,
}

impl Report {
    fn new(checks: Vec<Check>) -> Report {
        Report { checks }
    }

    pub fn checks(&self) -> &[Check] {
        &self.checks
    }

    pub fn count(&self, status: Status) -> usize {
        self.checks
            .iter()
            .filter(|check| check.status == status)
            .count()
    }

    pub fn has_failures(&self) -> bool {
        self.count(Status::Fail) > 0
    }

    /// 0 when every check passed or warned, 1 when any failed. The file-level
    /// errors are handled by the caller and are 2.
    pub fn exit_code(&self) -> u8 {
        if self.has_failures() {
            1
        } else {
            0
        }
    }

    /// One line per check, and under `verbose` the computed values beneath it.
    pub fn render(&self, verbose: bool) -> String {
        let mut out = String::new();
        for check in &self.checks {
            let _ = writeln!(
                out,
                "{:<4}  {:<12} {}",
                check.status.label(),
                check.id,
                check.message
            );
            if verbose {
                for line in &check.detail {
                    let _ = writeln!(out, "                  {line}");
                }
            }
        }
        let _ = writeln!(
            out,
            "result: {} ({} checks: {} pass, {} warn, {} fail)",
            if self.has_failures() { "FAIL" } else { "PASS" },
            self.checks.len(),
            self.count(Status::Pass),
            self.count(Status::Warn),
            self.count(Status::Fail)
        );
        out
    }
}

/// Little-endian `u32` at an absolute offset, or `None` if it is out of range.
fn u32_le_at(image: &[u8], offset: u64) -> Option<u32> {
    let bytes = slice_at(image, offset, 4)?;
    Some(u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]))
}

/// Little-endian `u64` at an absolute offset, or `None` if it is out of range.
fn u64_le_at(image: &[u8], offset: u64) -> Option<u64> {
    let bytes = slice_at(image, offset, 8)?;
    let mut word = [0u8; 8];
    word.copy_from_slice(bytes);
    Some(u64::from_le_bytes(word))
}

/// Big-endian `u32`, which is how both the DTBO and FDT magics are stored.
fn u32_be_at(image: &[u8], offset: u64) -> Option<u32> {
    let bytes = slice_at(image, offset, 4)?;
    Some(u32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]))
}

fn slice_at(image: &[u8], offset: u64, length: usize) -> Option<&[u8]> {
    let start = usize::try_from(offset).ok()?;
    let end = start.checked_add(length)?;
    image.get(start..end)
}

/// Round `size` up to a multiple of `page`. Callers validate `page` first; a zero
/// page would make every offset meaningless, and that is reported separately.
fn padded(size: u64, page: u64) -> u64 {
    if page == 0 {
        return 0;
    }
    size.div_ceil(page) * page
}

fn align_up(value: usize, alignment: usize) -> usize {
    if alignment == 0 {
        return value;
    }
    value.div_ceil(alignment) * alignment
}

fn hex_bytes(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        let _ = write!(out, "{byte:02x}");
    }
    out
}

fn header_len(header_version: u32) -> usize {
    match header_version {
        0 => BASE_HEADER_LEN,
        1 => HEADER_V1_LEN,
        _ => HEADER_V2_LEN,
    }
}

/// The header fields this verifier needs. The v1 and v2 fields are left at zero
/// for a version 0 image, where they do not exist.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Header {
    header_version: u32,
    page_size: u32,
    kernel_size: u32,
    kernel_addr: u32,
    ramdisk_size: u32,
    ramdisk_addr: u32,
    second_size: u32,
    second_addr: u32,
    tags_addr: u32,
    recovery_dtbo_size: u32,
    recovery_dtbo_offset: u64,
    header_size: u32,
    dtb_size: u32,
    dtb_addr: u64,
}

impl Header {
    /// Read the header. The caller has already checked the magic and that the
    /// buffer holds the header length for the declared version, so a `None` here
    /// only happens if the length check and this disagree.
    fn parse(image: &[u8]) -> Option<Header> {
        let header_version = u32_le_at(image, HEADER_VERSION_OFFSET as u64)?;
        let (recovery_dtbo_size, recovery_dtbo_offset, header_size) = if header_version >= 1 {
            (
                u32_le_at(image, RECOVERY_DTBO_SIZE_OFFSET as u64)?,
                u64_le_at(image, RECOVERY_DTBO_OFFSET_OFFSET as u64)?,
                u32_le_at(image, HEADER_SIZE_OFFSET as u64)?,
            )
        } else {
            (0, 0, BASE_HEADER_LEN as u32)
        };
        let (dtb_size, dtb_addr) = if header_version >= 2 {
            (
                u32_le_at(image, DTB_SIZE_OFFSET as u64)?,
                u64_le_at(image, DTB_ADDR_OFFSET as u64)?,
            )
        } else {
            (0, 0)
        };
        Some(Header {
            header_version,
            page_size: u32_le_at(image, PAGE_SIZE_OFFSET as u64)?,
            kernel_size: u32_le_at(image, 8)?,
            kernel_addr: u32_le_at(image, 12)?,
            ramdisk_size: u32_le_at(image, 16)?,
            ramdisk_addr: u32_le_at(image, 20)?,
            second_size: u32_le_at(image, 24)?,
            second_addr: u32_le_at(image, 28)?,
            tags_addr: u32_le_at(image, 32)?,
            recovery_dtbo_size,
            recovery_dtbo_offset,
            header_size,
            dtb_size,
            dtb_addr,
        })
    }
}

/// Where every component begins, computed from the declared sizes alone. This is
/// the arithmetic the loader performs, and the reference every check compares
/// the header's own offsets against.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Layout {
    page: u64,
    kernel: u64,
    ramdisk: u64,
    second: u64,
    /// Where the recovery DTBO belongs: the end of the padded `second` section.
    dtbo: u64,
    /// Where the v2 `dtb` block belongs; equal to `dtbo` for versions before 2.
    dtb: u64,
    /// End of the last real component, unpadded. Trailing zero padding starts
    /// here.
    image_end: u64,
}

impl Layout {
    fn new(header: &Header) -> Option<Layout> {
        let page = u64::from(header.page_size);
        if page == 0 {
            return None;
        }
        let kernel = page;
        let ramdisk = kernel.checked_add(padded(u64::from(header.kernel_size), page))?;
        let second = ramdisk.checked_add(padded(u64::from(header.ramdisk_size), page))?;
        let dtbo = second.checked_add(padded(u64::from(header.second_size), page))?;
        let dtbo_end = dtbo.checked_add(padded(u64::from(header.recovery_dtbo_size), page))?;
        let (dtb, image_end) = match header.header_version {
            0 => (dtbo, second.checked_add(u64::from(header.second_size))?),
            1 => (dtbo, dtbo_end),
            _ => (dtbo_end, dtbo_end.checked_add(u64::from(header.dtb_size))?),
        };
        Some(Layout {
            page,
            kernel,
            ramdisk,
            second,
            dtbo,
            dtb,
            image_end,
        })
    }
}

/// Check a boot image held entirely in memory.
///
/// `partition_size` is the optional `--partition-size` limit. A file that cannot
/// hold a header at all is a `VerifyError` (exit code 2); everything else is
/// reported as checks, so the reader sees which part of the image is wrong.
pub fn verify(image: &[u8], partition_size: Option<u64>) -> Result<Report, VerifyError> {
    if image.len() < BASE_HEADER_LEN {
        return Err(VerifyError::TooShort {
            len: image.len(),
            needed: BASE_HEADER_LEN,
        });
    }

    if image.get(..ANDROID_MAGIC.len()) != Some(ANDROID_MAGIC.as_slice()) {
        let found = image.get(..ANDROID_MAGIC.len()).unwrap_or(&[]);
        return Ok(Report::new(vec![check(
            "header",
            Status::Fail,
            format!(
                "magic at 0x0 is {}, expected \"ANDROID!\" (0x414e44524f494421); this is not an Android boot image, so no other check can be made",
                hex_bytes(found)
            ),
        )]));
    }

    let Some(header_version) = u32_le_at(image, HEADER_VERSION_OFFSET as u64) else {
        return Err(VerifyError::TooShort {
            len: image.len(),
            needed: HEADER_VERSION_OFFSET + 4,
        });
    };
    if header_version > 2 {
        return Ok(Report::new(vec![check(
            "header",
            Status::Fail,
            format!(
                "header_version at 0x{HEADER_VERSION_OFFSET:x} is {header_version}; this verifier handles 0, 1 and 2, and a newer layout cannot be checked with the offsets it knows"
            ),
        )]));
    }

    let needed = header_len(header_version);
    if image.len() < needed {
        return Err(VerifyError::TooShort {
            len: image.len(),
            needed,
        });
    }
    let Some(header) = Header::parse(image) else {
        return Err(VerifyError::TooShort {
            len: image.len(),
            needed,
        });
    };

    let mut checks = vec![check_header(&header, image.len())];
    checks.push(check_sections(&header));

    // Every later check needs a page to pad to, and the header must fit in it.
    // Without a usable page there is no layout to compare against, and guessing
    // would be worse than saying so.
    let page = header.page_size;
    let header_length = header_len(header.header_version);
    if !page.is_power_of_two()
        || !(MIN_PAGE_SIZE..=MAX_PAGE_SIZE).contains(&page)
        || (page as usize) < header_length
    {
        checks.push(check(
            "bounds",
            Status::Fail,
            format!(
                "the remaining checks need a page that can hold the {header_length}-byte header; page_size at 0x{PAGE_SIZE_OFFSET:x} is {page}, so section offsets cannot be computed"
            ),
        ));
        return Ok(Report::new(checks));
    }
    let Some(layout) = Layout::new(&header) else {
        checks.push(check(
            "bounds",
            Status::Fail,
            String::from("section offsets overflow the file; the declared sizes are not usable"),
        ));
        return Ok(Report::new(checks));
    };

    checks.push(check_bounds(image, &header, &layout));
    checks.push(check_v2_fields(&header));
    checks.push(check_dtbo_offset(&header, &layout));
    checks.push(check_dtbo(image, &header));
    checks.push(check_dtb(image, &header, &layout));
    checks.push(check_kernel(image, &header, &layout));
    checks.push(check_resource(image, &header, &layout));
    checks.push(check_partition(image, &layout, partition_size));

    Ok(Report::new(checks))
}

fn check_header(header: &Header, image_len: usize) -> Check {
    let page = header.page_size;
    let mut detail = vec![
        format!(
            "header_version {} at 0x{HEADER_VERSION_OFFSET:x}",
            header.header_version
        ),
        format!("page_size {page} at 0x{PAGE_SIZE_OFFSET:x}"),
        format!("image size {image_len} bytes (0x{image_len:x})"),
        format!(
            "addresses: kernel 0x{:08x}, ramdisk 0x{:08x}, second 0x{:08x}, tags 0x{:08x}",
            header.kernel_addr, header.ramdisk_addr, header.second_addr, header.tags_addr
        ),
    ];
    if !(MIN_PAGE_SIZE..=MAX_PAGE_SIZE).contains(&page) {
        return check(
            "header",
            Status::Fail,
            format!(
                "page_size at 0x{PAGE_SIZE_OFFSET:x} is {page}, outside the {MIN_PAGE_SIZE}..={MAX_PAGE_SIZE} range a boot image may use"
            ),
        )
        .with_details(detail);
    }
    if !page.is_power_of_two() {
        return check(
            "header",
            Status::Fail,
            format!(
                "page_size at 0x{PAGE_SIZE_OFFSET:x} is {page}, which is not a power of two; every section after the header is padded to it, so every offset would be wrong"
            ),
        )
        .with_details(detail);
    }
    // The header lives in the first page, so a page smaller than it cannot be a
    // page of this image: every section offset after it would be wrong.
    let header_length = header_len(header.header_version);
    if (page as usize) < header_length {
        return check(
            "header",
            Status::Fail,
            format!(
                "page_size at 0x{PAGE_SIZE_OFFSET:x} is {page}, smaller than the {header_length}-byte header_version {} header that has to fit in the first page",
                header.header_version
            ),
        )
        .with_details(detail);
    }
    detail.push(format!(
        "\"ANDROID!\" at 0x0, header_version {}, page_size {page}",
        header.header_version
    ));
    check(
        "header",
        Status::Pass,
        format!(
            "\"ANDROID!\" magic, header_version {}, page_size {page}",
            header.header_version
        ),
    )
    .with_details(detail)
}

fn check_sections(header: &Header) -> Check {
    let mut problems = Vec::new();
    let mut warnings = Vec::new();
    if header.kernel_size == 0 {
        problems.push(String::from(
            "kernel_size at 0x8 is 0: there is no kernel to boot",
        ));
    }
    if header.second_size == 0 {
        problems.push(String::from(
            "second_size at 0x18 is 0: this board's resource image (rk-kernel.dtb and the logos) lives in that section",
        ));
    }
    if header.ramdisk_size == 0 {
        warnings.push(String::from(
            "ramdisk_size at 0x10 is 0: legal for some images, but this one boots with no ramdisk",
        ));
    }
    let sizes = format!(
        "kernel {}, ramdisk {}, second {} bytes",
        header.kernel_size, header.ramdisk_size, header.second_size
    );
    if !problems.is_empty() {
        return check(
            "sections",
            Status::Fail,
            format!("{} ({sizes})", problems.join("; ")),
        );
    }
    if !warnings.is_empty() {
        return check(
            "sections",
            Status::Warn,
            format!("{} ({sizes})", warnings.join("; ")),
        );
    }
    check("sections", Status::Pass, sizes)
}

fn check_bounds(image: &[u8], header: &Header, layout: &Layout) -> Check {
    let len = image.len() as u64;
    let mut extents: Vec<(&str, u64, u64)> = vec![
        ("header page", 0, layout.page),
        ("kernel", layout.kernel, u64::from(header.kernel_size)),
        ("ramdisk", layout.ramdisk, u64::from(header.ramdisk_size)),
        ("second", layout.second, u64::from(header.second_size)),
    ];
    if header.header_version >= 1 {
        extents.push((
            "recovery dtbo",
            layout.dtbo,
            u64::from(header.recovery_dtbo_size),
        ));
    }
    if header.header_version >= 2 {
        extents.push(("dtb", layout.dtb, u64::from(header.dtb_size)));
    }

    let mut problems = Vec::new();
    let mut detail = Vec::new();
    for (name, offset, size) in extents {
        let end = offset.saturating_add(size);
        detail.push(format!("{name}: 0x{offset:x}..0x{end:x} ({size} bytes)"));
        if end > len {
            problems.push(format!(
                "{name} at 0x{offset:x} needs {size} bytes and ends at 0x{end:x}, past the end of the {len}-byte image"
            ));
        }
    }
    detail.push(format!("image holds {len} bytes (0x{len:x})"));
    if problems.is_empty() {
        return check(
            "bounds",
            Status::Pass,
            format!("every declared component ends inside the {len}-byte image"),
        )
        .with_details(detail);
    }
    check("bounds", Status::Fail, problems.join("; ")).with_details(detail)
}

fn check_v2_fields(header: &Header) -> Check {
    if header.header_version != 2 {
        return check(
            "v2-fields",
            Status::Pass,
            format!(
                "header_version {} has no v2 fields; nothing to read at 0x660..0x67c",
                header.header_version
            ),
        );
    }
    let detail = vec![
        format!(
            "recovery_dtbo_size {} at 0x{RECOVERY_DTBO_SIZE_OFFSET:x}",
            header.recovery_dtbo_size
        ),
        format!(
            "recovery_dtbo_offset {} (0x{:x}) at 0x{RECOVERY_DTBO_OFFSET_OFFSET:x}",
            header.recovery_dtbo_offset, header.recovery_dtbo_offset
        ),
        format!(
            "header_size {} at 0x{HEADER_SIZE_OFFSET:x}",
            header.header_size
        ),
        format!("dtb_size {} at 0x{DTB_SIZE_OFFSET:x}", header.dtb_size),
        format!(
            "dtb_addr 0x{:08x} at 0x{DTB_ADDR_OFFSET:x}",
            header.dtb_addr
        ),
    ];
    if header.header_size != HEADER_V2_LEN as u32 {
        return check(
            "v2-fields",
            Status::Warn,
            format!(
                "header_size at 0x{HEADER_SIZE_OFFSET:x} is {} but a version 2 header is {HEADER_V2_LEN} bytes; the five fields are read at their fixed offsets rather than from it",
                header.header_size
            ),
        )
        .with_details(detail);
    }
    check(
        "v2-fields",
        Status::Pass,
        format!(
            "five v2 fields read at their fixed offsets; header_size {HEADER_V2_LEN} matches a version 2 header"
        ),
    )
    .with_details(detail)
}

fn check_dtbo_offset(header: &Header, layout: &Layout) -> Check {
    if header.header_version < 1 {
        return check(
            "dtbo-offset",
            Status::Pass,
            String::from("header_version 0 has no recovery_dtbo_offset; nothing to check"),
        );
    }
    let expected = layout.dtbo;
    let declared = header.recovery_dtbo_offset;
    let size = header.recovery_dtbo_size;
    let detail = vec![
        format!(
            "page_size {} + padded kernel {} + padded ramdisk {} + padded second {} = {expected} (0x{expected:x})",
            header.page_size,
            padded(u64::from(header.kernel_size), layout.page),
            padded(u64::from(header.ramdisk_size), layout.page),
            padded(u64::from(header.second_size), layout.page)
        ),
        format!(
            "declared recovery_dtbo_offset {declared} (0x{declared:x}) at 0x{RECOVERY_DTBO_OFFSET_OFFSET:x}, recovery_dtbo_size {size} at 0x{RECOVERY_DTBO_SIZE_OFFSET:x}"
        ),
    ];
    if size == 0 {
        if declared == 0 {
            return check(
                "dtbo-offset",
                Status::Pass,
                String::from(
                    "recovery_dtbo_size is 0 and recovery_dtbo_offset is 0: consistent for an image with no DTBO",
                ),
            )
            .with_details(detail);
        }
        return check(
            "dtbo-offset",
            Status::Fail,
            format!(
                "recovery_dtbo_offset at 0x{RECOVERY_DTBO_OFFSET_OFFSET:x} is {declared} (0x{declared:x}) but recovery_dtbo_size is 0: an image with no DTBO must declare offset 0"
            ),
        )
        .with_details(detail);
    }
    if declared == expected {
        return check(
            "dtbo-offset",
            Status::Pass,
            format!(
                "recovery_dtbo_offset {declared} (0x{declared:x}) equals page_size plus the three padded sections"
            ),
        )
        .with_details(detail);
    }
    let delta = declared.abs_diff(expected);
    let direction = if declared < expected {
        "less"
    } else {
        "greater"
    };
    let note = if declared < expected {
        "the loader would be handed bytes that belong to an earlier section or its padding"
    } else {
        "the loader would be handed bytes past the end of the sections"
    };
    check(
        "dtbo-offset",
        Status::Fail,
        format!(
            "recovery_dtbo_offset at 0x{RECOVERY_DTBO_OFFSET_OFFSET:x} is {declared} (0x{declared:x}) but the sections place the DTBO at {expected} (0x{expected:x}): the declared offset is {delta} bytes {direction} than the real position, so {note}"
        ),
    )
    .with_details(detail)
}

fn check_dtbo(image: &[u8], header: &Header) -> Check {
    if header.header_version < 1 {
        return check(
            "dtbo",
            Status::Pass,
            String::from("header_version 0 has no recovery DTBO; nothing to check"),
        );
    }
    let size = header.recovery_dtbo_size;
    if size == 0 {
        return check(
            "dtbo",
            Status::Pass,
            String::from("recovery_dtbo_size is 0: this image carries no recovery DTBO"),
        );
    }
    let offset = header.recovery_dtbo_offset;
    let mut problems = Vec::new();
    if size < MIN_DTBO_SIZE {
        problems.push(format!(
            "recovery_dtbo_size at 0x{RECOVERY_DTBO_SIZE_OFFSET:x} is {size}, smaller than the {MIN_DTBO_SIZE}-byte DTBO table header"
        ));
    }
    match u32_be_at(image, offset) {
        None => problems.push(format!(
            "the declared DTBO at 0x{offset:x} is outside the {}-byte image",
            image.len()
        )),
        Some(magic) if magic != DTBO_MAGIC => problems.push(format!(
            "the bytes at 0x{offset:x} begin 0x{magic:08x}, not the DTBO magic 0x{DTBO_MAGIC:08x}"
        )),
        Some(_) => {}
    }
    let end = offset.saturating_add(u64::from(size));
    if slice_at(image, offset, size as usize).is_none() {
        problems.push(format!(
            "the declared DTBO spans 0x{offset:x}..0x{end:x}, past the end of the {}-byte image",
            image.len()
        ));
    }
    if problems.is_empty() {
        return check(
            "dtbo",
            Status::Pass,
            format!("DTBO at 0x{offset:x} begins 0xd7b7ab1e and declares {size} bytes"),
        )
        .with_detail(format!("declared extent 0x{offset:x}..0x{end:x}"));
    }
    check("dtbo", Status::Fail, problems.join("; "))
        .with_detail(format!("declared extent 0x{offset:x}..0x{end:x}"))
}

fn check_dtb(image: &[u8], header: &Header, layout: &Layout) -> Check {
    if header.header_version < 2 {
        return check(
            "dtb",
            Status::Pass,
            format!(
                "header_version {} has no v2 dtb block; nothing to check",
                header.header_version
            ),
        );
    }
    let position = layout.dtb;
    if header.dtb_size == 0 {
        return check(
            "dtb",
            Status::Warn,
            format!(
                "dtb_size at 0x{DTB_SIZE_OFFSET:x} is 0: this image carries no v2 dtb block, so there is nothing at 0x{position:x} to verify"
            ),
        );
    }
    let detail = vec![
        format!(
            "dtb position = end of padded second 0x{:x} + padded recovery_dtbo_size 0x{:x} = 0x{position:x}",
            layout.dtbo,
            padded(u64::from(header.recovery_dtbo_size), layout.page)
        ),
        format!("dtb_size {} at 0x{DTB_SIZE_OFFSET:x}, dtb_addr 0x{:08x}", header.dtb_size, header.dtb_addr),
    ];
    let Some(magic) = u32_be_at(image, position) else {
        return check(
            "dtb",
            Status::Fail,
            format!(
                "the v2 dtb at 0x{position:x} is outside the {}-byte image",
                image.len()
            ),
        )
        .with_details(detail);
    };
    let dtb_end = position.saturating_add(u64::from(header.dtb_size));
    if slice_at(image, position, header.dtb_size as usize).is_none() {
        return check(
            "dtb",
            Status::Fail,
            format!(
                "the v2 dtb at 0x{position:x} declares {} bytes and ends at 0x{dtb_end:x}, past the end of the {}-byte image",
                header.dtb_size,
                image.len()
            ),
        )
        .with_details(detail);
    }
    if magic != FDT_MAGIC {
        return check(
            "dtb",
            Status::Fail,
            format!(
                "the v2 dtb at 0x{position:x} begins 0x{magic:08x}, not the FDT magic 0x{FDT_MAGIC:08x}"
            ),
        )
        .with_details(detail);
    }
    let Some(totalsize) = u32_be_at(image, position + 4) else {
        return check(
            "dtb",
            Status::Fail,
            format!("the FDT header at 0x{position:x} is truncated before its totalsize field"),
        )
        .with_details(detail);
    };
    if totalsize != header.dtb_size {
        return check(
            "dtb",
            Status::Fail,
            format!(
                "the FDT at 0x{position:x} declares totalsize {totalsize} but dtb_size at 0x{DTB_SIZE_OFFSET:x} is {}: the loader would size the tree from the header, not the blob",
                header.dtb_size
            ),
        )
        .with_details(detail);
    }
    check(
        "dtb",
        Status::Pass,
        format!(
            "FDT at 0x{position:x} begins 0xd00dfeed and declares totalsize {totalsize}, matching dtb_size"
        ),
    )
    .with_details(detail)
}

fn check_kernel(image: &[u8], header: &Header, layout: &Layout) -> Check {
    let position = layout.kernel;
    let size = header.kernel_size as usize;
    let needed = ARM64_MAGIC_OFFSET + ARM64_MAGIC.len();
    if size < needed {
        return check(
            "kernel",
            Status::Fail,
            format!(
                "kernel_size at 0x8 is {size}, too small to hold an arm64 Image header (the magic at +0x{ARM64_MAGIC_OFFSET:x} needs at least {needed} bytes)"
            ),
        );
    }
    let detail = vec![
        format!("kernel at 0x{position:x}, {size} bytes"),
        format!("kernel_addr 0x{:08x} at 0xc", header.kernel_addr),
    ];
    let kernel_end = position.saturating_add(u64::from(header.kernel_size));
    if slice_at(image, position, size).is_none() {
        return check(
            "kernel",
            Status::Fail,
            format!(
                "the kernel at 0x{position:x} declares {size} bytes and ends at 0x{kernel_end:x}, past the end of the {}-byte image",
                image.len()
            ),
        )
        .with_details(detail);
    }
    let Some(magic) = slice_at(image, position + ARM64_MAGIC_OFFSET as u64, 4) else {
        return check(
            "kernel",
            Status::Fail,
            format!(
                "the kernel at 0x{position:x} is outside the {}-byte image",
                image.len()
            ),
        )
        .with_details(detail);
    };
    if magic != ARM64_MAGIC {
        return check(
            "kernel",
            Status::Fail,
            format!(
                "the kernel at 0x{position:x} holds {} at +0x{ARM64_MAGIC_OFFSET:x}, expected \"ARM\\x64\" (0x41524d64): this is not an arm64 Image",
                hex_bytes(magic)
            ),
        )
        .with_details(detail);
    }
    let Some(text_offset) = u64_le_at(image, position + ARM64_TEXT_OFFSET_OFFSET as u64) else {
        return check(
            "kernel",
            Status::Fail,
            format!("the kernel at 0x{position:x} is too short to hold its text_offset field"),
        )
        .with_details(detail);
    };
    let kernel_addr = u64::from(header.kernel_addr);
    if text_offset == 0 {
        let remainder = kernel_addr % KERNEL_ALIGNMENT;
        if remainder != 0 {
            let below = kernel_addr - remainder;
            return check(
                "kernel",
                Status::Fail,
                format!(
                    "text_offset at kernel+0x{ARM64_TEXT_OFFSET_OFFSET:x} is 0, so kernel_addr at 0xc must be a multiple of 2 MiB (0x{KERNEL_ALIGNMENT:x}); it is 0x{kernel_addr:08x}, which is 0x{remainder:x} past 0x{below:08x}"
                ),
            )
            .with_details(detail);
        }
        return check(
            "kernel",
            Status::Pass,
            format!(
                "arm64 Image at 0x{position:x}; text_offset 0 and kernel_addr 0x{kernel_addr:08x} on a 2 MiB boundary"
            ),
        )
        .with_details(detail);
    }
    let Some(base) = kernel_addr.checked_sub(text_offset) else {
        return check(
            "kernel",
            Status::Warn,
            format!(
                "text_offset 0x{text_offset:x} is larger than kernel_addr 0x{kernel_addr:08x}, so no 2 MiB base can be computed; a 4.19 kernel with a nonzero text offset does not have to be aligned"
            ),
        )
        .with_details(detail);
    };
    let remainder = base % KERNEL_ALIGNMENT;
    if remainder == 0 {
        return check(
            "kernel",
            Status::Pass,
            format!(
                "arm64 Image at 0x{position:x}; text_offset 0x{text_offset:x}, kernel_addr 0x{kernel_addr:08x} = 0x{base:08x} + text_offset"
            ),
        )
        .with_details(detail);
    }
    check(
        "kernel",
        Status::Warn,
        format!(
            "text_offset 0x{text_offset:x} and kernel_addr 0x{kernel_addr:08x} imply a base of 0x{base:08x}, 0x{remainder:x} past a 2 MiB boundary; a 4.19 kernel with a nonzero text offset need not be aligned, so this is reported, not failed"
        ),
    )
    .with_details(detail)
}

fn check_resource(image: &[u8], header: &Header, layout: &Layout) -> Check {
    let position = layout.second;
    let size = u64::from(header.second_size);
    let end = position.saturating_add(size);
    let Ok(start) = usize::try_from(position) else {
        return check(
            "resource",
            Status::Fail,
            format!("second at 0x{position:x} does not fit in this address space"),
        );
    };
    if end > image.len() as u64 {
        return check(
            "resource",
            Status::Fail,
            format!(
                "second at 0x{position:x} declares {size} bytes, ending at 0x{end:x} past the end of the {}-byte image",
                image.len()
            ),
        );
    }
    let section = &image[start..end as usize];
    if section.is_empty() {
        return check(
            "resource",
            Status::Fail,
            format!(
                "second at 0x{position:x} is 0 bytes: there is no Rockchip resource image to hash"
            ),
        );
    }
    if section.get(..RSCE_MAGIC.len()) != Some(RSCE_MAGIC.as_slice()) {
        let found = section.get(..RSCE_MAGIC.len()).unwrap_or(&[]);
        return check(
            "resource",
            Status::Fail,
            format!(
                "second at 0x{position:x} begins {}, not the Rockchip resource magic \"RSCE\" (0x52534345)",
                hex_bytes(found)
            ),
        );
    }

    /// One entry of the index table. The size field is the length of the data
    /// block it describes; the hash covers exactly those bytes.
    struct Entry {
        name: String,
        entry_offset: usize,
        hash: [u8; RESOURCE_ENTRY_HASH_LEN],
        size: u64,
    }

    let mut entries: Vec<Entry> = Vec::new();
    let mut problems: Vec<String> = Vec::new();
    let mut cursor = RESOURCE_ENTRY_TABLE_OFFSET;
    while cursor + RESOURCE_ENTRY_LEN <= section.len()
        && section.get(cursor..cursor + ENTR_MAGIC.len()) == Some(ENTR_MAGIC.as_slice())
    {
        let name_field = &section[cursor + 4..cursor + 4 + RESOURCE_ENTRY_NAME_LEN];
        let name_end = name_field
            .iter()
            .position(|byte| *byte == 0)
            .unwrap_or(name_field.len());
        if name_end == name_field.len() {
            problems.push(format!(
                "the entry at 0x{:x} has a name field with no NUL terminator",
                start + cursor
            ));
        }
        let name = String::from_utf8_lossy(&name_field[..name_end]).into_owned();
        // The block is in bounds, so the hash and size slices must be too.
        let mut hash = [0u8; RESOURCE_ENTRY_HASH_LEN];
        hash.copy_from_slice(
            &section[cursor + RESOURCE_ENTRY_HASH_OFFSET
                ..cursor + RESOURCE_ENTRY_HASH_OFFSET + RESOURCE_ENTRY_HASH_LEN],
        );
        let size = u32_le_at(section, (cursor + RESOURCE_ENTRY_SIZE_OFFSET) as u64).unwrap_or(0);
        entries.push(Entry {
            name,
            entry_offset: cursor,
            hash,
            size: u64::from(size),
        });
        cursor += RESOURCE_ENTRY_LEN;
    }

    if entries.is_empty() {
        return check(
            "resource",
            Status::Fail,
            format!(
                "second at 0x{position:x} begins \"RSCE\" but its entry table at 0x200 holds no \"ENTR\" entry; a resource image with no entries describes nothing"
            ),
        );
    }

    let mut data = RESOURCE_ENTRY_TABLE_OFFSET + entries.len() * RESOURCE_ENTRY_LEN;
    let mut detail = Vec::new();
    for entry in &entries {
        let data_end = data as u64 + entry.size;
        if data_end > section.len() as u64 {
            problems.push(format!(
                "entry \"{}\" at 0x{:x} declares {} data bytes at 0x{:x}, ending at 0x{data_end:x} past the {}-byte resource image",
                entry.name,
                start + entry.entry_offset,
                entry.size,
                start + data,
                section.len()
            ));
            break;
        }
        let computed = sha1(&section[data..data_end as usize]);
        if computed != entry.hash {
            problems.push(format!(
                "entry \"{}\": SHA-1 at 0x{:x} is {} but the {} bytes at 0x{:x} hash to {}",
                entry.name,
                start + entry.entry_offset + RESOURCE_ENTRY_HASH_OFFSET,
                hex_bytes(&entry.hash),
                entry.size,
                start + data,
                hex_bytes(&computed)
            ));
        } else {
            detail.push(format!(
                "\"{}\": {} bytes at 0x{:x}, SHA-1 {}",
                entry.name,
                entry.size,
                start + data,
                hex_bytes(&computed)
            ));
        }
        data = align_up(data_end as usize, RESOURCE_DATA_ALIGNMENT);
    }

    if !problems.is_empty() {
        return check("resource", Status::Fail, problems.join("; ")).with_details(detail);
    }
    let summary = if entries.len() == 1 {
        format!("\"RSCE\" resource at 0x{position:x}: 1 entry, SHA-1 matches")
    } else {
        format!(
            "\"RSCE\" resource at 0x{position:x}: {} entries, every SHA-1 matches",
            entries.len()
        )
    };
    check("resource", Status::Pass, summary).with_details(detail)
}

fn check_partition(image: &[u8], layout: &Layout, partition_size: Option<u64>) -> Check {
    let len = image.len() as u64;
    let Some(limit) = partition_size else {
        return check(
            "partition",
            Status::Pass,
            format!("no --partition-size given; trailing bytes after the image were not measured (the image is {len} bytes)"),
        );
    };
    if len > limit {
        return check(
            "partition",
            Status::Fail,
            format!(
                "the image is {len} bytes, {} bytes over --partition-size {limit} (0x{limit:x})",
                len - limit
            ),
        );
    }
    let end = layout.image_end;
    if end > len {
        return check(
            "partition",
            Status::Warn,
            format!(
                "trailing bytes cannot be located: the last component ends at 0x{end:x}, past the {len}-byte image"
            ),
        );
    }
    let start = end as usize;
    match image[start..].iter().position(|byte| *byte != 0) {
        Some(index) => check(
            "partition",
            Status::Fail,
            format!(
                "byte at 0x{:x} is 0x{:02x}, not zero: it lies {} bytes after the last component, which ends at 0x{end:x}",
                start + index,
                image[start + index],
                index
            ),
        ),
        None => check(
            "partition",
            Status::Pass,
            format!(
                "the image is {len} bytes and fits --partition-size {limit} (0x{limit:x}); all {} bytes after the last component at 0x{end:x} are zero",
                len - end
            ),
        ),
    }
}

// --- SHA-1 ------------------------------------------------------------------
//
// The Rockchip resource image stores a legacy 20-byte SHA-1 per entry, and this
// crate has no dependencies, so the digest is implemented here. It is checked
// against the known vectors in the tests, including the two-block padding case.

/// SHA-1 of `data`, as the 20 raw bytes the resource table stores.
pub fn sha1(data: &[u8]) -> [u8; 20] {
    let mut state: [u32; 5] = [
        0x6745_2301,
        0xefcd_ab89,
        0x98ba_dcfe,
        0x1032_5476,
        0xc3d2_e1f0,
    ];
    let mut chunks = data.chunks_exact(64);
    for chunk in &mut chunks {
        sha1_block(&mut state, chunk);
    }
    let rest = chunks.remainder();

    // Pad with 0x80, zeros, then the message length in bits, big-endian. When
    // the remainder leaves no room for the length, a second block is added.
    let mut tail = [0u8; 128];
    tail[..rest.len()].copy_from_slice(rest);
    tail[rest.len()] = 0x80;
    let total = if rest.len() + 9 <= 64 { 64 } else { 128 };
    let bits = (data.len() as u64).wrapping_mul(8);
    tail[total - 8..total].copy_from_slice(&bits.to_be_bytes());
    for block in tail[..total].chunks_exact(64) {
        sha1_block(&mut state, block);
    }

    let mut digest = [0u8; 20];
    for (index, word) in state.iter().enumerate() {
        digest[index * 4..index * 4 + 4].copy_from_slice(&word.to_be_bytes());
    }
    digest
}

fn sha1_block(state: &mut [u32; 5], block: &[u8]) {
    let mut schedule = [0u32; 80];
    for (index, word) in schedule.iter_mut().take(16).enumerate() {
        let start = index * 4;
        *word = u32::from_be_bytes([
            block[start],
            block[start + 1],
            block[start + 2],
            block[start + 3],
        ]);
    }
    for index in 16..80 {
        let value =
            schedule[index - 3] ^ schedule[index - 8] ^ schedule[index - 14] ^ schedule[index - 16];
        schedule[index] = value.rotate_left(1);
    }

    let mut a = state[0];
    let mut b = state[1];
    let mut c = state[2];
    let mut d = state[3];
    let mut e = state[4];
    for (index, word) in schedule.iter().enumerate() {
        let (function, constant) = match index {
            0..=19 => ((b & c) | ((!b) & d), 0x5a82_7999),
            20..=39 => (b ^ c ^ d, 0x6ed9_eba1),
            40..=59 => ((b & c) | (b & d) | (c & d), 0x8f1b_bcdc),
            _ => (b ^ c ^ d, 0xca62_c1d6),
        };
        let temp = a
            .rotate_left(5)
            .wrapping_add(function)
            .wrapping_add(e)
            .wrapping_add(constant)
            .wrapping_add(*word);
        e = d;
        d = c;
        c = b.rotate_left(30);
        b = a;
        a = temp;
    }
    state[0] = state[0].wrapping_add(a);
    state[1] = state[1].wrapping_add(b);
    state[2] = state[2].wrapping_add(c);
    state[3] = state[3].wrapping_add(d);
    state[4] = state[4].wrapping_add(e);
}

/// SHA-1 of `data` as lowercase hex, for messages and tests.
pub fn sha1_hex(data: &[u8]) -> String {
    hex_bytes(&sha1(data))
}

// --- command line -----------------------------------------------------------

/// One invocation of the command line, already validated.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Options {
    pub image: PathBuf,
    pub partition_size: Option<u64>,
    pub verbose: bool,
}

/// What the arguments asked for.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Invocation {
    Help,
    Verify(Options),
}

pub const USAGE: &str = "usage: nexus-boot-verify IMAGE [--partition-size BYTES] [--verbose]";

/// Parse the command line: exactly one image, an optional partition limit in
/// decimal or `0x` hex, and `--verbose`.
pub fn parse_args<I: Iterator<Item = String>>(mut args: I) -> Result<Invocation, String> {
    let mut image: Option<PathBuf> = None;
    let mut partition_size: Option<u64> = None;
    let mut verbose = false;

    while let Some(arg) = args.next() {
        match arg.as_str() {
            "-h" | "--help" => return Ok(Invocation::Help),
            "--verbose" => verbose = true,
            "--partition-size" => {
                let value = args.next().ok_or("--partition-size needs a byte count")?;
                partition_size = Some(parse_size(&value)?);
            }
            other if other.starts_with("--partition-size=") => {
                let value = &other["--partition-size=".len()..];
                partition_size = Some(parse_size(value)?);
            }
            other => {
                if other.starts_with('-') {
                    return Err(format!("unexpected argument {other:?}"));
                }
                if image.is_some() {
                    return Err(format!("unexpected second image {other:?}"));
                }
                image = Some(PathBuf::from(other));
            }
        }
    }

    let image = image.ok_or("one boot image is required")?;
    Ok(Invocation::Verify(Options {
        image,
        partition_size,
        verbose,
    }))
}

fn parse_size(text: &str) -> Result<u64, String> {
    let (digits, radix) = match text.strip_prefix("0x").or_else(|| text.strip_prefix("0X")) {
        Some(digits) => (digits, 16),
        None => (text, 10),
    };
    if digits.is_empty() {
        return Err(format!("{text:?} is not a byte count"));
    }
    u64::from_str_radix(digits, radix).map_err(|_| format!("{text:?} is not a byte count"))
}

#[cfg(test)]
mod tests;
