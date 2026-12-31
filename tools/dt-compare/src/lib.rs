//! Parse and compare two flattened device trees.
//!
//! The job this exists for is narrow: a 6.1 kernel does not boot on a board whose
//! stock kernel is 4.19, and the device tree is one of the few inputs that
//! changed between those boots. Comparing `dtc` text output by hand is slow, and
//! `dtc` prints in a form that hides the two things that matter most here — a
//! property that changed length, and a property that disappeared entirely.
//! Reading the blobs directly keeps both visible.
//!
//! Only `std` is used. The build environment is offline, so a crate from
//! crates.io is not an option even when one would be convenient.
//!
//! The parser is deliberately strict about structure and forgiving about
//! content: a malformed blob is reported with an offset rather than guessed at,
//! because a half-parsed device tree produces a confident wrong answer about a
//! board that will not boot. Nothing here panics on bad input; every failure is a
//! `ParseError` with a position in it.

use std::collections::BTreeMap;
use std::fmt;
use std::fmt::Write as _;
use std::ops::Range;
use std::path::PathBuf;

/// `0xd00dfeed`, big-endian, the first four bytes of every flattened device tree.
pub const FDT_MAGIC: u32 = 0xd00d_feed;

const FDT_BEGIN_NODE: u32 = 1;
const FDT_END_NODE: u32 = 2;
const FDT_PROP: u32 = 3;
const FDT_NOP: u32 = 4;
const FDT_END: u32 = 9;

/// The version-17 header is 40 bytes; nothing before it is readable.
const HEADER_LEN: usize = 40;
const MIN_VERSION: u32 = 16;
const MAX_VERSION: u32 = 17;

/// A real tree is under 20 levels deep. The limit is not about recursion — the
/// parser uses an explicit stack — but about refusing a corrupt blob that opens
/// nodes faster than it closes them: without it, the path strings would grow
/// without bound and the report would be unreadable.
const MAX_DEPTH: usize = 64;

/// Names that decide whether a board keeps its power rails up.
///
/// The list is the one the bring-up notes keep coming back to: a missing
/// regulator, an inverted `*supply`, a renamed `pinctrl` state or a lost
/// `io-domain` is the usual reason a 6.1 tree powers down where a 4.19 tree did
/// not. It is a filter, not a classifier: everything it matches is still printed
/// in full.
pub const POWER_KEYWORDS: &[&str] = &[
    "regulator",
    "supply",
    "voltage",
    "clock",
    "pinctrl",
    "power",
    "reset",
    "io-domain",
    "suspend",
    "opp",
    "dmc",
    "vccio",
    "pmuio",
    "always-on",
    "boot-on",
];

/// A memory reservation block entry, as `(address, size)`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Reservation {
    pub address: u64,
    pub size: u64,
}

/// One node, with its properties in name order so reports are stable.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Node {
    path: String,
    properties: BTreeMap<String, Vec<u8>>,
}

impl Node {
    fn new(path: String) -> Node {
        Node {
            path,
            properties: BTreeMap::new(),
        }
    }

    /// Absolute path from the root, e.g. `/soc/regulator@0`.
    pub fn path(&self) -> &str {
        &self.path
    }

    pub fn properties(&self) -> impl Iterator<Item = (&str, &[u8])> {
        self.properties
            .iter()
            .map(|(name, value)| (name.as_str(), value.as_slice()))
    }

    pub fn property(&self, name: &str) -> Option<&[u8]> {
        self.properties.get(name).map(|value| value.as_slice())
    }
}

/// A parsed tree: every node keyed by absolute path.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Tree {
    nodes: BTreeMap<String, Node>,
    reservations: Vec<Reservation>,
}

impl Tree {
    pub fn nodes(&self) -> impl Iterator<Item = &Node> {
        self.nodes.values()
    }

    pub fn node(&self, path: &str) -> Option<&Node> {
        self.nodes.get(path)
    }

    pub fn node_count(&self) -> usize {
        self.nodes.len()
    }

