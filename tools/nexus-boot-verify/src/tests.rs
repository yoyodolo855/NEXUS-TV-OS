//! Tests build their own boot images.
//!
//! No image is shipped with this crate, and that is deliberate: a fixture of
//! tens of megabytes cannot say what it broke, and a test that depends on a
//! captured artifact cannot express the one defect this tool exists for. Every
//! case below lays out an image in code, patches exactly one thing, and asserts
//! on the check that is supposed to notice it.
//!
//! The layout mirrors `scripts/build/repack-boot-image.py`: a header page, then
//! kernel, ramdisk and `second`, each padded to the page size, then the recovery
//! DTBO and the v2 dtb block in a version 2 image.

use super::*;

const PAGE: u32 = 4096;

// --- byte patching ----------------------------------------------------------

fn put_u32(image: &mut [u8], offset: usize, value: u32) {
    image[offset..offset + 4].copy_from_slice(&value.to_le_bytes());
}

fn put_u64(image: &mut [u8], offset: usize, value: u64) {
    image[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn put_be32(image: &mut [u8], offset: usize, value: u32) {
    image[offset..offset + 4].copy_from_slice(&value.to_be_bytes());
}

fn put_bytes(image: &mut [u8], offset: usize, bytes: &[u8]) {
    image[offset..offset + bytes.len()].copy_from_slice(bytes);
}

fn pad(size: usize, alignment: usize) -> usize {
    size.div_ceil(alignment) * alignment
}

// --- component builders -----------------------------------------------------

/// An arm64 `Image`: a NOP, a text offset, and the magic at 0x38.
fn arm64_kernel(len: usize, text_offset: u64) -> Vec<u8> {
    assert!(len >= ARM64_MAGIC_OFFSET + ARM64_MAGIC.len());
    let mut kernel = vec![0u8; len];
    put_u32(&mut kernel, 0, 0xd503_201f);
    put_u64(&mut kernel, ARM64_TEXT_OFFSET_OFFSET, text_offset);
    put_bytes(&mut kernel, ARM64_MAGIC_OFFSET, ARM64_MAGIC);
    kernel
}

fn gzip_ramdisk(len: usize) -> Vec<u8> {
    assert!(len >= 3);
    let mut ramdisk = vec![0u8; len];
    ramdisk[..3].copy_from_slice(&[0x1f, 0x8b, 0x08]);
    ramdisk
}

/// A 64-byte DTBO table header followed by `len - 64` bytes of zero.
fn dtbo_blob(len: usize) -> Vec<u8> {
    assert!(len >= 32);
    let mut blob = vec![0u8; len];
    put_be32(&mut blob, 0, DTBO_MAGIC);
    put_be32(&mut blob, 4, len as u32);
    put_be32(&mut blob, 8, 32);
    put_be32(&mut blob, 12, 32);
    put_be32(&mut blob, 16, 1);
    put_be32(&mut blob, 20, (len as u32).saturating_sub(32));
    blob
}

/// A tiny but structurally valid flattened device tree: header, an empty
/// reservation block, a root node with no properties, and `FDT_END`.
fn fdt() -> Vec<u8> {
    let mut tree = vec![0u8; 72];
    put_be32(&mut tree, 0, FDT_MAGIC);
    put_be32(&mut tree, 4, 72); // totalsize
    put_be32(&mut tree, 8, 56); // off_dt_struct
    put_be32(&mut tree, 12, 72); // off_dt_strings
    put_be32(&mut tree, 16, 40); // off_mem_rsvmap
    put_be32(&mut tree, 20, 17); // version
    put_be32(&mut tree, 24, 16); // last_comp_version
    put_be32(&mut tree, 32, 0); // size_dt_strings
    put_be32(&mut tree, 36, 16); // size_dt_struct
    put_be32(&mut tree, 56, 1); // FDT_BEGIN_NODE
    put_be32(&mut tree, 64, 2); // FDT_END_NODE
    put_be32(&mut tree, 68, 9); // FDT_END
    tree
}

/// One entry of a Rockchip resource image's index table.
struct EntrySpec {
    name: &'static str,
    data: Vec<u8>,
    /// A deliberately wrong digest, for the check that notices.
    hash: Option<[u8; RESOURCE_ENTRY_HASH_LEN]>,
    /// A declared size that does not match `data`, for malformed-table tests.
    size: Option<u32>,
}

/// Build a Rockchip resource image: 512-byte `RSCE` header, one 512-byte `ENTR`
/// block per entry from 0x200, then the data blocks, 512-byte aligned.
fn resource(entries: &[EntrySpec]) -> Vec<u8> {
    let table_end = RESOURCE_ENTRY_TABLE_OFFSET + entries.len() * RESOURCE_ENTRY_LEN;
    let mut out = vec![0u8; table_end];
    put_bytes(&mut out, 0, RSCE_MAGIC);
    // Version 0, header size 0, and the three flag bytes the packer writes. The
    // count at 0x0c is written because the packer does; this verifier reads the
    // table by scanning for ENTR blocks, which is what makes a table with an
    // unexpected number of entries visible.
    out[8] = 1;
    out[9] = 1;
    out[10] = 1;
    put_u32(&mut out, 12, entries.len() as u32);
    for (index, entry) in entries.iter().enumerate() {
        let offset = RESOURCE_ENTRY_TABLE_OFFSET + index * RESOURCE_ENTRY_LEN;
        put_bytes(&mut out, offset, ENTR_MAGIC);
        put_bytes(&mut out, offset + 4, entry.name.as_bytes());
        let hash = entry.hash.unwrap_or_else(|| sha1(&entry.data));
        put_bytes(&mut out, offset + RESOURCE_ENTRY_HASH_OFFSET, &hash);
        put_u32(&mut out, offset + 256, RESOURCE_ENTRY_HASH_LEN as u32);
        put_u32(&mut out, offset + 260, 2);
        put_u32(
            &mut out,
            offset + RESOURCE_ENTRY_SIZE_OFFSET,
            entry.size.unwrap_or(entry.data.len() as u32),
        );
    }
    for entry in entries {
        out.extend_from_slice(&entry.data);
        let end = pad(out.len(), RESOURCE_DATA_ALIGNMENT);
        out.resize(end, 0);
    }
    out
}

/// The resource image the valid fixture carries: one `rk-kernel.dtb` entry
/// holding a real FDT.
fn valid_resource() -> Vec<u8> {
    resource(&[EntrySpec {
        name: "rk-kernel.dtb",
        data: fdt(),
        hash: None,
        size: None,
    }])
}

// --- whole-image builder ----------------------------------------------------

/// A boot image described by its parts, with overrides that let a test put a
/// wrong value in the header without changing the bytes on disk.
struct Image {
    page: u32,
    header_version: u32,
    kernel: Vec<u8>,
    kernel_addr: u32,
    ramdisk: Vec<u8>,
    ramdisk_addr: u32,
    second: Vec<u8>,
    second_addr: u32,
    tags_addr: u32,
    dtbo: Vec<u8>,
    dtb: Vec<u8>,
    dtb_addr: u64,
    dtbo_size: Option<u32>,
    dtbo_offset: Option<u64>,
    dtb_size: Option<u32>,
    header_size: Option<u32>,
}

/// The bytes, plus where each component actually begins in them.
struct Built {
    image: Vec<u8>,
    kernel: usize,
    #[allow(dead_code)]
    ramdisk: usize,
    second: usize,
    dtbo: usize,
    dtb: usize,
}

impl Image {
    fn valid() -> Image {
        Image {
            page: PAGE,
            header_version: 2,
            kernel: arm64_kernel(2 * PAGE as usize, 0),
            kernel_addr: 0x1000_0000,
            ramdisk: gzip_ramdisk(PAGE as usize),
            ramdisk_addr: 0x1100_0000,
            second: valid_resource(),
            second_addr: 0x1200_0000,
            tags_addr: 0x1000_0100,
            dtbo: dtbo_blob(512),
            dtb: fdt(),
            dtb_addr: 0x11f0_0000,
            dtbo_size: None,
            dtbo_offset: None,
            dtb_size: None,
            header_size: None,
        }
    }

    fn build(&self) -> Built {
        let page = self.page as usize;
        let header_length = header_len(self.header_version);
        let mut header = vec![0u8; page];
        put_bytes(&mut header, 0, ANDROID_MAGIC);
        put_u32(&mut header, 8, self.kernel.len() as u32);
        put_u32(&mut header, 12, self.kernel_addr);
        put_u32(&mut header, 16, self.ramdisk.len() as u32);
        put_u32(&mut header, 20, self.ramdisk_addr);
        put_u32(&mut header, 24, self.second.len() as u32);
        put_u32(&mut header, 28, self.second_addr);
        put_u32(&mut header, 32, self.tags_addr);
        put_u32(&mut header, PAGE_SIZE_OFFSET, self.page);
        put_u32(&mut header, HEADER_VERSION_OFFSET, self.header_version);
        put_u32(&mut header, 44, 0); // os_version
        put_bytes(&mut header, 48, b"NEXUS-TV-OS");
        put_bytes(&mut header, 64, b"console=ttyFIQ0");

        let kernel = page;
        let ramdisk = kernel + pad(self.kernel.len(), page);
        let second = ramdisk + pad(self.ramdisk.len(), page);
        let dtbo = second + pad(self.second.len(), page);
        let dtb = dtbo + pad(self.dtbo.len(), page);

        if self.header_version >= 1 {
            let declared_size = self.dtbo_size.unwrap_or(self.dtbo.len() as u32);
            let computed_offset = dtbo as u64;
            let declared_offset = self.dtbo_offset.unwrap_or(if declared_size == 0 {
                0
            } else {
                computed_offset
            });
            put_u32(&mut header, RECOVERY_DTBO_SIZE_OFFSET, declared_size);
            put_u64(&mut header, RECOVERY_DTBO_OFFSET_OFFSET, declared_offset);
            put_u32(
                &mut header,
                HEADER_SIZE_OFFSET,
                self.header_size.unwrap_or(header_length as u32),
            );
        }
        if self.header_version >= 2 {
            put_u32(
                &mut header,
                DTB_SIZE_OFFSET,
                self.dtb_size.unwrap_or(self.dtb.len() as u32),
            );
            put_u64(&mut header, DTB_ADDR_OFFSET, self.dtb_addr);
        }

        let mut image = header;
        push_section(&mut image, &self.kernel, page);
        push_section(&mut image, &self.ramdisk, page);
        push_section(&mut image, &self.second, page);
        if self.header_version >= 1 {
            push_section(&mut image, &self.dtbo, page);
        }
        if self.header_version >= 2 {
            push_section(&mut image, &self.dtb, page);
        }

        Built {
            image,
            kernel,
            ramdisk,
            second,
            dtbo,
            dtb,
        }
    }
}

/// Append a section and zero-pad the buffer to the next page boundary. The
/// caller has already left the buffer page-aligned.
fn push_section(image: &mut Vec<u8>, data: &[u8], page: usize) {
    image.extend_from_slice(data);
    let end = pad(image.len(), page);
    image.resize(end, 0);
}

// --- report helpers ---------------------------------------------------------

fn report_of(built: &Built) -> Report {
    verify(&built.image, None).expect("a built image holds a header")
}

fn find<'a>(report: &'a Report, id: &str) -> &'a Check {
    report
        .checks()
        .iter()
        .find(|check| check.id == id)
        .unwrap_or_else(|| panic!("no check named {id}"))
}

