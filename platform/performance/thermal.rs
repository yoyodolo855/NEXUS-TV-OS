// SPDX-License-Identifier: Apache-2.0
//! X88 observation adapter for one Linux thermal_zone/temp read in millidegrees C.

/// Bound the input to the RK356x sensor range. Accept a single trailing LF.
/// Missing or implausible values must remain unknown in reports.
pub fn millidegrees(raw: &[u8]) -> Option<i32> {
    if raw.len() > 8 {
        return None;
    }
    let value = raw.strip_suffix(b"\n").unwrap_or(raw);
    let (sign, digits) = match value.strip_prefix(b"-") {
        Some(rest) => (-1, rest),
        None => (1, value),
    };
    if digits.is_empty() || digits.len() > 6 || !digits.iter().all(u8::is_ascii_digit) {
        return None;
    }
    let temp = sign * digits.iter().fold(0, |n, b| n * 10 + i32::from(b - b'0'));
    (-40000..=125000).contains(&temp).then_some(temp)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn accepts_stock_readings_and_bounds() {
        for (raw, expected) in [
            ("-40000\n", -40000),
            ("0\n", 0),
            ("54375\n", 54375),
            ("55000\n", 55000),
            ("55555\n", 55555),
            ("57777\n", 57777),
            ("125000\n", 125000),
        ] {
            assert_eq!(millidegrees(raw.as_bytes()), Some(expected));
        }
        assert_eq!(millidegrees(b"57777"), Some(57777));
    }

    #[test]
    fn rejects_invalid_samples() {
        for value in [
            b"".as_slice(),
            b"-",
            b"\n",
            b"125001",
            b"-40001",
            b"57.777",
            b"0\n0",
            b"0\n\n",
            b"+1",
            b"\xff",
            b"9999999999999999",
        ] {
            assert_eq!(millidegrees(value), None);
        }
    }
}