    pub fn property_count(&self) -> usize {
        self.nodes.values().map(|node| node.properties.len()).sum()
    }

    pub fn reservations(&self) -> &[Reservation] {
        &self.reservations
    }
}

/// Why a blob could not be read. Every variant carries the place it gave up at,
/// because "not a device tree" without an offset sends the reader back to `xxd`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ParseError {
    TruncatedHeader {
        len: usize,
    },
    BadMagic {
        magic: u32,
    },
    BadTotalSize {
        declared: usize,
        actual: usize,
    },
    UnsupportedVersion {
        version: u32,
    },
    RegionOutOfBounds {
        field: &'static str,
        offset: usize,
        size: usize,
        totalsize: usize,
    },
    RegionInsideHeader {
        field: &'static str,
        offset: usize,
    },
    OutOfBounds {
        field: &'static str,
        offset: usize,
        size: usize,
        limit: usize,
    },
    UnterminatedString {
        field: &'static str,
        offset: usize,
    },
    InvalidName {
        field: &'static str,
        offset: usize,
    },
    UnknownPropertyName {
        offset: usize,
        size: usize,
    },
    MissingReservationTerminator {
        offset: usize,
    },
    UnexpectedToken {
        token: u32,
        offset: usize,
    },
    PropertyOutsideNode {
        offset: usize,
    },
    StrayEndNode {
        offset: usize,
    },
    EndInsideNode {
        offset: usize,
    },
    MissingRootNode,
    MultipleRootNodes {
        offset: usize,
    },
    NestingTooDeep {
        limit: usize,
    },
}

impl fmt::Display for ParseError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            ParseError::TruncatedHeader { len } => write!(
                formatter,
                "blob is {len} bytes, shorter than the {HEADER_LEN}-byte header"
            ),
            ParseError::BadMagic { magic } => write!(
                formatter,
                "magic is 0x{magic:08x}, expected 0x{FDT_MAGIC:08x}; this is not a flattened device tree"
            ),
            ParseError::BadTotalSize { declared, actual } => write!(
                formatter,
                "header declares {declared} bytes but the file holds {actual}"
            ),
            ParseError::UnsupportedVersion { version } => write!(
                formatter,
                "header version {version} is not supported; this reads 16 and 17"
            ),
            ParseError::RegionOutOfBounds {
                field,
                offset,
                size,
                totalsize,
            } => write!(
                formatter,
                "header field {field} spans 0x{offset:x}..0x{:x}, past the declared total of 0x{totalsize:x}",
                offset.saturating_add(*size)
            ),
            ParseError::RegionInsideHeader { field, offset } => write!(
                formatter,
                "header field {field} points at 0x{offset:x}, inside the {HEADER_LEN}-byte header"
            ),
            ParseError::OutOfBounds {
                field,
                offset,
                size,
                limit,
            } => write!(
                formatter,
                "{field} at 0x{offset:x} needs {size} bytes, but the region ends at 0x{limit:x}"
            ),
            ParseError::UnterminatedString { field, offset } => {
                write!(formatter, "{field} at 0x{offset:x} has no NUL terminator")
            }
            ParseError::InvalidName { field, offset } => {
                write!(formatter, "{field} at 0x{offset:x} is not UTF-8")
            }
            ParseError::UnknownPropertyName { offset, size } => write!(
                formatter,
                "property name offset 0x{offset:x} is not a string in the {size}-byte strings block"
            ),
            ParseError::MissingReservationTerminator { offset } => write!(
                formatter,
                "memory reservation block at 0x{offset:x} runs to the end of the blob without its all-zero terminator"
            ),
            ParseError::UnexpectedToken { token, offset } => write!(
                formatter,
                "token 0x{token:x} at 0x{offset:x} is not a structure token"
            ),
            ParseError::PropertyOutsideNode { offset } => write!(
                formatter,
                "property at 0x{offset:x} is outside any node"
            ),
            ParseError::StrayEndNode { offset } => {
                write!(formatter, "FDT_END_NODE at 0x{offset:x} closes no node")
            }
            ParseError::EndInsideNode { offset } => write!(
                formatter,
                "FDT_END at 0x{offset:x} arrives while a node is still open"
            ),
            ParseError::MissingRootNode => write!(formatter, "structure block holds no root node"),
            ParseError::MultipleRootNodes { offset } => write!(
                formatter,
                "a second root node starts at 0x{offset:x}; a tree has exactly one"
            ),
            ParseError::NestingTooDeep { limit } => {
                write!(formatter, "nodes nest deeper than {limit} levels")
            }
        }
    }
}

