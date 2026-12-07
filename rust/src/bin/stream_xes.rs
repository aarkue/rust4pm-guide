//! Loads an XES log twice: fully as an `EventLog`, and streamed into an activity projection.
//! Run: cargo run --release --bin stream_xes -- ../data/bpic2017-applications.xes.gz
use std::{fs::File, time::Instant};

use process_mining::core::event_data::case_centric::{
    utils::activity_projection::EventLogActivityProjection, xes::stream_xes,
};
use process_mining::{EventLog, Importable};
use rust4pm_guide::{peak_mib, reset_peak, PeakAlloc};

#[global_allocator]
static ALLOC: PeakAlloc = PeakAlloc;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args().nth(1).expect("path to an .xes or .xes.gz file");
    let format = if path.ends_with(".gz") { "xes.gz" } else { "xes" };

    reset_peak();
    let start = Instant::now();
    let log = EventLog::import_from_path(&path)?;
    let projection: EventLogActivityProjection = (&log).into();
    println!(
        "full import:   {:>6.2} s, peak {:>7.1} MiB, {} variants",
        start.elapsed().as_secs_f64(),
        peak_mib(),
        projection.traces.len()
    );
    drop((log, projection));

    reset_peak();
    let start = Instant::now();
    let (stream, _log_data) = stream_xes(File::open(&path)?, format, Default::default())?;
    let projection: EventLogActivityProjection = stream.into();
    println!(
        "streamed:      {:>6.2} s, peak {:>7.1} MiB, {} variants",
        start.elapsed().as_secs_f64(),
        peak_mib(),
        projection.traces.len()
    );
    Ok(())
}
