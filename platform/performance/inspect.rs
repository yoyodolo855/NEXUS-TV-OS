// SPDX-License-Identifier: Apache-2.0
//! Host-only: inspect raw EDID on stdin without printing sink identifiers.
use nexus_performance::display::inspect;
use std::io::{self, Read};

fn main() -> io::Result<()> {
    let mut bytes = Vec::new();
    io::stdin().take(32769).read_to_end(&mut bytes)?;
    let modes = inspect(&bytes).ok_or(io::ErrorKind::InvalidData)?;
    println!("{modes:?}");
    Ok(())
}