impl std::error::Error for ParseError {}

/// Read a big-endian `u32` that must lie inside `offset..limit`.
fn read_u32(
    bytes: &[u8],
    offset: usize,
    limit: usize,
    field: &'static str,
) -> Result<u32, ParseError> {
    let slice = slice_within(bytes, offset, 4, limit, field)?;
    let word: [u8; 4] = slice.try_into().map_err(|_| ParseError::OutOfBounds {
        field,
        offset,
        size: 4,
        limit,
    })?;
    Ok(u32::from_be_bytes(word))
}

fn read_u64(
    bytes: &[u8],
    offset: usize,
    limit: usize,
    field: &'static str,
) -> Result<u64, ParseError> {
    let slice = slice_within(bytes, offset, 8, limit, field)?;
    let word: [u8; 8] = slice.try_into().map_err(|_| ParseError::OutOfBounds {
        field,
        offset,
        size: 8,
        limit,
    })?;
    Ok(u64::from_be_bytes(word))
}

fn slice_within<'a>(
    bytes: &'a [u8],
    offset: usize,
    size: usize,
    limit: usize,
    field: &'static str,
) -> Result<&'a [u8], ParseError> {
    let end =
        offset
            .checked_add(size)
            .filter(|end| *end <= limit)
            .ok_or(ParseError::OutOfBounds {
                field,
                offset,
                size,
                limit,
            })?;
    bytes.get(offset..end).ok_or(ParseError::OutOfBounds {
        field,
        offset,
        size,
        limit,
    })
}

/// A NUL-terminated string inside `offset..limit`, and the offset just past it.
fn read_c_string<'a>(
    bytes: &'a [u8],
    offset: usize,
    limit: usize,
    field: &'static str,
) -> Result<(&'a str, usize), ParseError> {
    let rest = bytes.get(offset..limit).ok_or(ParseError::OutOfBounds {
        field,
        offset,
        size: 1,
        limit,
    })?;
    let terminator = rest
        .iter()
        .position(|byte| *byte == 0)
        .ok_or(ParseError::UnterminatedString { field, offset })?;
    let text = std::str::from_utf8(&rest[..terminator])
        .map_err(|_| ParseError::InvalidName { field, offset })?;
    Ok((text, offset + terminator + 1))
}

fn align4(offset: usize) -> usize {
    (offset + 3) & !3
}

#[derive(Debug, Clone, Copy)]
struct Header {
    totalsize: usize,
    off_struct: usize,
    off_strings: usize,
    off_rsvmap: usize,
    size_struct: usize,
    size_strings: usize,
}

