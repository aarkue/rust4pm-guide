//! For every pair of activities (a, b), counts in how many applications b occurs after a.
//! Each application is one case: its own events and the events of all its offers, read
//! directly from the OCEL. The cases are independent, so rayon processes them in parallel on all
//! cores.
//! Run: cargo run --release --bin ocel_eventually_follows -- ../data/bpic2017-no-W.xml.gz
use std::time::Instant;

use process_mining::core::event_data::object_centric::linked_ocel::slim_linked_ocel::{
    EventIndex, ObjectIndex,
};
use process_mining::core::event_data::object_centric::linked_ocel::{
    LinkedOCELAccess, SlimLinkedOCEL,
};
use process_mining::Importable;
use rayon::prelude::*;
use rust4pm_guide::add_trace;

/// `counts[a * n + b]` is the number of cases in which `b` occurs after an `a`.
type Counts = Vec<u64>;

/// The activity trace of one application. Offer events are also related to the application.
fn case_trace(ocel: &SlimLinkedOCEL, app: &ObjectIndex) -> Vec<usize> {
    let mut evs: Vec<EventIndex> = app.get_e2o_rev(ocel).copied().collect();
    evs.sort_by_key(|e| (*e.get_time(ocel), e.into_inner()));
    evs.iter().map(|e| e.get_ev(ocel).event_type).collect()
}

fn sequential(ocel: &SlimLinkedOCEL, apps: &[ObjectIndex], n: usize) -> Counts {
    let mut counts = vec![0; n * n];
    let mut seen = vec![false; n * n];
    for app in apps {
        add_trace(&mut counts, &mut seen, &case_trace(ocel, app), n, 1);
    }
    counts
}

fn parallel(ocel: &SlimLinkedOCEL, apps: &[ObjectIndex], n: usize) -> Counts {
    apps.par_iter()
        .fold(
            || (vec![0; n * n], vec![false; n * n]),
            |(mut counts, mut seen), app| {
                add_trace(&mut counts, &mut seen, &case_trace(ocel, app), n, 1);
                (counts, seen)
            },
        )
        .map(|(counts, _)| counts)
        .reduce(
            || vec![0; n * n],
            |mut a, b| {
                a.iter_mut().zip(&b).for_each(|(x, y)| *x += y);
                a
            },
        )
}

/// Best of three runs, in milliseconds.
fn best_ms(mut f: impl FnMut() -> Counts) -> (f64, Counts) {
    let mut best = f64::MAX;
    let mut result = Vec::new();
    for _ in 0..3 {
        let start = Instant::now();
        result = f();
        best = best.min(start.elapsed().as_secs_f64() * 1000.0);
    }
    (best, result)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args().nth(1).expect("path to an OCEL 2.0 file");
    let ocel = SlimLinkedOCEL::import_from_path(&path)?;
    let apps: Vec<ObjectIndex> = ocel.get_obs_of_type("Application").copied().collect();
    let n = ocel.get_ev_types().count();
    let threads = std::thread::available_parallelism()?.get();
    println!("{} applications, {} activities, {} threads", apps.len(), n, threads);

    let (seq_ms, seq) = best_ms(|| sequential(&ocel, &apps, n));
    println!("sequential   {seq_ms:>7.1} ms");
    let (par_ms, par) = best_ms(|| parallel(&ocel, &apps, n));
    assert_eq!(seq, par);
    println!("{threads} threads   {par_ms:>7.1} ms   speedup {:.1}x", seq_ms / par_ms);

    let index = |activity: &str| ocel.get_evs_of_type(activity).next().map(|e| e.get_ev(&ocel).event_type);
    if let (Some(a), Some(b)) = (index("A_Incomplete"), index("A_Validating")) {
        println!("A_Validating after A_Incomplete in {} cases", seq[a * n + b]);
    }
    Ok(())
}
