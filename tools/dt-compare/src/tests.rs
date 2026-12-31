//! Tests build their own blobs.
//!
//! No device tree is shipped with this crate, and that is deliberate: a test that
//! depends on a 200 KiB vendor blob cannot say what it broke, and a fixture that
//! large invites being regenerated rather than read. Every case below states the
//! tree it means in code and asserts on the report it produces.

use super::*;

// --- a minimal FDT writer ---------------------------------------------------

fn push_u32(out: &mut Vec<u8>, value: u32) {
    out.extend_from_slice(&value.to_be_bytes());
}

fn pad4(out: &mut Vec<u8>) {
    while out.len() % 4 != 0 {
        out.push(0);
    }
}

/// The strings block, handing out an offset per name.
#[derive(Default)]
struct Strings {
    bytes: Vec<u8>,
}

impl Strings {
    fn intern(&mut self, name: &str) -> u32 {
        let mut offset = 0;
        while offset < self.bytes.len() {
            let rest = &self.bytes[offset..];
            let end = rest
                .iter()
                .position(|byte| *byte == 0)
                .unwrap_or(rest.len());
            if &rest[..end] == name.as_bytes() {
                return offset as u32;
            }
            offset += end + 1;
        }
        let offset = self.bytes.len() as u32;
        self.bytes.extend_from_slice(name.as_bytes());
        self.bytes.push(0);
        offset
    }
}

fn begin_node(out: &mut Vec<u8>, name: &str) {
    push_u32(out, FDT_BEGIN_NODE);
    out.extend_from_slice(name.as_bytes());
    out.push(0);
    pad4(out);
}

fn end_node(out: &mut Vec<u8>) {
    push_u32(out, FDT_END_NODE);
}

fn property(out: &mut Vec<u8>, strings: &mut Strings, name: &str, value: &[u8]) {
    push_u32(out, FDT_PROP);
    push_u32(out, value.len() as u32);
    push_u32(out, strings.intern(name));
    out.extend_from_slice(value);
    pad4(out);
}

fn structure_end(out: &mut Vec<u8>) {
    push_u32(out, FDT_END);
}

/// A tree in the shape the tests talk about: a name, its properties and its
/// children.
struct NodeSpec {
    name: &'static str,
    properties: Vec<(&'static str, Vec<u8>)>,
    children: Vec<NodeSpec>,
}

fn node(name: &'static str) -> NodeSpec {
    NodeSpec {
        name,
        properties: Vec::new(),
        children: Vec::new(),
    }
}

impl NodeSpec {
    fn prop(mut self, name: &'static str, value: &[u8]) -> NodeSpec {
        self.properties.push((name, value.to_vec()));
        self
    }

    /// A device-tree string property includes its NUL; a test that forgets it
    /// would be testing a shape that never occurs in a real blob.
    fn text(self, name: &'static str, value: &str) -> NodeSpec {
        let mut bytes = value.as_bytes().to_vec();
        bytes.push(0);
        self.prop(name, &bytes)
    }

    fn cell(self, name: &'static str, value: u32) -> NodeSpec {
        self.prop(name, &value.to_be_bytes())
    }