impl Header {
    fn read(dtb: &[u8]) -> Result<Header, ParseError> {
        if dtb.len() < HEADER_LEN {
            return Err(ParseError::TruncatedHeader { len: dtb.len() });
        }
        let magic = read_u32(dtb, 0, HEADER_LEN, "magic")?;
        if magic != FDT_MAGIC {
            return Err(ParseError::BadMagic { magic });
        }

        let totalsize = read_u32(dtb, 4, HEADER_LEN, "totalsize")? as usize;
        if totalsize < HEADER_LEN || totalsize > dtb.len() {
            return Err(ParseError::BadTotalSize {
                declared: totalsize,
                actual: dtb.len(),
            });
        }

        let version = read_u32(dtb, 20, HEADER_LEN, "version")?;
        if !(MIN_VERSION..=MAX_VERSION).contains(&version) {
            return Err(ParseError::UnsupportedVersion { version });
        }

        let off_struct = read_u32(dtb, 8, HEADER_LEN, "off_dt_struct")? as usize;
        let off_strings = read_u32(dtb, 12, HEADER_LEN, "off_dt_strings")? as usize;
        let off_rsvmap = read_u32(dtb, 16, HEADER_LEN, "off_mem_rsvmap")? as usize;

        // Version 17 added the two size fields. In a version 16 blob they are
        // absent, so the strings block runs to the end of the blob and the
        // structure block is taken to do the same. Parsing stops at FDT_END
        // before that over-wide range can be read as tokens.
        let (size_struct, size_strings) = if version >= 17 {
            let strings = read_u32(dtb, 32, HEADER_LEN, "size_dt_strings")? as usize;
            let structure = read_u32(dtb, 36, HEADER_LEN, "size_dt_struct")? as usize;
            (structure, strings)
        } else {
            (
                totalsize.saturating_sub(off_struct),
                totalsize.saturating_sub(off_strings),
            )
        };

        check_region(totalsize, off_rsvmap, 16, "off_mem_rsvmap")?;
        check_region(totalsize, off_struct, size_struct, "off_dt_struct")?;
        check_region(totalsize, off_strings, size_strings, "off_dt_strings")?;

        // A region that starts inside the header would be read as data, which
        // turns a corrupt offset into a plausible-looking device tree.
        for (field, offset) in [
            ("off_mem_rsvmap", off_rsvmap),
            ("off_dt_struct", off_struct),
            ("off_dt_strings", off_strings),
        ] {
            if offset < HEADER_LEN {
                return Err(ParseError::RegionInsideHeader { field, offset });
            }
        }

        Ok(Header {
            totalsize,
            off_struct,
            off_strings,
            off_rsvmap,
            size_struct,
            size_strings,
        })
    }

    fn struct_range(&self) -> Range<usize> {
        self.off_struct..self.off_struct + self.size_struct
    }
}

fn check_region(
    totalsize: usize,
    offset: usize,
    size: usize,
    field: &'static str,
) -> Result<(), ParseError> {
    match offset.checked_add(size) {
        Some(end) if end <= totalsize => Ok(()),
        _ => Err(ParseError::RegionOutOfBounds {
            field,
            offset,
            size,
            totalsize,
        }),
    }
}

fn parse_reservations(dtb: &[u8], header: &Header) -> Result<Vec<Reservation>, ParseError> {
    let mut reservations = Vec::new();
    let mut offset = header.off_rsvmap;
    loop {
        // Each entry is 16 bytes and the block ends with an all-zero entry. An
        // unterminated block is an error rather than an empty list: reporting
        // "no reservations" when the block was never read would be a lie about
        // memory the kernel must not use.
        if offset.saturating_add(16) > header.totalsize {
            return Err(ParseError::MissingReservationTerminator { offset });
        }
        let address = read_u64(dtb, offset, header.totalsize, "memory reservation address")?;
        let size = read_u64(dtb, offset + 8, header.totalsize, "memory reservation size")?;
        offset += 16;
        if address == 0 && size == 0 {
            return Ok(reservations);
        }
        reservations.push(Reservation { address, size });
    }
}

fn property_name(strings: &[u8], nameoff: usize) -> Result<&str, ParseError> {
    let rest = strings
        .get(nameoff..)
        .ok_or(ParseError::UnknownPropertyName {
            offset: nameoff,
            size: strings.len(),
        })?;
    let terminator =
        rest.iter()
            .position(|byte| *byte == 0)
            .ok_or(ParseError::UnknownPropertyName {
                offset: nameoff,
                size: strings.len(),
            })?;
    std::str::from_utf8(&rest[..terminator]).map_err(|_| ParseError::UnknownPropertyName {
        offset: nameoff,
        size: strings.len(),
    })
}

