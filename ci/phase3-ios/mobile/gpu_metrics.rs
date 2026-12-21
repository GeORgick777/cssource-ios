// SPDX-License-Identifier: Apache-2.0
use std::sync::atomic::{AtomicU64, Ordering};

// The high bit gates recording; the remaining bits are a single independent
// counter. Keeping both in one atomic prevents a stale completion from writing
// into a disabled counter after a racing reset.
const ENABLED: u64 = 1 << 63;
static GPU_NANOS: AtomicU64 = AtomicU64::new(0);
static SUBMIT_NANOS: AtomicU64 = AtomicU64::new(0);
static BUFFERS: AtomicU64 = AtomicU64::new(0);
static DISPLAYED: AtomicU64 = AtomicU64::new(0);
static NOT_DISPLAYED: AtomicU64 = AtomicU64::new(0);

/// Enables collection, or disables it and discards the pending sample.
// SAFETY: This symbol name is reserved by the CSSource iOS host integration.
#[unsafe(no_mangle)]
pub extern "C" fn CSSourceMetalCollect(enabled: u32) {
    for counter in [&GPU_NANOS, &SUBMIT_NANOS, &BUFFERS, &DISPLAYED, &NOT_DISPLAYED] {
        counter.store(if enabled == 0 { 0 } else { ENABLED }, Ordering::Relaxed);
    }
}

/// Returns the sum since the last read, or the sentinel when none is available.
// SAFETY: This symbol name is reserved by the CSSource iOS host integration.
#[unsafe(no_mangle)]
pub extern "C" fn CSSourceMetalTakeMetric(metric: u32) -> u64 {
    let counter = match metric {
        2 => &GPU_NANOS,
        3 => &SUBMIT_NANOS,
        4 => &BUFFERS,
        5 => &DISPLAYED,
        6 => &NOT_DISPLAYED,
        _ => return u64::MAX,
    };
    let state = counter.fetch_and(ENABLED, Ordering::Relaxed);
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
    add(&GPU_NANOS, nanos);
    add(&BUFFERS, 1);
}

fn add(counter: &AtomicU64, value: u64) {
    let _ = counter.try_update(Ordering::Relaxed, Ordering::Relaxed, |state| {
        if state & ENABLED == 0 {
            return None;
        }
        Some(ENABLED | (state & !ENABLED).saturating_add(value).min(ENABLED - 1))
    });
}

pub(crate) fn commit(commit: impl FnOnce()) {
    if SUBMIT_NANOS.load(Ordering::Relaxed) & ENABLED == 0 {
        commit();
        return;
    }
    let start = std::time::Instant::now();
    commit();
    if let Ok(nanos) = u64::try_from(start.elapsed().as_nanos()) {
        add(&SUBMIT_NANOS, nanos);
    }
}

pub(crate) fn presented(displayed: bool) {
    add(if displayed { &DISPLAYED } else { &NOT_DISPLAYED }, 1);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn measures_only_completed_windows_while_enabled() {
        CSSourceMetalCollect(0);
        record(|| panic!("disabled collector read a GPU timestamp"), || 0.0);
        assert_eq!(CSSourceMetalTakeMetric(2), u64::MAX);

        CSSourceMetalCollect(1);
        record(|| 1.0, || 1.125);
        record(|| 2.0, || 2.25);
        record(|| 2.0, || 1.0);
        assert_eq!(CSSourceMetalTakeMetric(2), 375_000_000);
        assert_eq!(CSSourceMetalTakeMetric(4), 2);
        assert_eq!(CSSourceMetalTakeMetric(2), u64::MAX);
        commit(|| std::thread::sleep(std::time::Duration::from_millis(1)));
        assert!(CSSourceMetalTakeMetric(3) > 0);
        presented(true);
        presented(false);
        assert_eq!(CSSourceMetalTakeMetric(5), 1);
        assert_eq!(CSSourceMetalTakeMetric(6), 1);

        record(|| 1.0, || 1.125);
        CSSourceMetalCollect(0);
        assert_eq!(CSSourceMetalTakeMetric(2), u64::MAX);
    }
}
