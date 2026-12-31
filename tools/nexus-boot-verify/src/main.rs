//! Command-line wrapper: read one image, print one line per check.
//!
//! The exit status is half the interface. It is 0 when every check passed (warns
//! included, because they do not describe a defect), 1 when any check failed, and
//! 2 when the file could not be read or is too short to hold a header. A file
//! that cannot be read must never look like a verified image: this gates a write
//! to a partition that a wrong verdict would brick.

use std::fs;
use std::process::ExitCode;

use nexus_boot_verify::{parse_args, verify, Invocation, USAGE};

fn main() -> ExitCode {
    let options = match parse_args(std::env::args().skip(1)) {
        Ok(Invocation::Help) => {
            println!("{USAGE}");
            return ExitCode::SUCCESS;
        }
        Ok(Invocation::Verify(options)) => options,
        Err(message) => {
            eprintln!("nexus-boot-verify: {message}");
            eprintln!("{USAGE}");
            return ExitCode::from(2);
        }
    };

    let image = match fs::read(&options.image) {
        Ok(image) => image,
        Err(error) => {
            eprintln!("nexus-boot-verify: {}: {error}", options.image.display());
            return ExitCode::from(2);
        }
    };

    match verify(&image, options.partition_size) {
        Ok(report) => {
            println!("image: {} ({} bytes)", options.image.display(), image.len());
            print!("{}", report.render(options.verbose));
            ExitCode::from(report.exit_code())
        }
        Err(error) => {
            eprintln!("nexus-boot-verify: {}: {error}", options.image.display());
            ExitCode::from(2)
        }
    }
}