fn parse_structure(
    dtb: &[u8],
    range: Range<usize>,
    strings: &[u8],
) -> Result<BTreeMap<String, Node>, ParseError> {
    let mut nodes: BTreeMap<String, Node> = BTreeMap::new();
    let mut stack: Vec<String> = Vec::new();
    let mut root_seen = false;
    let mut offset = range.start;

    loop {
        let token_offset = offset;
        let token = read_u32(dtb, offset, range.end, "structure token")?;
        offset += 4;

        match token {
            FDT_BEGIN_NODE => {
                let (name, next) = read_c_string(dtb, offset, range.end, "node name")?;
                offset = align4(next);
                match stack.last() {
                    None => {
                        if root_seen {
                            return Err(ParseError::MultipleRootNodes {
                                offset: token_offset,
                            });
                        }
                        // The root node is "/" whatever its name field says. A
                        // name there is malformed but harmless; keying the root
                        // by it would make two trees look different over a field
                        // the kernel ignores.
                        nodes.insert(String::from("/"), Node::new(String::from("/")));
                        stack.push(String::from("/"));
                        root_seen = true;
                    }
                    Some(parent) => {
                        if stack.len() >= MAX_DEPTH {
                            return Err(ParseError::NestingTooDeep { limit: MAX_DEPTH });
                        }
                        let parent = parent.clone();
                        let path = if parent == "/" {
                            format!("/{name}")
                        } else {
                            format!("{parent}/{name}")
                        };
                        nodes.insert(path.clone(), Node::new(path.clone()));
                        stack.push(path);
                    }
                }
            }
            FDT_END_NODE => {
                if stack.pop().is_none() {
                    return Err(ParseError::StrayEndNode {
                        offset: token_offset,
                    });
                }
            }
            FDT_PROP => {
                let Some(path) = stack.last() else {
                    return Err(ParseError::PropertyOutsideNode {
                        offset: token_offset,
                    });
                };
                let length = read_u32(dtb, offset, range.end, "property length")? as usize;
                offset += 4;
                let nameoff = read_u32(dtb, offset, range.end, "property name offset")? as usize;
                offset += 4;
                let value = slice_within(dtb, offset, length, range.end, "property value")?;
                offset = align4(offset + length);
                let name = property_name(strings, nameoff)?;
                if let Some(node) = nodes.get_mut(path) {
                    node.properties.insert(name.to_string(), value.to_vec());
                }
            }
            FDT_NOP => {}
            FDT_END => {
                if !stack.is_empty() {
                    return Err(ParseError::EndInsideNode {
                        offset: token_offset,
                    });
                }
                if !root_seen {
                    return Err(ParseError::MissingRootNode);
                }
                return Ok(nodes);
            }
            other => {
                return Err(ParseError::UnexpectedToken {
                    token: other,
                    offset: token_offset,
                })
            }
        }
    }
}

/// Parse a flattened device tree blob.
pub fn parse(dtb: &[u8]) -> Result<Tree, ParseError> {
    let header = Header::read(dtb)?;
    let reservations = parse_reservations(dtb, &header)?;
    let strings = slice_within(
        dtb,
        header.off_strings,
        header.size_strings,
        header.totalsize,
        "strings block",
    )?;
    let nodes = parse_structure(dtb, header.struct_range(), strings)?;
    Ok(Tree {
        nodes,
        reservations,
    })
}

/// Which names a report is allowed to talk about.
///
/// An empty keyword list means "no filter" rather than "match nothing": a filter
/// that silently empties the report is the failure mode worth avoiding.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Relevance {
    keywords: Vec<String>,
}

impl Relevance {
    pub fn everything() -> Relevance {
        Relevance::default()
    }

    pub fn power() -> Relevance {
        Relevance::with_keywords(POWER_KEYWORDS.iter().copied())
    }

