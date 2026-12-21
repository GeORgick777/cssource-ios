// SPDX-License-Identifier: Apache-2.0
use std::sync::atomic::{AtomicU64, Ordering};

// The high bit gates recording; the remaining bits are a single independent
// counter. Keeping both in one atomic prevents a stale completion from writing
// into a disabled counter after a racing reset.
const ENABLED: u64 = 1 << 63;
static GPU_NANOS: AtomicU64 = AtomicU64::new(0);

/// Enables collection, or disables it and discards the pending sample.
// SAFETY: This symbol name is reserved by the CSSource iOS host integration.
#[unsafe(no_mangle)]
pub extern "C" fn CSSourceMetalCollect(enabled: u32) {
    GPU_NANOS.store(if enabled == 0 { 0 } else { ENABLED }, Ordering::Relaxed);
}

/// Returns the sum since the last read, or the sentinel when none is available.
// SAFETY: This symbol name is reserved by the CSSource iOS host integration.
#[unsafe(no_mangle)]
pub extern "C" fn CSSourceMetalTakeNanos() -> u64 {
    let state = GPU_NANOS.fetch_and(ENABLED, Ordering::Relaxed);
    let nanos = state & !ENABLED;
    if nanos == 0 { u64::MAX } else { nanos }
}

pub(crate) fn record(start: impl FnOnce() -> f64, end: impl FnOnce() -> f64) {
    if GPU_NANOS.load(Ordering::Relaxed) & ENABLED == 0 {
        return;
    }
    let start = start();
    let end = end();
    if start <= 0.0 || end < start {
        return;
    }
    let Ok(duration) = std::time::Duration::try_from_secs_f64(end - start) else {
        return;
    };
    let Ok(nanos) = u64::try_from(duration.as_nanos()) else {
        return;
    };
    let _ = GPU_NANOS.try_update(Ordering::Relaxed, Ordering::Relaxed, |state| {
        if state & ENABLED == 0 {
            return None;
        }
        Some(ENABLED | (state & !ENABLED).saturating_add(nanos).min(ENABLED - 1))
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn measures_only_completed_windows_while_enabled() {
        CSSourceMetalCollect(0);
        record(|| panic!("disabled collector read a GPU timestamp"), || 0.0);
        assert_eq!(CSSourceMetalTakeNanos(), u64::MAX);

        CSSourceMetalCollect(1);
        record(|| 1.0, || 1.125);
        record(|| 2.0, || 2.25);
        record(|| 2.0, || 1.0);
        assert_eq!(CSSourceMetalTakeNanos(), 375_000_000);
        assert_eq!(CSSourceMetalTakeNanos(), u64::MAX);

        record(|| 1.0, || 1.125);
        CSSourceMetalCollect(0);
        assert_eq!(CSSourceMetalTakeNanos(), u64::MAX);
    }
}
