# 4. Rust

**When is Rust worth it over Python?** This chapter works with the BPI Challenge 2017 log in Rust,
with the `process_mining` crate 0.7.1. First, it streams the log instead of loading it. Next, it
counts a relation between activities with a small algorithm, on the variants and directly on the
OCEL. Then, it aligns all variants on several threads. Lastly, it turns the count into a Rust
function that can be called from Python.

## Setup

The examples need Rust 1.89 or newer, e.g., through [rustup](https://rustup.rs), and
`eventually_follows.py` needs r4pm as in chapter 1. All commands run in the `rust` folder of the
Guide, and the data files are in `../data`. The first build compiles the crate and its
dependencies, which takes a few minutes, so start it before the session.

```sh
git clone https://github.com/aarkue/rust4pm-guide
cd rust4pm-guide/rust
cargo build --release
```

`bpic2017-applications.xes.gz` is the case-centric log with one case per application, including
the events of its offers. Chapter 1 exports the same log as `my-applications.xes.gz`.

## Streaming XES

An `EventLog` holds every event with all its attributes. Most discovery and conformance functions
only need the activity sequences of the cases and how often each occurs, which is an
`EventLogActivityProjection`. `stream_xes` reads an XES file trace by trace, so the projection can
be built without the full log in memory. It takes a reader, the format (`xes` or `xes.gz`) and
import options, here the defaults. Next to the stream of traces, it returns the data of the log
itself (e.g., its attributes), which the projection does not need:

```rust
let (stream, _log_data) = stream_xes(File::open(&path)?, "xes.gz", Default::default())?;
let projection: EventLogActivityProjection = stream.into();
```

The example `stream_xes` loads the log both ways and measures the peak memory with a counting
allocator (`src/lib.rs`).

```sh
cargo run --release --bin stream_xes -- ../data/bpic2017-applications.xes.gz
```

The log has 31,509 cases and 2,630 variants. On a machine with 8 cores, both imports take about 3
seconds, but the streamed import needs a thousandth of the memory:

| Import | Time | Peak memory |
| --- | --- | --- |
| Full `EventLog`, then projection | 3.3 s | 891.8 MiB |
| `stream_xes` into projection | 2.9 s | 0.9 MiB |

## A small algorithm

For every pair of activities (a, b), `eventually_follows` counts in how many cases b occurs after
an a, e.g., in how many applications `A_Validating` follows an `A_Incomplete`, i.e., an incomplete
application is validated again. The
projection stores each variant once, as a list of activity indices with its frequency, so the
count only goes through the 2,630 variants instead of the 31,509 cases. `add_trace` in
`src/lib.rs` adds the pairs of one trace:

```rust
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
```

`eventually_follows.py` is the same algorithm in Python, on the variants from r4pm.

```sh
cargo run --release --bin eventually_follows -- ../data/bpic2017-applications.xes.gz
python eventually_follows.py ../data/bpic2017-applications.xes.gz
```

Both find that 11,668 of the 31,509 applications are validated again after `A_Incomplete`. The
Python version takes 95 ms, the Rust version 1.3 ms.

## Directly on the OCEL

`ocel_eventually_follows` computes the same counts on the OCEL, without flattening it first. For
every application, it collects the events related to the application, which include the events of
its offers, sorts them by time (and by index for events at the same time), and passes the trace
to the same `add_trace`:

```rust
let mut evs: Vec<EventIndex> = app.get_e2o_rev(ocel).copied().collect();
evs.sort_by_key(|e| (*e.get_time(ocel), e.into_inner()));
```

The applications are independent, so the example also runs them in parallel on all cores, with
rayon's `par_iter`, `fold` and `reduce`, and prints the speedup.

```sh
cargo run --release --bin ocel_eventually_follows -- ../data/bpic2017-no-W.xml.gz
```

On a machine with 8 cores and 16 threads:

```text
31509 applications, 18 activities, 16 threads
sequential      20.3 ms
16 threads       2.4 ms   speedup 8.5x
A_Validating after A_Incomplete in 11668 cases
```

The count matches the one on the projection.

## Exercise: Overlapping offers

Exercise 3 of chapter 1 counted the applications with overlapping offers in Python. Write the same
count in Rust: For each application, collect the first and the last time of each of its offers
with `get_o2o`, `get_e2o_rev` and `get_time` (the last two as in `ocel_eventually_follows`), and
check whether an offer starts before the previous one ends. Start from a new file, e.g.,
`src/bin/my_overlapping.rs`, with the imports and `main` of `ocel_eventually_follows.rs`, and run it
with `cargo run --release --bin my_overlapping -- ../data/bpic2017-no-W.xml.gz`. The result has to
be 8,130 of 8,559.

<details>
<summary><b>Solution</b> (click to show)</summary>

`src/bin/overlapping_offers.rs` contains a solution:

```rust
for app in ocel.get_obs_of_type("Application") {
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
```

```sh
cargo run --release --bin overlapping_offers -- ../data/bpic2017-no-W.xml.gz
```

</details>

## Parallel alignments

`align_variants` aligns the variants of a log with a Petri net. The variants are independent, so
it aligns them in parallel on all cores. `AlignmentOptions` holds the costs of the moves and the
limits of the search:

```rust
let options = AlignmentOptions::default();
let alignments = align_variants(&net, &projection, &options);
```

To measure how the runtime scales, `parallel_alignments` discovers a model with IMf (noise
threshold 0) and aligns all variants once per thread count. A rayon thread pool limits each run to
`t` threads:

```rust
let pool = rayon::ThreadPoolBuilder::new().num_threads(t).build()?;
let alignments = pool.install(|| align_variants(&net, &projection, &options));
```

```sh
cargo run --release --bin parallel_alignments -- ../data/bpic2017-applications.xes.gz
```

On a machine with 8 cores and 16 threads:

| Threads | Time | Speedup |
| --- | --- | --- |
| 1 | 28.9 s | 1.00x |
| 2 | 15.4 s | 1.88x |
| 4 | 8.5 s | 3.40x |
| 8 | 4.7 s | 6.22x |
| 16 | 4.0 s | 7.22x |

The runtimes are also written to `alignment-scaling.csv`. The noise threshold 0 keeps all behavior
of the log in the model, so the alignments take long enough to measure. With 0.2, the model is
simpler, and all alignments take about 0.5 s on one thread. In Python, `conformance.alignments`,
`conformance.fitness` and `conformance.precision` take the number of threads as `num_threads`.

## Runtimes

In the first part, we used the `process_mining` crate directly. Streaming builds the projection of
the log with less than 1 MiB of memory instead of 892 MiB. The eventually-follows count goes
through the 2,630 variants in about 1 ms in Rust and 95 ms in Python. On the OCEL, the applications
are independent, so the same count runs on all cores, with a speedup of about 8. Alignments scale
in the same way, from 29 s on one thread to 4 s on 16. Rust pays off for your own loops over cases
or events and for large logs in memory, while the functions of r4pm already run in Rust.

## Your own function

In this section, we turn the eventually-follows count from above into a function, for one pair of
activities. With `#[register_binding]`, a function of the crate can be called from the CLI
(`r4pm`) and from Python (r4pm), once both are built from the changed crate. A version of Propel
built against it also offers the function as a node of its pipeline editor.

### A registered function

`num_cases` in
[`activity_projection.rs`](https://github.com/aarkue/rust4pm/blob/main/process_mining/src/core/event_data/case_centric/utils/activity_projection.rs)
is a short example:

```rust
#[register_binding]
/// Get the total number of cases in the projection
pub fn num_cases(projection: &EventLogActivityProjection) -> u64 {
    projection.traces.iter().map(|(_, freq)| freq).sum()
}
```

The macro registers the name, the arguments and the doc comment. Arguments of a registry type,
such as `EventLogActivityProjection`, are passed as items, i.e., as a handle in Python and as a
file path in the CLI. Other arguments and the result are converted from and to JSON.

### Add your own

The steps below use three clones next to each other: `rust4pm`, `r4pm` and `rust4pm-guide`.
Clone Rust4PM and add the function to `activity_projection.rs`:

```sh
git clone --branch v0.7.1 https://github.com/aarkue/rust4pm
```

```rust
#[register_binding]
/// Count the cases in which `second` occurs after a `first`
pub fn eventually_follows_count(projection: &EventLogActivityProjection, first: String, second: String) -> u64 {
    let (Some(&first), Some(&second)) = (projection.act_to_index.get(&first), projection.act_to_index.get(&second)) else {
        return 0;
    };
    projection
        .traces
        .iter()
        .filter(|(trace, _)| {
            trace.iter().position(|&x| x == first).is_some_and(|i| trace[i + 1..].contains(&second))
        })
        .map(|(_, freq)| freq)
        .sum()
}
```

### Call it from the CLI

In the Rust4PM folder, the CLI runs the function with a file for the projection. The first build
also compiles DuckDB, which takes several minutes:

```sh
cargo run --release -p r4pm -- eventually_follows_count \
    --projection ../rust4pm-guide/data/bpic2017-applications.xes.gz \
    --first 'A_Incomplete' --second 'A_Validating'
```

The CLI first prints the documentation of the function, then the result, 11668. The CLI needs only the Rust4PM clone.

### Call it from Python

r4pm is built from the crate. Clone it next to Rust4PM, point it to the local crate, and build it
into a virtual environment. r4pm needs Rust 1.95 or newer, and its first build compiles Polars,
which takes several minutes:

```sh
git clone --branch v0.7.1 https://github.com/aarkue/r4pm
cd r4pm
```

Add to `Cargo.toml`:

```toml
[patch.crates-io]
process_mining = { path = "../rust4pm/process_mining" }
```

Both clones have to be at the same version. Otherwise, Cargo warns that the patch was not used. In
that case, `cargo update -p process_mining` switches the lock file to the local crate.

```sh
python -m venv .venv && source .venv/bin/activate
pip install maturin
maturin develop --release
```

The build generates the Python function and its type hints:

```python
import r4pm
from r4pm import bindings as b

proj = r4pm.import_item("EventLogActivityProjection", "../rust4pm-guide/data/bpic2017-applications.xes.gz")
b.eventually_follows_count(proj, "A_Incomplete", "A_Validating")
```

It returns 11668, the same count as the example above.

### Exercise: Rework

Rework means that a case repeats an activity, e.g., an application that is validated more than
once. Write `rework_count(projection, activity)`, which counts the cases in which `activity` occurs
more than once, weighted by the frequency of the variants. Call it from the CLI, or build r4pm
again and call it from Python, for `A_Validating`. As a check, `O_Create Offer` occurs more than
once in the
8,559 applications with several offers of chapter 1.

<details>
<summary><b>Solution</b> (click to show)</summary>

```rust
#[register_binding]
/// Count the cases in which `activity` occurs more than once
pub fn rework_count(projection: &EventLogActivityProjection, activity: String) -> u64 {
    let Some(&activity) = projection.act_to_index.get(&activity) else {
        return 0;
    };
    projection
        .traces
        .iter()
        .filter(|(trace, _)| trace.iter().filter(|&&a| a == activity).count() > 1)
        .map(|(_, freq)| freq)
        .sum()
}
```

```python
proj = r4pm.import_item("EventLogActivityProjection", "../rust4pm-guide/data/bpic2017-applications.xes.gz")
print(b.rework_count(proj, "A_Validating"), b.rework_count(proj, "O_Create Offer"))
```

It prints 11669 and 8559: 11,669 of the 31,509 applications are validated more than once.

</details>

### Summary

In this section, we added a function to a local clone of the crate with `#[register_binding]`.
In builds of the CLI, r4pm and Propel against this clone, the function is available without
further code, in Python with type hints. Arguments such as the projection
are passed as items, and the result comes back as JSON.
