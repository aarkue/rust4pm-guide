//! Aligns all variants of a log with an IM model (IMf with noise threshold 0), once per thread
//! count, and writes the runtimes to `alignment-scaling.csv`. The variants are independent.
//! `align_variants` aligns them in parallel on the rayon thread pool it runs in.
//! Run: cargo run --release --bin parallel_alignments -- ../data/bpic2017-applications.xes.gz
use std::io::Write;
use std::time::Instant;

use process_mining::conformance::alignments::{align_variants, AlignmentOptions};
use process_mining::core::event_data::case_centric::utils::activity_projection::EventLogActivityProjection;
use process_mining::discovery::case_centric::inductive_miner::{
    discover_inductive_tree, InductiveMinerPreset, InductiveMinerVariant,
};
use process_mining::Importable;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args().nth(1).expect("path to an .xes or .xes.gz file");
    let projection = EventLogActivityProjection::import_from_path(&path)?;
    let miner = InductiveMinerVariant::Imf.options(InductiveMinerPreset::Default, 0.0);
    let net = discover_inductive_tree(&projection, miner).to_petri_net();
    let options = AlignmentOptions::default();
    let cores = std::thread::available_parallelism()?.get();
    println!(
        "{} variants, {} threads available",
        projection.traces.len(),
        cores
    );

    let mut threads = vec![1];
    while threads.last().unwrap() * 2 <= cores {
        threads.push(threads.last().unwrap() * 2);
    }
    if *threads.last().unwrap() != cores {
        threads.push(cores);
    }
    let mut csv = std::fs::File::create("alignment-scaling.csv")?;
    writeln!(csv, "threads,seconds")?;
    let mut base = 0.0;
    for t in threads {
        let pool = rayon::ThreadPoolBuilder::new().num_threads(t).build()?;
        let start = Instant::now();
        let alignments = pool.install(|| align_variants(&net, &projection, &options));
        let secs = start.elapsed().as_secs_f64();
        if t == 1 {
            base = secs;
        }
        let failed = alignments.iter().filter(|a| a.result.is_err()).count();
        println!("{t:>3} threads  {secs:>7.2} s   speedup {:.2}x   failed {failed}", base / secs);
        writeln!(csv, "{t},{secs:.3}")?;
    }
    Ok(())
}