    fn child(mut self, child: NodeSpec) -> NodeSpec {
        self.children.push(child);
        self
    }
}

fn emit(spec: &NodeSpec, out: &mut Vec<u8>, strings: &mut Strings) {
    begin_node(out, spec.name);
    for (name, value) in &spec.properties {
        property(out, strings, name, value);
    }
    for child in &spec.children {
        emit(child, out, strings);
    }
    end_node(out);
}

/// Header fields that the malformed cases need to vary.
struct Layout {
    reservations: Vec<(u64, u64)>,
    terminate_reservations: bool,
    magic: u32,
    version: u32,
}

impl Default for Layout {
    fn default() -> Layout {
        Layout {
            reservations: Vec::new(),
            terminate_reservations: true,
            magic: FDT_MAGIC,
            version: 17,
        }
    }
}

/// Lay out `header | reservation block | structure block | strings block`, the
/// order every real blob uses, and write the header fields that describe it.
fn assemble(structure: &[u8], strings: &[u8], layout: &Layout) -> Vec<u8> {
    let mut blob = vec![0u8; HEADER_LEN];
    let off_rsvmap = blob.len() as u32;
    for (address, size) in &layout.reservations {
        blob.extend_from_slice(&address.to_be_bytes());
        blob.extend_from_slice(&size.to_be_bytes());
    }
    if layout.terminate_reservations {
        blob.extend_from_slice(&[0u8; 16]);
    }
    let off_struct = blob.len() as u32;
    blob.extend_from_slice(structure);
    let off_strings = blob.len() as u32;
    blob.extend_from_slice(strings);
    let totalsize = blob.len() as u32;

    // Version 16 has no size fields; writing zeros there is what the kernel's
    // own reader expects of such a blob.
    let (size_strings, size_struct) = if layout.version >= 17 {
        (strings.len() as u32, structure.len() as u32)
    } else {
        (0, 0)
    };
    let fields = [
        layout.magic,
        totalsize,
        off_struct,
        off_strings,
        off_rsvmap,
        layout.version,
        16,
        0,
        size_strings,
        size_struct,
    ];
    for (index, value) in fields.iter().enumerate() {
        blob[index * 4..index * 4 + 4].copy_from_slice(&value.to_be_bytes());
    }
    blob
}

fn blob(spec: &NodeSpec) -> Vec<u8> {
    let mut structure = Vec::new();
    let mut strings = Strings::default();
    emit(spec, &mut structure, &mut strings);
    structure_end(&mut structure);
    assemble(&structure, &strings.bytes, &Layout::default())
}

fn tree(spec: &NodeSpec) -> Tree {
    match parse(&blob(spec)) {
        Ok(tree) => tree,
        Err(error) => panic!("synthetic blob did not parse: {error}"),
    }
}

fn compare_specs(a: &NodeSpec, b: &NodeSpec, relevance: &Relevance) -> Comparison {
    compare(&tree(a), &tree(b), relevance)
}

fn patch_u32(blob: &mut [u8], offset: usize, value: u32) {
    blob[offset..offset + 4].copy_from_slice(&value.to_be_bytes());
}

/// Where the structure block starts in a blob made with `Layout::default`: the
/// header, then an empty reservation block (its all-zero terminator).
const STRUCT: usize = HEADER_LEN + 16;

/// One node with two properties, used as the shared base of the diff cases.
fn reference_tree() -> NodeSpec {
    node("").text("model", "Nexus X88 Pro 20").child(
        node("soc").text("compatible", "rockchip,rk3566").child(
            node("regulator@0")
                .text("regulator-name", "vcc3v3")
                .cell("regulator-min-microvolt", 1_000_000)
                .text("regulator-always-on", ""),
        ),
    )
}

// --- parsing ----------------------------------------------------------------

#[test]
fn a_tree_parses_into_paths_from_the_root() {
    let parsed = tree(&reference_tree());
    assert_eq!(parsed.node_count(), 3);
    assert_eq!(parsed.property_count(), 5);
    assert!(parsed.node("/").is_some());
    assert_eq!(
        parsed.node("/soc").map(|node| node.path()),
        Some("/soc"),
        "children of the root hang off one slash, not two"
    );
    let regulator = match parsed.node("/soc/regulator@0") {
        Some(node) => node,
        None => panic!("regulator node is missing"),
    };
    assert_eq!(regulator.property("regulator-name"), Some(&b"vcc3v3\0"[..]));
    assert_eq!(
        regulator.property("regulator-min-microvolt"),
        Some(&1_000_000u32.to_be_bytes()[..])
    );
}

#[test]
fn the_root_name_field_is_ignored() {
    // The root's name is normally empty. "dtb" here proves the path still starts
    // at "/", so two blobs cannot differ over a field the kernel does not read.
    let parsed = tree(&node("dtb"));
    assert_eq!(parsed.node_count(), 1);
    assert!(parsed.node("/").is_some());
    assert!(parsed.node("/dtb").is_none());
}

#[test]
fn nop_tokens_are_skipped() {
    let mut structure = Vec::new();
    let mut strings = Strings::default();
    push_u32(&mut structure, FDT_NOP);
    begin_node(&mut structure, "");
    push_u32(&mut structure, FDT_NOP);
    property(&mut structure, &mut strings, "status", b"okay\0");
    push_u32(&mut structure, FDT_NOP);
    end_node(&mut structure);
    structure_end(&mut structure);

    let parsed = parse(&assemble(&structure, &strings.bytes, &Layout::default()));
    let parsed = match parsed {
        Ok(tree) => tree,
        Err(error) => panic!("NOP-padded blob did not parse: {error}"),
    };
    assert_eq!(
        parsed.node("/").and_then(|node| node.property("status")),
        Some(&b"okay\0"[..])
    );
}

#[test]
fn memory_reservations_are_parsed() {
    let mut structure = Vec::new();
    let strings = Strings::default();
    begin_node(&mut structure, "");
    end_node(&mut structure);
    structure_end(&mut structure);

    let layout = Layout {
        reservations: vec![(0x1000_0000, 0x0010_0000), (0x0, 0x2000)],
        ..Layout::default()
    };
    let parsed = match parse(&assemble(&structure, &strings.bytes, &layout)) {
        Ok(tree) => tree,
        Err(error) => panic!("blob with reservations did not parse: {error}"),
    };
    assert_eq!(
        parsed.reservations().to_vec(),
        vec![
            Reservation {
                address: 0x1000_0000,
                size: 0x0010_0000
            },
            Reservation {
                address: 0,
                size: 0x2000
            }
        ]
    );
}

#[test]
fn a_version_16_header_parses() {
    // Some vendor loaders still emit version 16, which has no size fields. The
    // reader must not depend on them being present.
    let mut structure = Vec::new();
    let mut strings = Strings::default();
    begin_node(&mut structure, "");
    property(&mut structure, &mut strings, "model", b"v16\0");
    end_node(&mut structure);
    structure_end(&mut structure);

    let layout = Layout {
        version: 16,
        ..Layout::default()
    };
    let parsed = match parse(&assemble(&structure, &strings.bytes, &layout)) {
        Ok(tree) => tree,
        Err(error) => panic!("version 16 blob did not parse: {error}"),
    };
    assert_eq!(
        parsed.node("/").and_then(|node| node.property("model")),
        Some(&b"v16\0"[..])
    );
}

// --- differences ------------------------------------------------------------

#[test]
fn identical_trees_report_no_differences() {
    let comparison = compare_specs(
        &reference_tree(),
        &reference_tree(),
        &Relevance::everything(),
    );
    assert!(!comparison.has_differences());
    assert!(comparison.only_in_a.is_empty());
    assert!(comparison.only_in_b.is_empty());
    assert!(comparison.changed.is_empty());
    assert_eq!(comparison.nodes_compared, 3);
    assert_eq!(comparison.properties_compared, 5);
    let rendered = comparison.render();
    assert!(
        rendered.contains("no differences"),
        "report should say so plainly: {rendered}"
    );
    assert!(
        rendered.contains(
            "summary: nodes compared 3, added 0 (only in B), removed 0 (only in A); \
             properties compared 5, differing 0"
        ),
        "summary line drifted: {rendered}"
    );
}

#[test]
fn an_added_node_is_reported_by_path() {
    let a = reference_tree();
    let b = node("").text("model", "Nexus X88 Pro 20").child(
        node("soc")
            .text("compatible", "rockchip,rk3566")
            .child(
                node("regulator@0")
                    .text("regulator-name", "vcc3v3")
                    .cell("regulator-min-microvolt", 1_000_000)
                    .text("regulator-always-on", ""),
            )
            .child(node("regulator@1").text("regulator-name", "vcc5v0")),
    );

    let comparison = compare_specs(&a, &b, &Relevance::everything());
    assert_eq!(comparison.only_in_b, vec![String::from("/soc/regulator@1")]);
    assert!(comparison.only_in_a.is_empty());
    assert!(comparison.changed.is_empty());
    assert_eq!(comparison.nodes_compared, 3);
    let rendered = comparison.render();
    assert!(
        rendered.contains("nodes only in B (added): 1\n  /soc/regulator@1"),
        "added node section is wrong: {rendered}"
    );
    assert!(
        rendered.contains("added 1 (only in B)"),
        "summary should count the addition: {rendered}"
    );
}

#[test]
fn a_removed_node_is_reported_by_path() {
    let a = reference_tree().child(node("spi@fe670000").text("status", "okay"));
    let b = reference_tree();

    let comparison = compare_specs(&a, &b, &Relevance::everything());
    assert_eq!(comparison.only_in_a, vec![String::from("/spi@fe670000")]);
    assert!(comparison.only_in_b.is_empty());
    let rendered = comparison.render();
    assert!(
        rendered.contains("nodes only in A (removed): 1\n  /spi@fe670000"),
        "removed node section is wrong: {rendered}"
    );
    assert!(rendered.contains("removed 1 (only in A)"));
}

#[test]
fn a_node_that_moved_is_one_removal_and_one_addition() {
    // Paths, not names, are the identity. A node that moved is not "the same
    // node with a new parent": its phandle references now resolve elsewhere.
    let a = node("").child(node("soc").child(node("gpu").text("status", "okay")));
    let b =
        node("").child(node("soc").child(node("power").child(node("gpu").text("status", "okay"))));

    let comparison = compare_specs(&a, &b, &Relevance::everything());
    assert_eq!(comparison.only_in_a, vec![String::from("/soc/gpu")]);
    // The new parent is an addition in its own right: the tree gained a node
    // that had no counterpart under the same path on the other side.
    assert_eq!(
        comparison.only_in_b,
        vec![String::from("/soc/power"), String::from("/soc/power/gpu")]
    );
}

#[test]
fn a_changed_property_shows_both_values_as_text() {
    let a = node("").text("bootargs", "console=ttyFIQ0 earlycon=uart8250");
    let b = node("").text("bootargs", "console=ttyS2 earlycon=uart8250");

    let comparison = compare_specs(&a, &b, &Relevance::everything());
    assert_eq!(comparison.changed.len(), 1);
    let change = &comparison.changed[0];
    assert_eq!(change.path, "/");
    assert_eq!(change.property, "bootargs");
    assert_eq!(
        change.a.as_deref(),
        Some(&b"console=ttyFIQ0 earlycon=uart8250\0"[..])
    );
    assert_eq!(
        change.b.as_deref(),
        Some(&b"console=ttyS2 earlycon=uart8250\0"[..])
    );

    let rendered = comparison.render();
    assert!(
        rendered.contains(
            "  /: bootargs\n    A: \"console=ttyFIQ0 earlycon=uart8250\"\n    B: \"console=ttyS2 earlycon=uart8250\""
        ),
        "property section is wrong: {rendered}"
    );
}

#[test]
fn a_changed_property_length_is_visible() {
    // The case that motivated the tool: a `reg`-style property that keeps its
    // first cell and gains a second one. `dtc` prints both as hex, and the extra
    // cell is easy to miss; the report prints the values and their lengths.
    let a = node("").prop("assigned-clock-rates", &1_000_000u32.to_be_bytes());
    let b = node("").prop("assigned-clock-rates", &1_000_000u64.to_be_bytes());

    let comparison = compare_specs(&a, &b, &Relevance::everything());
    assert_eq!(comparison.changed.len(), 1);
    let change = &comparison.changed[0];
    assert_eq!(change.a.as_ref().map(|value| value.len()), Some(4));
    assert_eq!(change.b.as_ref().map(|value| value.len()), Some(8));

    let rendered = comparison.render();
    assert!(
        rendered.contains("A: 00 0f 42 40 (1000000)"),
        "4-byte value should read as a number: {rendered}"
    );
    assert!(
        rendered.contains("B: 00 00 00 00 00 0f 42 40 (1000000)"),
        "8-byte value should show all eight bytes: {rendered}"
    );
}

#[test]
fn a_property_present_on_one_side_only_is_a_difference() {
    let a = node("").child(node("vcc3v3").text("regulator-always-on", ""));
    let b = node("").child(node("vcc3v3"));

    let comparison = compare_specs(&a, &b, &Relevance::everything());
    assert_eq!(comparison.changed.len(), 1);
    let change = &comparison.changed[0];
    // The property is present with a single NUL byte: a flag, not an empty value.
    assert_eq!(change.a.as_deref(), Some(&b"\0"[..]));
    assert_eq!(change.b, None);
    let rendered = comparison.render();
    assert!(
        rendered.contains("B: (absent)"),
        "a missing property must read as absent: {rendered}"
    );
    assert!(
        rendered.contains("present on one side only"),
        "the report should name the shape of the difference: {rendered}"
    );
}

#[test]
fn property_changes_are_sorted_across_paths_and_names() {
    let a = node("")
        .text("model", "a")
        .child(
            node("soc")
                .text("status", "okay")
                .cell("clock-frequency", 1),
        )
        .child(node("chosen").text("bootargs", "a"));
    let b = node("")
        .text("model", "b")
        .child(
            node("soc")
                .text("status", "disabled")
                .cell("clock-frequency", 2),
        )
        .child(node("chosen").text("bootargs", "b"));

    let comparison = compare_specs(&a, &b, &Relevance::everything());
    let keys: Vec<(&str, &str)> = comparison
        .changed
        .iter()
        .map(|change| (change.path.as_str(), change.property.as_str()))
        .collect();
    assert_eq!(
        keys,
        vec![
            ("/", "model"),
            ("/chosen", "bootargs"),
            ("/soc", "clock-frequency"),
            ("/soc", "status"),
        ]
    );
}

// --- malformed input --------------------------------------------------------

#[test]
fn a_short_blob_is_a_clean_error() {
    let error = match parse(&[]) {
        Ok(_) => panic!("an empty blob must not parse"),
        Err(error) => error,
    };
    assert_eq!(error, ParseError::TruncatedHeader { len: 0 });
    assert!(error
        .to_string()
        .contains("shorter than the 40-byte header"));

    let error = match parse(&[0xd0, 0x0d, 0xfe, 0xed, 0, 0, 0, 1]) {
        Ok(_) => panic!("a stub blob must not parse"),
        Err(error) => error,
    };
    assert!(matches!(error, ParseError::TruncatedHeader { len: 8 }));
}

#[test]
fn a_foreign_magic_is_rejected() {
    let mut bytes = blob(&reference_tree());
    patch_u32(&mut bytes, 0, 0x1234_5678);
    let error = match parse(&bytes) {
        Ok(_) => panic!("a wrong magic must not parse"),
        Err(error) => error,
    };
    assert_eq!(error, ParseError::BadMagic { magic: 0x1234_5678 });
    assert!(error.to_string().contains("not a flattened device tree"));
}

#[test]
fn a_total_size_beyond_the_file_is_rejected() {
    let mut bytes = blob(&reference_tree());
    let declared = (bytes.len() + 4) as u32;
    patch_u32(&mut bytes, 4, declared);
    let error = match parse(&bytes) {
        Ok(_) => panic!("an over-declared total size must not parse"),
        Err(error) => error,
    };
    assert_eq!(
        error,
        ParseError::BadTotalSize {
            declared: declared as usize,
            actual: bytes.len(),
        }
    );
}

#[test]
fn an_unsupported_version_is_rejected() {
    let mut structure = Vec::new();
    let strings = Strings::default();
    begin_node(&mut structure, "");
    end_node(&mut structure);
    structure_end(&mut structure);
    let layout = Layout {
        version: 12,
        ..Layout::default()
    };
    let error = match parse(&assemble(&structure, &strings.bytes, &layout)) {
        Ok(_) => panic!("version 12 must not parse"),
        Err(error) => error,
    };
    assert_eq!(error, ParseError::UnsupportedVersion { version: 12 });
}

#[test]
fn a_structure_block_without_its_end_token_is_rejected() {
    let mut structure = Vec::new();
    let mut strings = Strings::default();
    begin_node(&mut structure, "");
    property(&mut structure, &mut strings, "model", b"x\0");
    end_node(&mut structure);

    let error = match parse(&assemble(&structure, &strings.bytes, &Layout::default())) {
        Ok(_) => panic!("a block without FDT_END must not parse"),
        Err(error) => error,
    };
    assert!(
        matches!(error, ParseError::OutOfBounds { field, .. } if field == "structure token"),
        "unexpected error: {error}"
    );
}

#[test]
fn a_property_longer_than_its_block_is_rejected() {
    let mut structure = Vec::new();
    let mut strings = Strings::default();
    begin_node(&mut structure, "");
    push_u32(&mut structure, FDT_PROP);
    push_u32(&mut structure, 0x1_0000);
    push_u32(&mut structure, strings.intern("status"));
    end_node(&mut structure);
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, &strings.bytes, &Layout::default())) {
        Ok(_) => panic!("an oversized property length must not parse"),
        Err(error) => error,
    };
    assert!(
        matches!(error, ParseError::OutOfBounds { field, .. } if field == "property value"),
        "unexpected error: {error}"
    );
}

