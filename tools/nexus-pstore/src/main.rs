//! Classify a pstore capture from the X88 Pro 20 diagnostic boot.
//!
//! After a RAM-boot attempt the only evidence may be `/sys/fs/pstore/`,
//! read after the board returns to Android. Deciding what happened from that
//! by eye is the step that has gone wrong before: a marker seen is not the same
//! as a sequence completed, and an empty file is not evidence of anything.
//!
//! This tool encodes the marker contract from
//! `docs/recovery/BOOT_LOG_CAPTURE.md` and reports one verdict:
//!
//! | Verdict | Meaning |
//! |---|---|
//! | `DIAGNOSTIC_RAN` | our kernel banner and the PID 1 line are both present |
//! | `STOCK_RAN` | a stock 4.19 banner is present and no diagnostic marker is |
//! | `UNDETERMINED` | neither: an empty or truncated capture is not evidence |
//!
//! Detail lines then report the parts an operator needs: whether init reached
//! idle, which embedded tree the loader passed, whether a panic was recorded and
//! whether the pmsg marker survived. Nothing here proves the loader honoured an
//! address.
//!
//! Usage: `nexus-pstore --console PATH [--pmsg PATH] [--json]`
//!
//! Exit: 0 diagnostic ran, 1 stock ran, 2 usage or read error, 3 undetermined.

use std::fmt;
use std::fs;
use std::path::PathBuf;
use std::process::ExitCode;

const DIAG_RELEASE: &str = "Linux version 6.1.172-nexus-diagnostic";
const STOCK_RELEASE: &str = "Linux version 4.19.172";
const INIT_PID1: &str = "NEXUS_DIAG: PID=1 machine=";
const INIT_IDLE: &str = "NEXUS_DIAG: IDLE";
const EARLY: &str = "NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC";
const PROOF_BEGIN: &str = "NEXUS_DIAG_PROOF_BEGIN";
const PROOF_END: &str = "NEXUS_DIAG_PROOF_END";
const TRIGGERING: &str = "NEXUS_DIAG_TRIGGERING_PANIC";
const TREE_PREFIX: &str = "NEXUS_DIAG_TREE present=";
const PMSG_MARKER: &str = "NEXUS_DIAG_PMSG_MARKER_6_1";
const KERNEL_PANIC: &str = "Kernel panic";

#[derive(Debug, PartialEq, Eq)]
pub enum Verdict {
    DiagnosticRan,
    StockRan,
    Undetermined,
}

impl Verdict {
    fn name(&self) -> &'static str {
        match self {
            Verdict::DiagnosticRan => "DIAGNOSTIC_RAN",
            Verdict::StockRan => "STOCK_RAN",
            Verdict::Undetermined => "UNDETERMINED",
        }
    }

    fn code(&self) -> u8 {
        match self {
            Verdict::DiagnosticRan => 0,
            Verdict::StockRan => 1,
            Verdict::Undetermined => 3,
        }
    }
}

/// The `present=` value of `NEXUS_DIAG_TREE`, if the log carries one.
#[derive(Debug, PartialEq, Eq)]
pub enum Tree {
    Head,
    Second,
    Absent,
    Unreadable,
    Other(String),
}

impl Tree {
    fn parse(console: &str) -> Option<Tree> {
        let at = console.find(TREE_PREFIX)?;
        let rest = &console[at + TREE_PREFIX.len()..];
        let value: String = rest
            .chars()
            .take_while(|c| c.is_ascii_alphanumeric() || *c == '-')
            .collect();
        Some(match value.as_str() {
            "head" => Tree::Head,
            "second" => Tree::Second,
            "absent" => Tree::Absent,
            "unreadable" => Tree::Unreadable,
            "" => Tree::Other("<empty>".into()),
            other => Tree::Other(other.to_string()),
        })
    }
}

impl fmt::Display for Tree {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Tree::Head => write!(out, "head"),
            Tree::Second => write!(out, "second"),
            Tree::Absent => write!(out, "absent"),
            Tree::Unreadable => write!(out, "unreadable"),
            Tree::Other(value) => write!(out, "{value}"),
        }
    }
}

#[derive(Debug)]
pub struct Report {
    pub verdict: Verdict,
    pub diagnostic_banner: bool,
    pub stock_banner: bool,
    pub init_pid1: bool,
    pub init_idle: bool,
    pub early_marker: bool,
    pub proof_block: bool,
    pub tree: Option<Tree>,
    pub panic: bool,
    pub panic_announced: bool,
    pub pmsg_marker: bool,
    pub console_bytes: usize,
    pub pmsg_bytes: usize,
}

