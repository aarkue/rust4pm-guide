//! Counts the applications with several offers in which an offer is created before the last event
//! of the previous offer (Exercise 3 of chapter 1, in Rust).
//! Run: cargo run --release --bin overlapping_offers -- ../data/bpic2017-no-W.xml.gz
use process_mining::core::event_data::object_centric::linked_ocel::{
    LinkedOCELAccess, SlimLinkedOCEL,
};
use process_mining::Importable;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args().nth(1).expect("path to an OCEL 2.0 file");
    let ocel = SlimLinkedOCEL::import_from_path(&path)?;
    let (mut several, mut overlapping) = (0, 0);
    for app in ocel.get_obs_of_type("Application") {
        // (first, last) time of each offer of the application
        let mut spans: Vec<_> = ocel
            .get_o2o(app)
            .filter(|(qualifier, _)| *qualifier == "offer")
            .map(|(_, offer)| {
                let times: Vec<_> = offer.get_e2o_rev(&ocel).map(|e| *e.get_time(&ocel)).collect();
                (*times.iter().min().unwrap(), *times.iter().max().unwrap())
            })
            .collect();
        if spans.len() < 2 {
            continue;
        }
        several += 1;
        spans.sort();
        if spans.windows(2).any(|w| w[1].0 < w[0].1) {
            overlapping += 1;
        }
    }
    println!("{overlapping} of {several} applications with several offers have overlapping offers");
    Ok(())
}