#[test]
fn an_unterminated_node_name_is_rejected() {
    // A name with no NUL, and no zero byte anywhere after it to stand in for one.
    let mut structure = Vec::new();
    push_u32(&mut structure, FDT_BEGIN_NODE);
    structure.extend_from_slice(b"socxxx");

    let error = match parse(&assemble(&structure, b"", &Layout::default())) {
        Ok(_) => panic!("an unterminated name must not parse"),
        Err(error) => error,
    };
    assert_eq!(
        error,
        ParseError::UnterminatedString {
            field: "node name",
            offset: STRUCT + 4,
        }
    );
}

#[test]
fn a_property_name_outside_the_strings_block_is_rejected() {
    let mut structure = Vec::new();
    begin_node(&mut structure, "");
    push_u32(&mut structure, FDT_PROP);
    push_u32(&mut structure, 0);
    push_u32(&mut structure, 0x100);
    end_node(&mut structure);
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"status\0", &Layout::default())) {
        Ok(_) => panic!("a bad name offset must not parse"),
        Err(error) => error,
    };
    assert!(
        matches!(error, ParseError::UnknownPropertyName { offset: 0x100, .. }),
        "unexpected error: {error}"
    );
}

#[test]
fn an_unterminated_property_name_is_rejected() {
    let mut structure = Vec::new();
    begin_node(&mut structure, "");
    push_u32(&mut structure, FDT_PROP);
    push_u32(&mut structure, 0);
    push_u32(&mut structure, 0);
    end_node(&mut structure);
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"status", &Layout::default())) {
        Ok(_) => panic!("an unterminated property name must not parse"),
        Err(error) => error,
    };
    assert!(matches!(error, ParseError::UnknownPropertyName { .. }));
}