fn status_of(report: &Report, id: &str) -> Status {
    find(report, id).status
}

fn message_of<'a>(report: &'a Report, id: &str) -> &'a str {
    &find(report, id).message
}

// --- SHA-1 ------------------------------------------------------------------

#[test]
fn sha1_matches_the_known_vectors() {
    assert_eq!(sha1_hex(b""), "da39a3ee5e6b4b0d3255bfef95601890afd80709");
    assert_eq!(sha1_hex(b"abc"), "a9993e364706816aba3e25717850c26c9cd0d89d");
    assert_eq!(
        sha1_hex(b"The quick brown fox jumps over the lazy dog"),
        "2fd4e1c67a2d28fced849ee1bb76e7391b93eb12"
    );
    // 56 bytes: the length no longer fits beside the 0x80 pad byte, so this is
    // the case that exercises a second padded block.
    assert_eq!(
        sha1_hex(b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"),
        "84983e441c3bd26ebaae4aa1f95129e5e54670f1"
    );
    // A million blocks, which catches a bit-length or counter mistake that short
    // vectors would not.
    let million = vec![b'a'; 1_000_000];
    assert_eq!(
        sha1_hex(&million),
        "34aa973cd4c4daa4f61eeb2bdbad27316534016f"
    );
}

// --- the image that should pass ---------------------------------------------

#[test]
fn a_valid_v2_image_passes_every_check() {
    let built = Image::valid().build();
    let report = report_of(&built);
    let statuses: Vec<(&str, Status)> = report
        .checks()
        .iter()
        .map(|check| (check.id, check.status))
        .collect();
    assert_eq!(
        statuses,
        vec![
            ("header", Status::Pass),
            ("sections", Status::Pass),
            ("bounds", Status::Pass),
            ("v2-fields", Status::Pass),
            ("dtbo-offset", Status::Pass),
            ("dtbo", Status::Pass),
            ("dtb", Status::Pass),
            ("kernel", Status::Pass),
            ("resource", Status::Pass),
            ("partition", Status::Pass),
        ],
        "{:?}",
        report.checks()
    );
    assert_eq!(report.exit_code(), 0);
    assert!(report.render(false).contains("result: PASS"));
}

#[test]
fn verbose_adds_the_computed_values() {
    let report = report_of(&Image::valid().build());
    let plain = report.render(false);
    let verbose = report.render(true);
    assert_eq!(plain.lines().count(), report.checks().len() + 1);
    assert!(verbose.lines().count() > plain.lines().count());
    assert!(verbose.contains("padded kernel"));
    assert!(!plain.contains("padded kernel"));
}

#[test]
fn page_sizes_2048_and_65536_are_accepted() {
    for page in [2048u32, 65536u32] {
        let mut spec = Image::valid();
        spec.page = page;
        let report = report_of(&spec.build());
        assert_eq!(
            report.count(Status::Fail),
            0,
            "page_size {page} should pass: {:?}",
            report.checks()
        );
    }
}

// --- the defect this tool exists for ----------------------------------------

#[test]
fn a_stale_dtbo_offset_fails_naming_both_values() {
    // The base image had a one-page kernel. The replacement is two pages, and
    // the offset was copied from the base instead of recomputed: that is the
    // exact defect that shipped every failing artifact.
    let mut base = Image::valid();
    base.kernel = arm64_kernel(PAGE as usize, 0);
    let base = base.build();
    let stale = u64_le_at(&base.image, RECOVERY_DTBO_OFFSET_OFFSET as u64).unwrap();

    let mut spec = Image::valid();
    spec.dtbo_offset = Some(stale);
    let built = spec.build();
    assert_ne!(stale, built.dtbo as u64);

    let report = report_of(&built);
    assert_eq!(status_of(&report, "dtbo-offset"), Status::Fail);
    let message = message_of(&report, "dtbo-offset");
    assert!(
        message.contains(&stale.to_string()),
        "message does not name the declared offset {stale}: {message}"
    );
    assert!(
        message.contains(&(built.dtbo as u64).to_string()),
        "message does not name the expected offset {}: {message}",
        built.dtbo
    );

    // The stale offset lands in the second page of the larger kernel, so the
    // content check independently reports what is actually there. The dtb, which
    // the verifier locates from the section sizes, is still correct: the fault
    // is the header's offset and nothing else.
    assert_eq!(status_of(&report, "dtbo"), Status::Fail);
    assert!(message_of(&report, "dtbo").contains(&format!("0x{stale:x}")));
    assert_eq!(status_of(&report, "dtb"), Status::Pass);
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn a_dtbo_offset_beyond_the_sections_fails() {
    let mut spec = Image::valid();
    spec.dtbo_offset = Some(0x7fff_0000);
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "dtbo-offset"), Status::Fail);
    assert!(message_of(&report, "dtbo-offset").contains("greater"));
    assert_eq!(status_of(&report, "dtbo"), Status::Fail);
    assert!(message_of(&report, "dtbo").contains("outside the"));
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn dtbo_size_zero_with_a_nonzero_offset_fails() {
    let mut spec = Image::valid();
    spec.dtbo = Vec::new();
    spec.dtbo_size = Some(0);
    spec.dtbo_offset = Some(0x1234);
    let built = spec.build();
    let report = report_of(&built);

    assert_eq!(status_of(&report, "dtbo-offset"), Status::Fail);
    let message = message_of(&report, "dtbo-offset");
    assert!(message.contains("0x1234"), "{message}");
    assert!(message.contains(&0x1234u64.to_string()), "{message}");
    assert!(message.contains("offset 0"), "{message}");
    // With no DTBO the dtb still follows the three sections, so it is intact.
    assert_eq!(status_of(&report, "dtbo"), Status::Pass);
    assert_eq!(status_of(&report, "dtb"), Status::Pass);
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn dtbo_with_the_wrong_magic_fails() {
    let mut spec = Image::valid();
    spec.dtbo = vec![0u8; 512];
    let built = spec.build();
    let report = report_of(&built);
    assert_eq!(status_of(&report, "dtbo"), Status::Fail);
    let message = message_of(&report, "dtbo");
    assert!(
        message.contains(&format!("0x{:x}", built.dtbo)),
        "{message}"
    );
    assert!(message.contains("0xd7b7ab1e"), "{message}");
    assert!(message.contains("0x00000000"), "{message}");
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn dtbo_smaller_than_the_table_header_fails() {
    let mut spec = Image::valid();
    spec.dtbo = dtbo_blob(32);
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "dtbo"), Status::Fail);
    let message = message_of(&report, "dtbo");
    assert!(message.contains("is 32"), "{message}");
    assert!(message.contains("64-byte DTBO table header"), "{message}");
    // The offset itself is right, so only the size check speaks.
    assert_eq!(status_of(&report, "dtbo-offset"), Status::Pass);
}

// --- the v2 dtb block -------------------------------------------------------

#[test]
fn dtb_totalsize_disagreeing_with_dtb_size_fails() {
    let mut built = Image::valid().build();
    let lie = 4096;
    put_be32(&mut built.image, built.dtb + 4, lie);
    let report = report_of(&built);
    assert_eq!(status_of(&report, "dtb"), Status::Fail);
    let message = message_of(&report, "dtb");
    assert!(message.contains(&format!("0x{:x}", built.dtb)), "{message}");
    assert!(message.contains(&lie.to_string()), "{message}");
    assert!(message.contains(&fdt().len().to_string()), "{message}");
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn dtb_with_the_wrong_magic_fails() {
    let mut built = Image::valid().build();
    put_be32(&mut built.image, built.dtb, 0xdead_beef);
    let report = report_of(&built);
    assert_eq!(status_of(&report, "dtb"), Status::Fail);
    let message = message_of(&report, "dtb");
    assert!(message.contains("0xdeadbeef"), "{message}");
    assert!(message.contains("0xd00dfeed"), "{message}");
}

// --- the kernel -------------------------------------------------------------

#[test]
fn kernel_without_the_arm64_magic_fails() {
    let mut spec = Image::valid();
    spec.kernel = vec![0u8; 2 * PAGE as usize];
    let built = spec.build();
    let report = report_of(&built);
    assert_eq!(status_of(&report, "kernel"), Status::Fail);
    let message = message_of(&report, "kernel");
    assert!(
        message.contains(&format!("0x{:x}", built.kernel)),
        "{message}"
    );
    assert!(message.contains("0x38"), "{message}");
    assert!(message.contains("0x41524d64"), "{message}");
}

#[test]
fn kernel_too_small_for_the_arm64_header_fails() {
    let mut spec = Image::valid();
    spec.kernel = vec![0u8; 32];
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "kernel"), Status::Fail);
    let message = message_of(&report, "kernel");
    assert!(message.contains("is 32"), "{message}");
    assert!(message.contains("0x38"), "{message}");
}

