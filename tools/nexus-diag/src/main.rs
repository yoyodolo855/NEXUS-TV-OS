//! Command-line wrapper: gather the report from a filesystem root and print it.
//!
//! Usage: `nexus-diag [--root PATH]`
//!
//! `--root` exists so the whole tool can be run against a captured tree or a
//! fixture on a build host, which is how it is tested without a device. On the
//! unit, the default `/` is what you want.

use std::process::ExitCode;

use nexus_diag::gather_from;

fn main() -> ExitCode {
    let mut root = String::from("/");
    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--root" => match args.next() {
                Some(path) => root = path,
                None => {
                    eprintln!("nexus-diag: --root needs a path");
                    return ExitCode::from(2);
                }
            },
            "-h" | "--help" => {
                println!("usage: nexus-diag [--root PATH]");
                return ExitCode::SUCCESS;
            }
            other => {
                eprintln!("nexus-diag: unexpected argument {other:?}");
                eprintln!("usage: nexus-diag [--root PATH]");
                return ExitCode::from(2);
            }
        }
    }

    // A missing root is a usage error, not an empty report: silently printing
    // "unknown" for every field would look like a run against a real system.
    if !std::path::Path::new(&root).is_dir() {
        eprintln!("nexus-diag: not a directory: {root}");
        return ExitCode::from(2);
    }

    print!("{}", gather_from(&root).render());
    ExitCode::SUCCESS
}