#[test]
fn a_property_outside_a_node_is_rejected() {
    let mut structure = Vec::new();
    push_u32(&mut structure, FDT_PROP);
    push_u32(&mut structure, 0);
    push_u32(&mut structure, 0);
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"status\0", &Layout::default())) {
        Ok(_) => panic!("a property outside a node must not parse"),
        Err(error) => error,
    };
    assert_eq!(error, ParseError::PropertyOutsideNode { offset: STRUCT });
}

#[test]
fn a_stray_end_node_is_rejected() {
    let mut structure = Vec::new();
    end_node(&mut structure);
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"", &Layout::default())) {
        Ok(_) => panic!("a stray FDT_END_NODE must not parse"),
        Err(error) => error,
    };
    assert_eq!(error, ParseError::StrayEndNode { offset: STRUCT });
}

#[test]
fn an_end_token_inside_a_node_is_rejected() {
    let mut structure = Vec::new();
    begin_node(&mut structure, "");
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"", &Layout::default())) {
        Ok(_) => panic!("FDT_END with a node open must not parse"),
        Err(error) => error,
    };
    // The empty root name is padded to four bytes, so the end token follows it.
    assert_eq!(error, ParseError::EndInsideNode { offset: STRUCT + 8 });
}

#[test]
fn a_tree_without_a_root_node_is_rejected() {
    let mut structure = Vec::new();
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"", &Layout::default())) {
        Ok(_) => panic!("an empty structure block must not parse"),
        Err(error) => error,
    };
    assert_eq!(error, ParseError::MissingRootNode);
}