    /// Build a filter from a list of names, lowercased, deduplicated and with
    /// blanks dropped so `--relevant clock,,pinctrl` behaves.
    pub fn with_keywords<I, S>(keywords: I) -> Relevance
    where
        I: IntoIterator<Item = S>,
        S: AsRef<str>,
    {
        let mut keywords_lower: Vec<String> = Vec::new();
        for keyword in keywords {
            let keyword = keyword.as_ref().trim().to_ascii_lowercase();
            if !keyword.is_empty() && !keywords_lower.contains(&keyword) {
                keywords_lower.push(keyword);
            }
        }
        Relevance {
            keywords: keywords_lower,
        }
    }

    pub fn keywords(&self) -> &[String] {
        &self.keywords
    }

    pub fn is_empty(&self) -> bool {
        self.keywords.is_empty()
    }

    /// A difference is relevant when either the node path or the property name
    /// contains one of the keywords. Matching the whole path is what lets a
    /// change to `reg` inside `/soc/clock-controller@fdd20000` survive the
    /// filter; matching the property name alone would drop it.
    pub fn matches(&self, path: &str, property: Option<&str>) -> bool {
        if self.keywords.is_empty() {
            return true;
        }
        let path_lower = path.to_ascii_lowercase();
        let property_lower = property.map(|name| name.to_ascii_lowercase());
        self.keywords.iter().any(|keyword| {
            path_lower.contains(keyword.as_str())
                || property_lower
                    .as_deref()
                    .is_some_and(|name| name.contains(keyword.as_str()))
        })
    }
}

/// One property that differs between the two trees, with its values. `None` means
/// the property is absent on that side, which is a difference in its own right.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PropertyChange {
    pub path: String,
    pub property: String,
    pub a: Option<Vec<u8>>,
    pub b: Option<Vec<u8>>,
}

impl PropertyChange {
    fn is_presence_only(&self) -> bool {
        self.a.is_none() || self.b.is_none()
    }
}

/// The result of comparing two trees.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Comparison {
    pub only_in_a: Vec<String>,
    pub only_in_b: Vec<String>,
    pub changed: Vec<PropertyChange>,
    /// Nodes present in both trees.
    pub nodes_compared: usize,
    /// Property names present on both sides of a shared node. A property on one
    /// side only is reported as a change but is not counted as compared.
    pub properties_compared: usize,
    /// Differences the relevance filter dropped. Counted so a filtered report
    /// cannot be mistaken for a small diff.
    pub suppressed: usize,
    pub relevance: Relevance,
}

impl Comparison {
    pub fn has_differences(&self) -> bool {
        !self.only_in_a.is_empty() || !self.only_in_b.is_empty() || !self.changed.is_empty()
    }

    /// Render the report body, ending with the summary line. Input paths are the
    /// caller's business, so they are not printed here.
    pub fn render(&self) -> String {
        let mut out = String::new();

        if !self.relevance.is_empty() {
            let _ = writeln!(
                out,
                "filter: {} keywords, {} differing entries not matching",
                self.relevance.keywords().len(),
                self.suppressed
            );
        }

        if self.has_differences() {
            if !self.only_in_a.is_empty() {
                let _ = writeln!(out, "nodes only in A (removed): {}", self.only_in_a.len());
                for path in &self.only_in_a {
                    let _ = writeln!(out, "  {path}");
                }
            }
            if !self.only_in_b.is_empty() {
                let _ = writeln!(out, "nodes only in B (added): {}", self.only_in_b.len());
                for path in &self.only_in_b {
                    let _ = writeln!(out, "  {path}");
                }
            }
            if !self.changed.is_empty() {
                let _ = writeln!(out, "properties differing: {}", self.changed.len());
                for change in &self.changed {
                    let _ = writeln!(out, "  {}: {}", change.path, change.property);
                    let _ = writeln!(out, "    A: {}", render_side(change.a.as_deref()));
                    let _ = writeln!(out, "    B: {}", render_side(change.b.as_deref()));
                    if change.is_presence_only() {
                        let _ = writeln!(out, "    note: property is present on one side only");
                    }
                }
            }
        } else {
            let _ = writeln!(out, "no differences");
        }

        let _ = writeln!(
            out,
            "summary: nodes compared {}, added {} (only in B), removed {} (only in A); properties compared {}, differing {}",
            self.nodes_compared,
            self.only_in_b.len(),
            self.only_in_a.len(),
            self.properties_compared,
            self.changed.len()
        );
        out
    }
}