impl Report {
    /// Classify one capture. `pmsg` is the optional pmsg channel content.
    pub fn classify(console: &[u8], pmsg: Option<&[u8]>) -> Report {
        let text = String::from_utf8_lossy(console);
        let pmsg_text = pmsg.map(|bytes| String::from_utf8_lossy(bytes).into_owned());
        let diagnostic_banner = text.contains(DIAG_RELEASE);
        let stock_banner = text.contains(STOCK_RELEASE);
        let init_pid1 = text.contains(INIT_PID1);
        // A diagnostic run requires the banner and the PID 1 line. The banner
        // alone says the tree was built; only the PID 1 line says this init ran.
        let verdict = if diagnostic_banner && init_pid1 {
            Verdict::DiagnosticRan
        } else if stock_banner && !text.contains("NEXUS_DIAG") {
            Verdict::StockRan
        } else {
            Verdict::Undetermined
        };
        let pmsg_marker = pmsg_text
            .as_deref()
            .map(|p| p.contains(PMSG_MARKER))
            .unwrap_or(false);
        Report {
            verdict,
            diagnostic_banner,
            stock_banner,
            init_pid1,
            init_idle: text.contains(INIT_IDLE),
            early_marker: text.contains(EARLY),
            proof_block: text.contains(PROOF_BEGIN) && text.contains(PROOF_END),
            tree: Tree::parse(&text),
            panic: text.contains(KERNEL_PANIC),
            panic_announced: text.contains(TRIGGERING),
            pmsg_marker,
            console_bytes: console.len(),
            pmsg_bytes: pmsg.map(|p| p.len()).unwrap_or(0),
        }
    }

    fn detail(&self) -> Vec<String> {
        let yes = |v: bool| if v { "yes" } else { "no" };
        vec![
            format!("console bytes: {}", self.console_bytes),
            format!("pmsg bytes: {}", self.pmsg_bytes),
            format!("diagnostic banner: {}", yes(self.diagnostic_banner)),
            format!("stock banner: {}", yes(self.stock_banner)),
            format!("init PID 1 line: {}", yes(self.init_pid1)),
            format!("init idle: {}", yes(self.init_idle)),
            format!("early marker: {}", yes(self.early_marker)),
            format!("proof block complete: {}", yes(self.proof_block)),
            format!(
                "tree: {}",
                self.tree
                    .as_ref()
                    .map(|t| t.to_string())
                    .unwrap_or_else(|| "not logged".into())
            ),
            format!(
                "panic: {}{}",
                yes(self.panic),
                if self.panic && self.panic_announced {
                    " (announced by the init: expected)"
                } else if self.panic {
                    " (not announced: unexpected)"
                } else {
                    ""
                }
            ),
            format!("pmsg marker: {}", yes(self.pmsg_marker)),
        ]
    }

    fn json(&self) -> String {
        let tree = match &self.tree {
            Some(value) => format!("\"{value}\""),
            None => "null".to_string(),
        };
        format!(
            "{{\"verdict\":\"{}\",\"console_bytes\":{},\"pmsg_bytes\":{},\"diagnostic_banner\":{},\
             \"stock_banner\":{},\"init_pid1\":{},\"init_idle\":{},\"early_marker\":{},\
             \"proof_block_complete\":{},\"tree\":{},\"panic\":{},\"panic_announced\":{},\
             \"pmsg_marker\":{}}}",
            self.verdict.name(),
            self.console_bytes,
            self.pmsg_bytes,
            self.diagnostic_banner,
            self.stock_banner,
            self.init_pid1,
            self.init_idle,
            self.early_marker,
            self.proof_block,
            tree,
            self.panic,
            self.panic_announced,
            self.pmsg_marker
        )
    }
}

struct Args {
    console: PathBuf,
    pmsg: Option<PathBuf>,
    json: bool,
}

fn parse_args<I: Iterator<Item = String>>(mut args: I) -> Result<Args, String> {
    let mut console = None;
    let mut pmsg = None;
    let mut json = false;
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--console" => {
                console = Some(PathBuf::from(args.next().ok_or("--console needs a path")?));
            }
            "--pmsg" => {
                pmsg = Some(PathBuf::from(args.next().ok_or("--pmsg needs a path")?));
            }
            "--json" => json = true,
            other => return Err(format!("unexpected argument {other:?}")),
        }
    }
    Ok(Args {
        console: console.ok_or("--console PATH is required")?,
        pmsg,
        json,
    })
}

fn main() -> ExitCode {
    let args = match parse_args(std::env::args().skip(1)) {
        Ok(args) => args,
        Err(message) => {
            eprintln!("nexus-pstore: {message}");
            eprintln!("usage: nexus-pstore --console PATH [--pmsg PATH] [--json]");
            return ExitCode::from(2);
        }
    };
    // A missing console file is an error, not an undetermined result: the
    // caller asked about a capture that is not there.
    let console = match fs::read(&args.console) {
        Ok(bytes) => bytes,
        Err(error) => {
            eprintln!("nexus-pstore: {}: {error}", args.console.display());
            return ExitCode::from(2);
        }
    };
    let pmsg = match &args.pmsg {
        Some(path) => match fs::read(path) {
            Ok(bytes) => Some(bytes),
            Err(error) => {
                eprintln!("nexus-pstore: {}: {error}", path.display());
                return ExitCode::from(2);
            }
        },
        None => None,
    };
    let report = Report::classify(&console, pmsg.as_deref());
    if args.json {
        println!("{}", report.json());
    } else {
        for line in report.detail() {
            println!("{line}");
        }
        println!("VERDICT: {}", report.verdict.name());
    }
    ExitCode::from(report.verdict.code())
}

#[cfg(test)]
mod tests;