#[test]
fn a_second_root_node_is_rejected() {
    let mut structure = Vec::new();
    begin_node(&mut structure, "");
    end_node(&mut structure);
    begin_node(&mut structure, "");
    end_node(&mut structure);
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"", &Layout::default())) {
        Ok(_) => panic!("two roots must not parse"),
        Err(error) => error,
    };
    assert!(
        matches!(error, ParseError::MultipleRootNodes { offset } if offset == STRUCT + 12),
        "unexpected error: {error}"
    );
}

#[test]
fn an_unknown_token_is_rejected() {
    let mut structure = Vec::new();
    begin_node(&mut structure, "");
    push_u32(&mut structure, 0x55);
    end_node(&mut structure);
    structure_end(&mut structure);

    let error = match parse(&assemble(&structure, b"", &Layout::default())) {
        Ok(_) => panic!("an unknown token must not parse"),
        Err(error) => error,
    };
    assert_eq!(
        error,
        ParseError::UnexpectedToken {
            token: 0x55,
            offset: STRUCT + 8,
        }
    );
}

#[test]
fn a_reservation_block_without_its_terminator_is_rejected() {
    let layout = Layout {
        reservations: vec![(0x1000_0000, 0x1000)],
        terminate_reservations: false,
        ..Layout::default()
    };
    let bytes = assemble(b"", b"", &layout);
    let error = match parse(&bytes) {
        Ok(_) => panic!("an unterminated reservation block must not parse"),
        Err(error) => error,
    };
    assert!(
        matches!(error, ParseError::MissingReservationTerminator { .. }),
        "unexpected error: {error}"
    );
}