fn render_side(value: Option<&[u8]>) -> String {
    match value {
        Some(value) => format_value(value),
        None => String::from("(absent)"),
    }
}

/// Compare two parsed trees.
///
/// Nodes are matched by absolute path, so a node that moved is reported as one
/// removal and one addition. That is what the reader wants: moving a regulator
/// node changes which parent supplies its `phandle` references, and pretending it
/// is the same node would hide that.
pub fn compare(a: &Tree, b: &Tree, relevance: &Relevance) -> Comparison {
    let mut comparison = Comparison {
        only_in_a: Vec::new(),
        only_in_b: Vec::new(),
        changed: Vec::new(),
        nodes_compared: 0,
        properties_compared: 0,
        suppressed: 0,
        relevance: relevance.clone(),
    };

    for node_a in a.nodes() {
        let Some(node_b) = b.node(node_a.path()) else {
            if relevance.matches(node_a.path(), None) {
                comparison.only_in_a.push(node_a.path().to_string());
            } else {
                comparison.suppressed += 1;
            }
            continue;
        };

        comparison.nodes_compared += 1;

        for (name, value_a) in node_a.properties() {
            let matched = relevance.matches(node_a.path(), Some(name));
            match node_b.property(name) {
                Some(value_b) => {
                    comparison.properties_compared += 1;
                    if value_a != value_b {
                        if matched {
                            comparison.changed.push(PropertyChange {
                                path: node_a.path().to_string(),
                                property: name.to_string(),
                                a: Some(value_a.to_vec()),
                                b: Some(value_b.to_vec()),
                            });
                        } else {
                            comparison.suppressed += 1;
                        }
                    }
                }
                None => {
                    if matched {
                        comparison.changed.push(PropertyChange {
                            path: node_a.path().to_string(),
                            property: name.to_string(),
                            a: Some(value_a.to_vec()),
                            b: None,
                        });
                    } else {
                        comparison.suppressed += 1;
                    }
                }
            }
        }

        for (name, value_b) in node_b.properties() {
            if node_a.property(name).is_some() {
                continue;
            }
            if relevance.matches(node_b.path(), Some(name)) {
                comparison.changed.push(PropertyChange {
                    path: node_b.path().to_string(),
                    property: name.to_string(),
                    a: None,
                    b: Some(value_b.to_vec()),
                });
            } else {
                comparison.suppressed += 1;
            }
        }
    }

    for node_b in b.nodes() {
        if a.node(node_b.path()).is_some() {
            continue;
        }
        if relevance.matches(node_b.path(), None) {
            comparison.only_in_b.push(node_b.path().to_string());
        } else {
            comparison.suppressed += 1;
        }
    }

    // Node iteration is already sorted, but a shared node's added properties are
    // appended after its removed ones. Sorting here makes the report independent
    // of which side a change came from, which matters when two runs are diffed.
    comparison.changed.sort_by(|left, right| {
        (left.path.as_str(), left.property.as_str())
            .cmp(&(right.path.as_str(), right.property.as_str()))
    });

    comparison
}

