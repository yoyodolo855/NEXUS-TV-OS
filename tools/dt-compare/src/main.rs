//! Command-line wrapper: parse two blobs and print the differences.
//!
//! The exit status is half the interface. It is 0 when the trees match, 1 when
//! they differ, and 2 for a usage or parse error, so a script can gate a kernel
//! experiment on "did the device tree change" without reading the text. A parse
//! error is not "no differences": reporting 0 for a blob that could not be read
//! would let a broken file pass as evidence.

use std::fs;
use std::path::Path;
use std::process::ExitCode;

use dt_compare::{compare, parse, parse_args, Invocation, Tree, USAGE};

fn main() -> ExitCode {
    let options = match parse_args(std::env::args().skip(1)) {
        Ok(Invocation::Help) => {
            println!("{USAGE}");
            return ExitCode::SUCCESS;
        }
        Ok(Invocation::Compare(options)) => options,
        Err(message) => {
            eprintln!("dt-compare: {message}");
            eprintln!("{USAGE}");
            return ExitCode::from(2);
        }
    };

    let tree_a = match load(&options.a) {
        Ok(tree) => tree,
        Err(message) => {
            eprintln!("dt-compare: {message}");
            return ExitCode::from(2);
        }
    };
    let tree_b = match load(&options.b) {
        Ok(tree) => tree,
        Err(message) => {
            eprintln!("dt-compare: {message}");
            return ExitCode::from(2);
        }
    };

    println!(
        "A: {} ({} nodes, {} properties)",
        options.a.display(),
        tree_a.node_count(),
        tree_a.property_count()
    );
    println!(
        "B: {} ({} nodes, {} properties)",
        options.b.display(),
        tree_b.node_count(),
        tree_b.property_count()
    );

    let comparison = compare(&tree_a, &tree_b, &options.relevance);
    print!("{}", comparison.render());

    if comparison.has_differences() {
        ExitCode::from(1)
    } else {
        ExitCode::SUCCESS
    }
}

fn load(path: &Path) -> Result<Tree, String> {
    let bytes = fs::read(path).map_err(|error| format!("{}: {error}", path.display()))?;
    parse(&bytes).map_err(|error| format!("{}: {error}", path.display()))
}