// --- value rendering --------------------------------------------------------

#[test]
fn values_render_as_text_when_they_are_text() {
    assert_eq!(format_value(b"okay\0"), "\"okay\" (hex 6f 6b 61 79 00)");
    assert_eq!(format_value(b"okay"), "\"okay\" (hex 6f 6b 61 79)");
    assert_eq!(format_value(b"a\0b\0"), "\"a\" \"b\" (hex 61 00 62 00)");
    assert_eq!(format_value(b""), "(empty)");
    // Long values are strings by any reading, and a hex dump of one would bury
    // the text that changed.
    assert_eq!(
        format_value(b"console=ttyFIQ0 earlycon=uart8250\0"),
        "\"console=ttyFIQ0 earlycon=uart8250\""
    );
}

#[test]
fn a_printable_cell_is_shown_as_text_and_hex() {
    // 0x31323334 is both a plausible cell and the string "1234". Printing only
    // one of them would invite the wrong reading of a four-byte property.
    let value = 0x3132_3334u32.to_be_bytes();
    assert_eq!(format_value(&value), "\"1234\" (hex 31 32 33 34)");
}

#[test]
fn values_render_as_hex_with_a_number_when_they_are_cells() {
    assert_eq!(
        format_value(&1_000_000u32.to_be_bytes()),
        "00 0f 42 40 (1000000)"
    );
    assert_eq!(
        format_value(&0u64.to_be_bytes()),
        "00 00 00 00 00 00 00 00 (0)"
    );
    assert_eq!(format_value(&[0xde, 0xad, 0xbe]), "de ad be");
    // A one-byte cell and a four-byte string of NULs are both binary.
    assert_eq!(format_value(&[0x01]), "01");
    assert_eq!(format_value(&[0, 0, 0, 0]), "00 00 00 00 (0)");
}