#[test]
fn kernel_addr_off_a_2_mib_boundary_fails_with_text_offset_zero() {
    let mut spec = Image::valid();
    spec.kernel_addr = 0x1000_1000;
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "kernel"), Status::Fail);
    let message = message_of(&report, "kernel");
    assert!(message.contains("0x10001000"), "{message}");
    assert!(message.contains("0x10000000"), "{message}");
    assert!(message.contains("0x200000"), "{message}");
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn a_nonzero_text_offset_is_compared_with_the_kernel_address() {
    let mut spec = Image::valid();
    spec.kernel = arm64_kernel(2 * PAGE as usize, 0x800);
    spec.kernel_addr = 0x1000_0800;
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "kernel"), Status::Pass);
    let message = message_of(&report, "kernel");
    assert!(message.contains("0x10000800"), "{message}");
    assert!(message.contains("0x800"), "{message}");

    // The same text offset at an address whose implied base is not 2 MiB aligned
    // is reported, not failed: a 4.19 kernel does not need the alignment.
    spec.kernel_addr = 0x1000_0900;
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "kernel"), Status::Warn);
    assert_eq!(report.count(Status::Fail), 0);
    assert_eq!(report.exit_code(), 0);
    assert!(message_of(&report, "kernel").contains("0x10000100"));
}

