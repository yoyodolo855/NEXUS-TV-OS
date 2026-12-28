//! Validate an immutable release manifest before it reaches a signing boundary.
//!
//! Manifest format: one record per line, separated by tabs:
//! `relative/path<TAB>decimal_size<TAB>lowercase_sha256`.
//! Blank lines and lines beginning with `#` are ignored.
//!
//! This tool deliberately does not sign, publish, follow symlinks, or accept
//! absolute paths. It uses only the Rust standard library and implements SHA-256
//! locally so the guard has no runtime package dependency.

use std::collections::HashSet;
use std::env;
use std::fmt;
use std::fs::{self, File};
use std::io::{self, Read};
use std::path::{Component, Path, PathBuf};

#[cfg(test)]
const HEX: &[u8; 16] = b"0123456789abcdef";

#[derive(Debug)]
enum Error {
    Usage,
    Manifest(String),
    Artifact(String),
    Io(io::Error),
}

impl fmt::Display for Error {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Usage => write!(out, "usage: nexus-artifact-guard ROOT MANIFEST"),
            Self::Manifest(message) | Self::Artifact(message) => write!(out, "{message}"),
            Self::Io(error) => write!(out, "I/O error: {error}"),
        }
    }
}

impl From<io::Error> for Error {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}

#[derive(Debug)]
struct Record {
    relative: PathBuf,
    size: u64,
    digest: [u8; 32],
}

fn main() {
    let result = env::args_os().collect::<Vec<_>>();
    let result = if result.len() == 3 {
        validate(Path::new(&result[1]), Path::new(&result[2]))
    } else {
        Err(Error::Usage)
    };
    match result {
        Ok(count) => {
            println!("{{\"status\":\"PASS\",\"artifacts\":{count}}}");
        }
        Err(error) => {
            eprintln!("NEXUS_ARTIFACT_GUARD: FAIL: {error}");
            std::process::exit(1);
        }
    }
}

fn validate(root: &Path, manifest: &Path) -> Result<usize, Error> {
    if !fs::symlink_metadata(root)?.is_dir()
        || manifest.parent() != Some(root)
        || !fs::symlink_metadata(manifest)?.is_file()
    {
        return Err(Error::Manifest(
            "expected a directory and regular manifest directly inside it".into(),
        ));
    }
    if fs::metadata(manifest)?.len() > 1024 * 1024 {
        return Err(Error::Manifest("manifest exceeds 1 MiB".into()));
    }
    let text = fs::read_to_string(manifest)
        .map_err(|error| Error::Manifest(format!("cannot read manifest: {error}")))?;
    let mut records = Vec::new();
    let mut seen = HashSet::new();
    for (line_number, line) in text.lines().enumerate() {
        let line_number = line_number + 1;
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let fields = line.splitn(4, '\t').collect::<Vec<_>>();
        if fields.len() != 3 || !fields[1].bytes().all(|b| b.is_ascii_digit()) {
            return Err(Error::Manifest(format!(
                "line {line_number}: expected path, size and SHA-256"
            )));
        }
        let relative = safe_relative(fields[0])
            .map_err(|message| Error::Manifest(format!("line {line_number}: {message}")))?;
        let size = fields[1]
            .parse::<u64>()
            .map_err(|_| Error::Manifest(format!("line {line_number}: invalid size")))?;
        let digest = parse_digest(fields[2])
            .map_err(|message| Error::Manifest(format!("line {line_number}: {message}")))?;
        if !seen.insert(fields[0]) {
            return Err(Error::Manifest(format!(
                "line {line_number}: duplicate path"
            )));
        }
        records.push(Record {
            relative,
            size,
            digest,
        });
    }
    if records.is_empty() {
        return Err(Error::Manifest("manifest is empty".into()));
    }

    for record in &records {
        let mut path = root.to_path_buf();
        for part in record.relative.iter() {
            path.push(part);
            if fs::symlink_metadata(&path)?.is_symlink() {
                return Err(Error::Artifact("symlink in artifact path".into()));
            }
        }
        let metadata = fs::symlink_metadata(&path).map_err(|error| {
            Error::Artifact(format!(
                "{}: cannot inspect: {error}",
                record.relative.display()
            ))
        })?;
        if !metadata.file_type().is_file() {
            return Err(Error::Artifact(format!(
                "{}: not a regular file",
                record.relative.display()
            )));
        }
        if metadata.len() != record.size {
            return Err(Error::Artifact(format!(
                "{}: size mismatch",
                record.relative.display()
            )));
        }
        reject_private_material(&path, record)?;
        let actual = sha256_file(&path)?;
        if actual != record.digest {
            return Err(Error::Artifact(format!(
                "{}: SHA-256 mismatch",
                record.relative.display()
            )));
        }
    }
    Ok(records.len())
}

fn safe_relative(value: &str) -> Result<PathBuf, String> {
    if value.trim() != value
        || value.contains('\\')
        || value.chars().any(char::is_control)
        || value.split('/').any(|part| matches!(part, "" | "." | ".."))
    {
        return Err("invalid path component".into());
    }
    let path = Path::new(value);
    if path.is_absolute() || value.contains('\0') {
        return Err("absolute or NUL-containing path".into());
    }
    for component in path.components() {
        if matches!(
            component,
            Component::ParentDir | Component::RootDir | Component::Prefix(_)
        ) {
            return Err("path traversal is forbidden".into());
        }
    }
    Ok(path.to_path_buf())
}

