//! Shared helpers for the Rust examples of the Guide.
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicUsize, Ordering};

/// An allocator that counts the bytes in use and remembers the peak.
pub struct PeakAlloc;

static CURRENT: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);

unsafe impl GlobalAlloc for PeakAlloc {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let ptr = unsafe { System.alloc(layout) };
        if !ptr.is_null() {
            let now = CURRENT.fetch_add(layout.size(), Ordering::Relaxed) + layout.size();
            PEAK.fetch_max(now, Ordering::Relaxed);
        }
        ptr
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) };
        CURRENT.fetch_sub(layout.size(), Ordering::Relaxed);
    }
}

/// Resets the peak to the bytes in use right now.
pub fn reset_peak() {
    PEAK.store(CURRENT.load(Ordering::Relaxed), Ordering::Relaxed);
}

/// Peak bytes in use since the last [`reset_peak`], in MiB.
pub fn peak_mib() -> f64 {
    PEAK.load(Ordering::Relaxed) as f64 / (1024.0 * 1024.0)
}

/// Adds the pairs `(a, b)` of a trace in which `b` occurs after an `a` to `counts[a * n + b]`,
/// each pair once per trace and `freq` times. `seen` has `n * n` entries.
pub fn add_trace(counts: &mut [u64], seen: &mut [bool], trace: &[usize], n: usize, freq: u64) {
    seen.iter_mut().for_each(|s| *s = false);
    for (i, &a) in trace.iter().enumerate() {
        for &b in &trace[i + 1..] {
            if !seen[a * n + b] {
                seen[a * n + b] = true;
                counts[a * n + b] += freq;
            }
        }
    }
}