// --- the Rockchip resource image in `second` --------------------------------

#[test]
fn resource_with_a_corrupted_sha1_fails() {
    let mut spec = Image::valid();
    spec.second = resource(&[EntrySpec {
        name: "rk-kernel.dtb",
        data: fdt(),
        hash: Some([0x11; 20]),
        size: None,
    }]);
    let built = spec.build();
    let report = report_of(&built);
    assert_eq!(status_of(&report, "resource"), Status::Fail);
    let message = message_of(&report, "resource");
    assert!(message.contains("rk-kernel.dtb"), "{message}");
    let hash_offset = built.second + RESOURCE_ENTRY_TABLE_OFFSET + RESOURCE_ENTRY_HASH_OFFSET;
    assert!(message.contains(&format!("0x{hash_offset:x}")), "{message}");
    assert!(message.contains(&"11".repeat(20)), "{message}");
    assert!(message.contains(&sha1_hex(&fdt())), "{message}");
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn resource_with_two_entries_hashes_each_data_block() {
    let mut spec = Image::valid();
    spec.second = resource(&[
        EntrySpec {
            name: "rk-kernel.dtb",
            data: fdt(),
            hash: None,
            size: None,
        },
        EntrySpec {
            name: "logo.bmp",
            data: vec![0x42; 1000],
            hash: None,
            size: None,
        },
    ]);
    let built = spec.build();
    let report = report_of(&built);
    assert_eq!(status_of(&report, "resource"), Status::Pass);
    assert!(message_of(&report, "resource").contains("2 entries"));
    // The first block is 72 bytes and padded to 512, so the second starts at
    // 0x200 + 2 * 512 + 512 inside the section.
    let second_entry_data =
        built.second + RESOURCE_ENTRY_TABLE_OFFSET + 2 * RESOURCE_ENTRY_LEN + 512;
    let detail = find(&report, "resource").detail.join("\n");
    assert!(
        detail.contains(&format!("0x{second_entry_data:x}")),
        "{detail}"
    );
}

#[test]
fn resource_without_the_rsce_magic_fails() {
    let mut spec = Image::valid();
    spec.second = vec![0u8; 4096];
    let built = spec.build();
    let report = report_of(&built);
    assert_eq!(status_of(&report, "resource"), Status::Fail);
    let message = message_of(&report, "resource");
    assert!(
        message.contains(&format!("0x{:x}", built.second)),
        "{message}"
    );
    assert!(message.contains("\"RSCE\""), "{message}");
}

#[test]
fn resource_with_no_entries_fails() {
    let mut spec = Image::valid();
    let mut broken = valid_resource();
    broken[RESOURCE_ENTRY_TABLE_OFFSET..RESOURCE_ENTRY_TABLE_OFFSET + 4].copy_from_slice(b"XXXX");
    spec.second = broken;
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "resource"), Status::Fail);
    assert!(message_of(&report, "resource").contains("no \"ENTR\" entry"));
}