fn reject_private_material(path: &Path, record: &Record) -> Result<(), Error> {
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .unwrap_or_default()
        .to_ascii_lowercase();
    let private_extension = [".pk8", ".p12", ".jks", ".pfx", ".keystore"]
        .iter()
        .any(|suffix| name.ends_with(suffix))
        || (name.ends_with(".pem") && !name.ends_with(".pub.pem") && !name.ends_with(".x509.pem"));
    let private_name = name.contains("private")
        || name.contains("signing_key")
        || name.ends_with(".key.pem")
        || name.ends_with(".key");
    if private_extension || private_name {
        return Err(Error::Artifact(format!(
            "{}: private signing material is forbidden",
            record.relative.display()
        )));
    }
    Ok(())
}

fn parse_digest(value: &str) -> Result<[u8; 32], String> {
    if value.len() != 64 || !value.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("SHA-256 must be 64 hexadecimal characters".into());
    }
    let mut result = [0u8; 32];
    for (index, slot) in result.iter_mut().enumerate() {
        *slot = (hex(value.as_bytes()[index * 2])? << 4) | hex(value.as_bytes()[index * 2 + 1])?;
    }
    Ok(result)
}

fn hex(byte: u8) -> Result<u8, String> {
    match byte {
        b'0'..=b'9' => Ok(byte - b'0'),
        b'a'..=b'f' => Ok(byte - b'a' + 10),
        b'A'..=b'F' => Ok(byte - b'A' + 10),
        _ => Err("invalid hexadecimal digit".into()),
    }
}

fn sha256_file(path: &Path) -> Result<[u8; 32], Error> {
    let mut file = File::open(path)?;
    let mut state = Sha256::new();
    let mut buffer = vec![0u8; 64 * 1024];
    loop {
        let count = file.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        state.update(&buffer[..count]);
    }
    Ok(state.finish())
}

struct Sha256 {
    state: [u32; 8],
    length: u64,
    buffer: Vec<u8>,
}

impl Sha256 {
    fn new() -> Self {
        Self {
            state: [
                0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
                0x5be0cd19,
            ],
            length: 0,
            buffer: Vec::with_capacity(64),
        }
    }
    fn update(&mut self, input: &[u8]) {
        self.length += input.len() as u64;
        self.buffer.extend_from_slice(input);
        let mut buffer = std::mem::take(&mut self.buffer);
        let mut blocks = buffer.chunks_exact(64);
        for block in &mut blocks {
            self.compress(block);
        }
        let remaining = blocks.remainder().len();
        let consumed = buffer.len() - remaining;
        buffer.copy_within(consumed.., 0);
        buffer.truncate(remaining);
        self.buffer = buffer;
    }
    fn finish(mut self) -> [u8; 32] {
        let bits = self.length * 8;
        self.buffer.push(0x80);
        while self.buffer.len() % 64 != 56 {
            self.buffer.push(0);
        }
        self.buffer.extend_from_slice(&bits.to_be_bytes());
        while !self.buffer.is_empty() {
            let block = self.buffer[..64].to_vec();
            self.compress(&block);
            self.buffer.drain(..64);
        }
        let mut output = [0u8; 32];
        for (index, word) in self.state.iter().enumerate() {
            output[index * 4..index * 4 + 4].copy_from_slice(&word.to_be_bytes());
        }
        output
    }
    fn compress(&mut self, block: &[u8]) {
        const K: [u32; 64] = [
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4,
            0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe,
            0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f,
            0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
            0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
            0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
            0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116,
            0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
            0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
            0xc67178f2,
        ];
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes(block[i * 4..i * 4 + 4].try_into().expect("fixed block"));
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }
        let mut a = self.state[0];
        let mut b = self.state[1];
        let mut c = self.state[2];
        let mut d = self.state[3];
        let mut e = self.state[4];
        let mut f = self.state[5];
        let mut g = self.state[6];
        let mut h = self.state[7];
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let t1 = h
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K[i])
                .wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0.wrapping_add(maj);
            h = g;
            g = f;
            f = e;
            e = d.wrapping_add(t1);
            d = c;
            c = b;
            b = a;
            a = t1.wrapping_add(t2);
        }
        self.state[0] = self.state[0].wrapping_add(a);
        self.state[1] = self.state[1].wrapping_add(b);
        self.state[2] = self.state[2].wrapping_add(c);
        self.state[3] = self.state[3].wrapping_add(d);
        self.state[4] = self.state[4].wrapping_add(e);
        self.state[5] = self.state[5].wrapping_add(f);
        self.state[6] = self.state[6].wrapping_add(g);
        self.state[7] = self.state[7].wrapping_add(h);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sha_empty() {
        assert_eq!(
            to_hex(Sha256::new().finish()),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
    }
    #[test]
    fn sha_known() {
        let mut hash = Sha256::new();
        hash.update(b"abc");
        assert_eq!(
            to_hex(hash.finish()),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }
    #[test]
    fn paths_fail_closed() {
        assert!(safe_relative("../boot.img").is_err());
        assert!(safe_relative("/boot.img").is_err());
        assert!(safe_relative("boot.img").is_ok());
    }
    fn to_hex(value: [u8; 32]) -> String {
        value
            .iter()
            .flat_map(|byte| {
                [
                    HEX[(byte >> 4) as usize] as char,
                    HEX[(byte & 15) as usize] as char,
                ]
            })
            .collect()
    }
}
