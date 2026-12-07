//! Counts, for every pair of activities (a, b), in how many cases b eventually follows a.
//! Run: cargo run --release --bin eventually_follows -- ../data/bpic2017-applications.xes.gz
use std::time::Instant;

use process_mining::core::event_data::case_centric::utils::activity_projection::EventLogActivityProjection;
use process_mining::Importable;
use rust4pm_guide::add_trace;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args().nth(1).expect("path to an .xes or .xes.gz file");
    let projection = EventLogActivityProjection::import_from_path(&path)?;
    let n = projection.activities.len();
    println!("{} variants, {} activities", projection.traces.len(), n);

    let start = Instant::now();
    let mut counts = vec![0; n * n];
    let mut seen = vec![false; n * n];
    for (trace, freq) in &projection.traces {
        add_trace(&mut counts, &mut seen, trace, n, *freq);
    }
    println!("rust: {:>8.2} ms", start.elapsed().as_secs_f64() * 1000.0);

    let a = projection.act_to_index["A_Incomplete"];
    let b = projection.act_to_index["A_Validating"];
    println!("A_Validating after A_Incomplete in {} cases", counts[a * n + b]);
    Ok(())
}