// --- truncation -------------------------------------------------------------

#[test]
fn a_truncated_file_is_an_error_not_a_verdict() {
    let built = Image::valid().build();
    assert_eq!(
        verify(&built.image[..1000], None).unwrap_err(),
        VerifyError::TooShort {
            len: 1000,
            needed: BASE_HEADER_LEN,
        }
    );
    // Long enough for a v0 header, too short for the v2 header it declares.
    assert_eq!(
        verify(&built.image[..1650], None).unwrap_err(),
        VerifyError::TooShort {
            len: 1650,
            needed: HEADER_V2_LEN,
        }
    );
}

#[test]
fn truncation_into_a_component_fails_the_bounds_check() {
    let built = Image::valid().build();
    let cut = built.dtb + 10;
    let report = verify(&built.image[..cut], None).expect("still holds a header");
    assert_eq!(status_of(&report, "bounds"), Status::Fail);
    assert_eq!(status_of(&report, "dtb"), Status::Fail);
    assert_eq!(report.exit_code(), 1);
}

// --- partition size and trailing bytes --------------------------------------

#[test]
fn partition_size_smaller_than_the_image_fails() {
    let built = Image::valid().build();
    let length = built.image.len() as u64;
    let report = verify(&built.image, Some(length - 1)).expect("holds a header");
    assert_eq!(status_of(&report, "partition"), Status::Fail);
    let message = message_of(&report, "partition");
    assert!(message.contains(&length.to_string()), "{message}");
    assert!(message.contains(&(length - 1).to_string()), "{message}");
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn partition_trailing_garbage_fails() {
    let mut built = Image::valid().build();
    let end = built.image.len();
    built.image.resize(end + PAGE as usize, 0);
    built.image[end + 16] = 0xaa;
    let report = verify(&built.image, Some(built.image.len() as u64)).expect("holds a header");
    assert_eq!(status_of(&report, "partition"), Status::Fail);
    let message = message_of(&report, "partition");
    assert!(message.contains(&format!("0x{:x}", end + 16)), "{message}");
    assert!(message.contains("0xaa"), "{message}");
}

#[test]
fn partition_zero_padding_passes() {
    let mut built = Image::valid().build();
    let end = built.image.len();
    let limit = end + PAGE as usize;
    built.image.resize(limit, 0);
    let report = verify(&built.image, Some(limit as u64)).expect("holds a header");
    assert_eq!(status_of(&report, "partition"), Status::Pass);
    assert_eq!(report.exit_code(), 0);
}

// --- section sizes ----------------------------------------------------------

#[test]
fn a_zero_ramdisk_warns_without_failing() {
    let mut spec = Image::valid();
    spec.ramdisk = Vec::new();
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "sections"), Status::Warn);
    assert!(message_of(&report, "sections").contains("ramdisk_size"));
    assert_eq!(report.count(Status::Fail), 0);
    assert_eq!(report.exit_code(), 0);
}

