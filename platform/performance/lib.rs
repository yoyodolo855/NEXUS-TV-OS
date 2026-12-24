// SPDX-License-Identifier: Apache-2.0
//! Pure observation logic. Callers must establish a common boot and data source.
#![no_std]
#![forbid(unsafe_code)]

pub mod display;
pub mod thermal;

#[derive(Clone, Copy)]
pub struct Sample {
    pub uptime_ms: u64,
    pub missed: u64,
    pub hwc: u64,
    pub gpu: u64,
    pub some_us: u64,
    pub full_us: u64,
    pub swap_in: u64,
    pub swap_out: u64,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Interval {
    pub elapsed_ms: u64,
    pub missed: u64,
    pub hwc: u64,
    pub gpu: u64,
    pub memory_stalls: bool,
    pub swap_activity: bool,
}

impl Sample {
    pub fn since(self, start: Self) -> Option<Interval> {
        let elapsed_ms = self.uptime_ms.checked_sub(start.uptime_ms)?;
        let some = self.some_us.checked_sub(start.some_us)?;
        let full = self.full_us.checked_sub(start.full_us)?;
        let incoming = self.swap_in.checked_sub(start.swap_in)?;
        let outgoing = self.swap_out.checked_sub(start.swap_out)?;
        if elapsed_ms == 0 || full > some || start.full_us > start.some_us {
            return None;
        }
        Some(Interval {
            elapsed_ms,
            missed: self.missed.checked_sub(start.missed)?,
            hwc: self.hwc.checked_sub(start.hwc)?,
            gpu: self.gpu.checked_sub(start.gpu)?,
            memory_stalls: some != 0,
            swap_activity: incoming != 0 || outgoing != 0,
        })
    }
}

/// Signed difference; neither input establishes installed DRAM capacity.
pub fn memory_gap_kib(reported: u64, present: u64, managed: u64) -> Option<i128> {
    if reported == 0 || managed == 0 || managed > present {
        return None;
    }
    Some(i128::from(reported) - i128::from(managed))
}

#[cfg(test)]
mod tests {
    use super::*;

    const FIRST: Sample = Sample {
        uptime_ms: 47993070,
        missed: 146624,
        hwc: 139895,
        gpu: 22105,
        some_us: 2611153,
        full_us: 924305,
        swap_in: 0,
        swap_out: 0,
    };
    const LAST: Sample = Sample {
        uptime_ms: 48053920,
        missed: 148589,
        hwc: 141860,
        gpu: 22470,
        ..FIRST
    };

    #[test]
    fn stock_trace_preserves_overlapping_counters() {
        assert_eq!(
            LAST.since(FIRST),
            Some(Interval {
                elapsed_ms: 60850,
                missed: 1965,
                hwc: 1965,
                gpu: 365,
                memory_stalls: false,
                swap_activity: false,
            })
        );
    }

    #[test]
    fn rejects_resets_and_invalid_intervals() {
        assert!(FIRST.since(FIRST).is_none());
        assert!(FIRST.since(LAST).is_none());
        let mut end = LAST;
        end.gpu = 0;
        assert!(end.since(FIRST).is_none());
        end = LAST;
        end.full_us += 1;
        assert!(end.since(FIRST).is_none());
    }

    #[test]
    fn detects_pressure_and_swap_independently() {
        let mut end = LAST;
        end.some_us += 100;
        let interval = end.since(FIRST).expect("ordered samples");
        assert!(interval.memory_stalls && !interval.swap_activity);
        end = LAST;
        end.swap_out = 1;
        let interval = end.since(FIRST).expect("ordered samples");
        assert!(interval.swap_activity && !interval.memory_stalls);
    }

    #[test]
    fn compares_zone_accounting() {
        assert_eq!(memory_gap_kib(7887496, 6010880, 5790344), Some(2097152));
        assert_eq!(memory_gap_kib(10, 9, 10), None);
        assert_eq!(memory_gap_kib(1, 2, 2), Some(-1));
    }
}