// --- filtering --------------------------------------------------------------

#[test]
fn the_power_filter_keeps_regulator_changes_and_counts_the_rest() {
    // `/chosen` is not power-relevant, so its change is dropped but counted. The
    // regulator change stays, and so does the `status` change under it: the node
    // is a regulator, and a regulator that got disabled is exactly the kind of
    // difference this filter exists to surface.
    let a = node("")
        .child(
            node("regulator@0")
                .cell("regulator-min-microvolt", 1_000_000)
                .text("status", "okay"),
        )
        .child(node("chosen").text("bootargs", "console=ttyFIQ0"));
    let b = node("")
        .child(
            node("regulator@0")
                .cell("regulator-min-microvolt", 3_300_000)
                .text("status", "disabled"),
        )
        .child(node("chosen").text("bootargs", "console=ttyS2"));

    let comparison = compare_specs(&a, &b, &Relevance::power());
    assert_eq!(comparison.changed.len(), 2);
    assert_eq!(comparison.changed[0].property, "regulator-min-microvolt");
    assert_eq!(comparison.changed[1].property, "status");
    assert_eq!(
        comparison.suppressed, 1,
        "the bootargs change is not power-relevant and must be counted, not hidden"
    );
    let rendered = comparison.render();
    assert!(
        rendered.contains("filter: 15 keywords, 1 differing entries not matching"),
        "a filtered report must say what it dropped: {rendered}"
    );
    assert!(
        !rendered.contains("bootargs"),
        "a filtered report must not print the suppressed change: {rendered}"
    );
}

#[test]
fn the_power_filter_matches_on_the_node_path() {
    // `reg` says nothing about power, but the node it lives on does. Dropping it
    // would hide a clock frequency change, which is one of the reasons a 6.1
    // tree fails to boot where a 4.19 tree did.
    let a = node("").child(node("clock-controller@fdd20000").cell("reg", 1));
    let b = node("").child(node("clock-controller@fdd20000").cell("reg", 2));

    let comparison = compare_specs(&a, &b, &Relevance::power());
    assert_eq!(comparison.changed.len(), 1);
    assert_eq!(comparison.changed[0].path, "/clock-controller@fdd20000");
}

#[test]
fn the_power_filter_keeps_nodes_whose_path_is_relevant() {
    let a = node("").child(node("soc"));
    let b = node("").child(node("soc").child(node("io-domain@fe530000")));

    let comparison = compare_specs(&a, &b, &Relevance::power());
    assert_eq!(
        comparison.only_in_b,
        vec![String::from("/soc/io-domain@fe530000")]
    );
    assert_eq!(comparison.suppressed, 0);
}