#[test]
fn a_zero_kernel_or_second_fails() {
    let mut spec = Image::valid();
    spec.kernel = Vec::new();
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "sections"), Status::Fail);
    assert!(message_of(&report, "sections").contains("kernel_size"));
    assert_eq!(report.exit_code(), 1);

    let mut spec = Image::valid();
    spec.second = Vec::new();
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "sections"), Status::Fail);
    assert!(message_of(&report, "sections").contains("second_size"));
    assert_eq!(status_of(&report, "resource"), Status::Fail);
    assert!(message_of(&report, "resource").contains("0 bytes"));
}

// --- header versions --------------------------------------------------------

#[test]
fn header_versions_0_and_1_skip_the_v2_checks() {
    let mut version_0 = Image::valid();
    version_0.header_version = 0;
    version_0.dtbo = Vec::new();
    version_0.dtb = Vec::new();
    let report = report_of(&version_0.build());
    assert_eq!(status_of(&report, "v2-fields"), Status::Pass);
    assert_eq!(status_of(&report, "dtbo-offset"), Status::Pass);
    assert_eq!(status_of(&report, "dtbo"), Status::Pass);
    assert_eq!(status_of(&report, "dtb"), Status::Pass);
    assert_eq!(report.count(Status::Fail), 0, "{:?}", report.checks());

    let mut version_1 = Image::valid();
    version_1.header_version = 1;
    version_1.dtb = Vec::new();
    let report = report_of(&version_1.build());
    assert!(message_of(&report, "v2-fields").contains("no v2 fields"));
    assert_eq!(status_of(&report, "dtbo-offset"), Status::Pass);
    assert_eq!(status_of(&report, "dtbo"), Status::Pass);
    assert_eq!(status_of(&report, "dtb"), Status::Pass);
    assert_eq!(report.count(Status::Fail), 0, "{:?}", report.checks());
}

