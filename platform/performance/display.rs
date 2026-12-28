// SPDX-License-Identifier: Apache-2.0
//! Limited CTA video data block observations. Missing declarations are unknown.

#[derive(Debug, Default, PartialEq, Eq)]
pub struct Modes {
    pub regular_1080p60: bool,
    pub regular_2160p30: bool,
    pub regular_2160p60: bool,
    pub y420_2160p60: bool,
}

// Short video descriptors that declare ordinary (non-YCbCr 4:2:0) modes.
// CTA-861 VIC values; see the pinned kernel `drm_edid.c` edid_cea_modes.
const VIC_1080P60: [u8; 2] = [16, 63];
const VIC_2160P30: u8 = 95;
const VIC_2160P60: u8 = 97;
const Y420_EXT_TAG: u8 = 14;
const NATIVE_BIT: u8 = 0x80;

/// Declared VIC after masking the "native" flag from a short video descriptor.
/// Only VIC 1..=127 share the top byte with the native flag; 128..=192 are
/// extensions whose high bit is part of the code, so they are not masked.
fn vic(byte: u8) -> u8 {
    if byte >= NATIVE_BIT {
        byte
    } else {
        byte & !NATIVE_BIT
    }
}

/// Check EDID integrity, then inspect ordinary and Y420-only CTA video blocks.
/// Does not select a mode, infer link bandwidth, or parse detailed timings.
pub fn inspect(edid: &[u8]) -> Option<Modes> {
    if edid.len() < 128
        || edid[..8] != [0, 255, 255, 255, 255, 255, 255, 0]
        || edid.len() != (usize::from(edid[126]) + 1) * 128
    {
        return None;
    }
    let mut modes = Modes::default();
    for (index, block) in edid.chunks(128).enumerate() {
        if block.iter().copied().fold(0u8, u8::wrapping_add) != 0 {
            return None;
        }
        if index == 0 || block[0] != 2 || block[1] < 3 || block[2] == 0 {
            continue;
        }
        let end = usize::from(block[2]);
        let mut data = block[..127].get(4..end)?;
        while let Some((&header, rest)) = data.split_first() {
            let len = usize::from(header & 31);
            let payload = rest.get(..len)?;
            match header >> 5 {
                2 => {
                    for &byte in payload {
                        let code = vic(byte);
                        modes.regular_1080p60 |= VIC_1080P60.contains(&code);
                        modes.regular_2160p30 |= code == VIC_2160P30;
                        modes.regular_2160p60 |= code == VIC_2160P60;
                    }
                }
                7 if payload.first() == Some(&Y420_EXT_TAG) => {
                    modes.y420_2160p60 |= payload[1..].iter().any(|&b| vic(b) == VIC_2160P60);
                }
                _ => {}
            }
            data = &rest[len..];
        }
    }
    Some(modes)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture(data: &[u8]) -> [u8; 256] {
        let mut bytes = [0u8; 256];
        bytes[..8].copy_from_slice(&[0, 255, 255, 255, 255, 255, 255, 0]);
        bytes[126] = 1;
        bytes[128..131].copy_from_slice(&[2, 3, 4 + data.len() as u8]);
        bytes[132..132 + data.len()].copy_from_slice(data);
        for block in bytes.chunks_mut(128) {
            block[127] = block.iter().copied().fold(0u8, u8::wrapping_sub);
        }
        bytes
    }

    #[test]
    fn distinguishes_y420_and_regular_modes() {
        let bytes = fixture(&[0x42, 95, 144, 0xe3, 14, 96, 97]);
        let modes = inspect(&bytes).expect("valid blocks");
        // 95 -> 2160p30; 144 -> not a 1080p60 VIC; Y420 ext lists 96,97.
        assert!(modes.regular_2160p30);
        assert!(!modes.regular_1080p60);
        assert!(modes.y420_2160p60 && !modes.regular_2160p60);
        assert!(inspect(&fixture(&[0x41, 97])).expect("CTA").regular_2160p60);
    }

    #[test]
    fn vic_144_is_not_1080p60_but_16_and_63_are() {
        for code in [16u8, 63] {
            let modes = inspect(&fixture(&[0x41, code])).expect("CTA");
            assert!(modes.regular_1080p60, "VIC {code} should be 1080p60");
        }
        // 144 is 3840x1080p100 in CTA-861, not a 1080p60 short descriptor.
        // Its high bit belongs to the code, not to a native-mode flag.
        let modes = inspect(&fixture(&[0x41, 144])).expect("CTA");
        assert!(!modes.regular_1080p60);
        assert_eq!(modes, Modes::default());
    }

    #[test]
    fn rejects_bad_lengths_and_checksums() {
        let mut bytes = fixture(&[0x41, 95]);
        for len in 0..bytes.len() {
            assert_eq!(inspect(&bytes[..len]), None);
        }
        bytes[133] = 97;
        assert_eq!(inspect(&bytes), None);
        assert_eq!(inspect(&fixture(&[0x43, 95])), None);
    }
}