#[test]
fn a_filter_that_hides_everything_still_counts_what_it_hid() {
    // The exit status answers "did anything the caller asked about change", so a
    // run whose differences are all filtered is a clean run. The suppressed
    // count keeps that from reading as "the trees are identical".
    let a = node("").child(node("chosen").text("bootargs", "a"));
    let b = node("").child(node("chosen").text("bootargs", "b"));

    let comparison = compare_specs(&a, &b, &Relevance::power());
    assert!(!comparison.has_differences());
    assert_eq!(comparison.suppressed, 1);
    let rendered = comparison.render();
    assert!(rendered.contains("no differences"));
    assert!(rendered.contains("1 differing entries not matching"));
}

#[test]
fn a_custom_keyword_list_matches_case_insensitively() {
    let relevance = Relevance::with_keywords(["VBUS", " vbus-supply ", ""]);
    assert_eq!(relevance.keywords().to_vec(), vec!["vbus", "vbus-supply"]);
    assert!(relevance.matches("/vbus", None));
    assert!(relevance.matches("/chosen", Some("vbus-supply")));
    assert!(!relevance.matches("/chosen", Some("bootargs")));
}

#[test]
fn an_empty_keyword_list_filters_nothing() {
    // `--relevant ""` is refused at the command line, but the library must not
    // treat an empty filter as "hide everything": that looks like two identical
    // trees, which is the one wrong answer this tool must never give.
    let relevance = Relevance::with_keywords(["", "  "]);
    assert!(relevance.is_empty());
    assert!(relevance.matches("/anything", Some("anything")));

    let comparison = compare_specs(
        &node("").text("model", "a"),
        &node("").text("model", "b"),
        &relevance,
    );
    assert_eq!(comparison.changed.len(), 1);
    assert_eq!(comparison.suppressed, 0);
}

// --- command line -----------------------------------------------------------

fn parse_args_of(args: &[&str]) -> Result<Invocation, String> {
    parse_args(args.iter().map(|arg| arg.to_string()))
}

#[test]
fn two_paths_are_a_comparison_with_no_filter() {
    let invocation = parse_args_of(&["a.dtb", "b.dtb"]);
    match invocation {
        Ok(Invocation::Compare(options)) => {
            assert_eq!(options.a, PathBuf::from("a.dtb"));
            assert_eq!(options.b, PathBuf::from("b.dtb"));
            assert!(options.relevance.is_empty());
        }
        other => panic!("expected a comparison, got {other:?}"),
    }
}

#[test]
fn only_power_may_appear_anywhere() {
    let invocation = parse_args_of(&["--only-power", "a.dtb", "b.dtb"]);
    match invocation {
        Ok(Invocation::Compare(options)) => {
            assert_eq!(options.relevance, Relevance::power());
        }
        other => panic!("expected a comparison, got {other:?}"),
    }

    let invocation = parse_args_of(&["a.dtb", "b.dtb", "--only-power"]);
    assert!(matches!(
        invocation,
        Ok(Invocation::Compare(options)) if !options.relevance.is_empty()
    ));
}

#[test]
fn relevant_takes_a_comma_separated_list() {
    let invocation = parse_args_of(&["a.dtb", "b.dtb", "--relevant", "clock, pinctrl"]);
    match invocation {
        Ok(Invocation::Compare(options)) => {
            assert_eq!(
                options.relevance.keywords().to_vec(),
                vec!["clock", "pinctrl"]
            );
        }
        other => panic!("expected a comparison, got {other:?}"),
    }
}

#[test]
fn conflicting_or_incomplete_arguments_are_refused() {
    assert!(parse_args_of(&["a.dtb"]).is_err());
    assert!(parse_args_of(&[]).is_err());
    assert!(parse_args_of(&["a.dtb", "b.dtb", "c.dtb"]).is_err());
    assert!(parse_args_of(&["--bogus", "a.dtb", "b.dtb"]).is_err());
    assert!(parse_args_of(&["a.dtb", "b.dtb", "--relevant"]).is_err());
    assert!(parse_args_of(&["a.dtb", "b.dtb", "--relevant", ""]).is_err());
    assert!(parse_args_of(&["a.dtb", "b.dtb", "--only-power", "--relevant", "clock"]).is_err());
}

#[test]
fn help_short_circuits_the_paths() {
    assert_eq!(parse_args_of(&["--help"]), Ok(Invocation::Help));
    assert_eq!(parse_args_of(&["-h"]), Ok(Invocation::Help));
}