#[test]
fn an_unknown_header_version_fails() {
    let mut built = Image::valid().build();
    put_u32(&mut built.image, HEADER_VERSION_OFFSET, 3);
    let report = report_of(&built);
    assert_eq!(status_of(&report, "header"), Status::Fail);
    assert_eq!(report.checks().len(), 1);
    assert!(message_of(&report, "header").contains("handles 0, 1 and 2"));
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn a_wrong_header_size_warns_but_does_not_fail() {
    let mut spec = Image::valid();
    spec.header_size = Some(HEADER_V1_LEN as u32);
    let report = report_of(&spec.build());
    assert_eq!(status_of(&report, "v2-fields"), Status::Warn);
    let message = message_of(&report, "v2-fields");
    assert!(message.contains(&HEADER_V1_LEN.to_string()), "{message}");
    assert!(message.contains(&HEADER_V2_LEN.to_string()), "{message}");
    assert_eq!(report.exit_code(), 0);
}

#[test]
fn page_size_must_be_a_power_of_two_in_range() {
    for page in [256u32, 300, 131_072] {
        let mut built = Image::valid().build();
        put_u32(&mut built.image, PAGE_SIZE_OFFSET, page);
        let report = report_of(&built);
        assert_eq!(
            status_of(&report, "header"),
            Status::Fail,
            "page_size {page} should fail"
        );
        assert!(
            message_of(&report, "header").contains(&page.to_string()),
            "message does not name {page}: {}",
            message_of(&report, "header")
        );
        assert_eq!(report.exit_code(), 1);
    }
}

#[test]
fn a_page_smaller_than_the_header_fails() {
    // 512 is a legal page *size* in principle, but a 1660-byte v2 header cannot
    // fit in it, so the first section would start inside the header.
    let mut built = Image::valid().build();
    put_u32(&mut built.image, PAGE_SIZE_OFFSET, 512);
    let report = report_of(&built);
    assert_eq!(status_of(&report, "header"), Status::Fail);
    let message = message_of(&report, "header");
    assert!(message.contains("512"), "{message}");
    assert!(message.contains(&HEADER_V2_LEN.to_string()), "{message}");
    assert_eq!(report.exit_code(), 1);
}

#[test]
fn bad_magic_is_a_failed_header_check() {
    let mut built = Image::valid().build();
    built.image[0] = b'X';
    let report = report_of(&built);
    assert_eq!(status_of(&report, "header"), Status::Fail);
    assert_eq!(report.checks().len(), 1);
    assert!(message_of(&report, "header").contains("\"ANDROID!\""));
    assert_eq!(report.exit_code(), 1);
}

// --- command line -----------------------------------------------------------

#[test]
fn parse_args_takes_one_image_and_an_optional_limit() {
    match parse_args(["boot.img", "--verbose"].iter().map(|arg| arg.to_string())).unwrap() {
        Invocation::Verify(options) => {
            assert_eq!(options.image, PathBuf::from("boot.img"));
            assert_eq!(options.partition_size, None);
            assert!(options.verbose);
        }
        Invocation::Help => panic!("--verbose is not --help"),
    }
    match parse_args(
        ["boot.img", "--partition-size", "0x100000"]
            .iter()
            .map(|arg| arg.to_string()),
    )
    .unwrap()
    {
        Invocation::Verify(options) => {
            assert_eq!(options.partition_size, Some(1_048_576));
            assert!(!options.verbose);
        }
        Invocation::Help => panic!("a partition size is not --help"),
    }
    match parse_args(
        ["boot.img", "--partition-size=4096"]
            .iter()
            .map(|arg| arg.to_string()),
    )
    .unwrap()
    {
        Invocation::Verify(options) => assert_eq!(options.partition_size, Some(4096)),
        Invocation::Help => panic!("a partition size is not --help"),
    }
    assert_eq!(
        parse_args(["--help"].iter().map(|arg| arg.to_string())).unwrap(),
        Invocation::Help
    );
}

#[test]
fn parse_args_rejects_what_it_cannot_use() {
    for arguments in [
        vec!["boot.img", "extra.img"],
        vec!["boot.img", "--partition-size"],
        vec!["boot.img", "--partition-size", "0xzz"],
        vec!["boot.img", "--partition-size", "-1"],
        vec!["--unknown"],
        vec![],
    ] {
        assert!(
            parse_args(arguments.iter().map(|arg| arg.to_string())).is_err(),
            "{arguments:?} should be rejected"
        );
    }
}
