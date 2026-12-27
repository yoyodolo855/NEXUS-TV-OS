//! Command-line wrapper around the pstore classifier.
//!
//! All classification lives in the library so an Android service can link it
//! instead of spawning a process. This file reads the files and maps the verdict
//! to an exit status.

use std::fs;
use std::process::ExitCode;

use nexus_pstore::{parse_args, Report};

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