/// Render a property value so that a change is readable and unambiguous.
///
/// Text values are printed as quoted strings. Values of eight bytes or less that
/// happen to be printable are printed both ways, because a four-byte cell can be
/// printable — `0x31323334` is `"1234"` — and showing only the text would hide
/// which cell changed. Longer printable values are printed as text alone: a hex
/// dump of a 120-byte kernel command line would bury the text that matters.
///
/// Binary values are printed as hex, with the big-endian number beside four- and
/// eight-byte values, because that is how `regulator-min-microvolt`,
/// `clock-frequency` and phandles are stored and a hex dump of those is not
/// something a human should have to decode during a boot failure.
pub fn format_value(value: &[u8]) -> String {
    if value.is_empty() {
        return String::from("(empty)");
    }
    if let Some(text) = as_text(value) {
        if value.len() <= 2 * 4 {
            return format!("{text} (hex {})", hex_bytes(value));
        }
        return text;
    }
    let mut out = hex_bytes(value);
    match value.len() {
        4 => {
            if let Ok(word) = <[u8; 4]>::try_from(value) {
                let _ = write!(out, " ({})", u32::from_be_bytes(word));
            }
        }
        8 => {
            if let Ok(word) = <[u8; 8]>::try_from(value) {
                let _ = write!(out, " ({})", u64::from_be_bytes(word));
            }
        }
        _ => {}
    }
    out
}

fn hex_bytes(value: &[u8]) -> String {
    let mut out = String::with_capacity(value.len() * 3);
    for (index, byte) in value.iter().enumerate() {
        if index > 0 {
            out.push(' ');
        }
        let _ = write!(out, "{byte:02x}");
    }
    out
}

/// A device-tree string property is printable text separated by NULs, usually
/// with a trailing one. Anything else is binary, including a value that is only
/// NULs, and is left to the hex path.
fn as_text(value: &[u8]) -> Option<String> {
    let body = match value.split_last() {
        Some((0, rest)) => rest,
        _ => value,
    };
    if body.is_empty()
        || !body
            .iter()
            .all(|byte| (0x20..=0x7e).contains(byte) || *byte == 0)
    {
        return None;
    }
    let parts: Vec<String> = body
        .split(|byte| *byte == 0)
        .filter(|part| !part.is_empty())
        .map(|part| format!("\"{}\"", String::from_utf8_lossy(part)))
        .collect();
    if parts.is_empty() {
        return None;
    }
    Some(parts.join(" "))
}

/// One invocation of the command line, already validated.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Options {
    pub a: PathBuf,
    pub b: PathBuf,
    pub relevance: Relevance,
}

/// What the arguments asked for.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Invocation {
    Help,
    Compare(Options),
}

pub const USAGE: &str = "usage: dt-compare A.dtb B.dtb [--only-power] [--relevant NAME[,NAME...]]";

/// Parse the command line. Two positional blobs are required, flags may appear
/// anywhere, and `--only-power` and `--relevant` are mutually exclusive so the
/// effective filter is never ambiguous.
pub fn parse_args<I: Iterator<Item = String>>(mut args: I) -> Result<Invocation, String> {
    let mut paths: Vec<PathBuf> = Vec::new();
    let mut relevance = Relevance::everything();
    let mut filter_chosen = false;

    while let Some(arg) = args.next() {
        match arg.as_str() {
            "-h" | "--help" => return Ok(Invocation::Help),
            "--only-power" | "--relevant" => {
                if filter_chosen {
                    return Err(String::from(
                        "only one of --only-power and --relevant may be given",
                    ));
                }
                relevance = if arg == "--only-power" {
                    Relevance::power()
                } else {
                    let list = args
                        .next()
                        .ok_or("--relevant needs a name or comma-separated list")?;
                    let from_list = Relevance::with_keywords(list.split(','));
                    // An empty list would report no differences at all, which
                    // reads exactly like two identical trees.
                    if from_list.is_empty() {
                        return Err(String::from("--relevant needs at least one name"));
                    }
                    from_list
                };
                filter_chosen = true;
            }
            other => {
                if other.starts_with('-') {
                    return Err(format!("unexpected argument {other:?}"));
                }
                paths.push(PathBuf::from(other));
            }
        }
    }

    match paths.len() {
        2 => {
            let b = paths.pop().ok_or("second blob is missing")?;
            let a = paths.pop().ok_or("first blob is missing")?;
            Ok(Invocation::Compare(Options { a, b, relevance }))
        }
        0 | 1 => Err(String::from("two blobs are required")),
        _ => Err(String::from("more than two blobs given")),
    }
}

#[cfg(test)]
mod tests;
