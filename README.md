# Rust4PM Guide

This guide introduces process mining with [Rust4PM](https://rust4pm.aarkue.eu), using its Python bindings (r4pm) and, optionally, Rust.
Most examples are based on an object-centric version of the publicly available real-life BPI Challenge 2017 log.

## Chapters

| Chapter | Topic | |
| --- | --- | --- |
| [1. Event data](notebooks/1-event-data.ipynb) | Object-centric event data, DataFrames, flattening, variants, extraction from tables | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/aarkue/rust4pm-guide/blob/main/exercises/1-event-data.ipynb) |
| [2. Discovery and conformance](notebooks/2-discovery-and-conformance.ipynb) | DFG, process tree, Inductive Miner, a reference model of the offers, alignments | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/aarkue/rust4pm-guide/blob/main/exercises/2-discovery-and-conformance.ipynb) |
| [3. Object-centric analysis](notebooks/3-object-centric.ipynb) | OC-DFG, object-centric Petri nets, OC-DECLARE, your own constraints | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/aarkue/rust4pm-guide/blob/main/exercises/3-object-centric.ipynb) |
| [4. Rust (optional)](rust/README.md) | Streaming XES, parallel alignments, and a function of your own with `#[register_binding]` | |

Chapters 1 to 3 only require Python and take about 45 minutes each.
Chapter 4 is optional and requires a Rust installation.
Each chapter contains exercises.
In `notebooks/`, their solutions are in hidden cells and collapsed sections.

**Google Colab.** The badges open the exercise notebooks in Colab (this requires a Google account).
The first cell installs r4pm and downloads the data.

**Locally.** The folder [exercises](exercises) contains the notebooks without solutions and outputs.
They require Python 3.9 or newer:

```sh
git clone https://github.com/aarkue/rust4pm-guide
cd rust4pm-guide
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install "r4pm[polars,progress]==0.7.1" jupyterlab
jupyter lab exercises
```

In VS Code, open a notebook from `exercises` and select the `.venv` kernel instead of running `jupyter lab`.
The first cell of each notebook installs r4pm if it is missing.

The exercise notebooks are generated from `notebooks/`.
After changing a notebook, run `python scripts/make_exercises.py`.
During a live training, their "Live session" cell connects to [nbpulse](https://github.com/aarkue/nbpulse).
Otherwise, it does nothing.

## Data

[data/bpic2017-no-W.xml.gz](data) is an object-centric version (OCEL 2.0) of the BPI Challenge 2017 log, with applications and offers as objects.
Offer events involve their offer as well as the application of the offer.
The events of the internal workflow (`W_` activities) are left out.
`bpic2017-applications.xes.gz` is the case-centric log with one case per application, including the events of its offers, as created in chapter 1.
`shop-events.csv` is a small table of events of a shop, for the extraction in chapter 1.

The original log is publicly available under CC BY 4.0:
B.F. van Dongen (2017), BPI Challenge 2017, 4TU.ResearchData,
[doi:10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b](https://doi.org/10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b).

`order-management.xml.gz` is the simulated Order Management OCEL by Benedikt Knopp and Wil M. P. van der Aalst (CC BY 4.0, [doi:10.5281/zenodo.8337463](https://doi.org/10.5281/zenodo.8337463)), used in chapter 3 for the object involvements of OC-DECLARE.

`hpc-jobs.csv` is a synthetic table of 5,466 events of batch jobs on an HPC cluster, with their users and projects, used as a larger extraction example in chapter 1.
`hpc-jobs-blueprint.json` is its extraction blueprint (e.g., as saved by [Propel](https://propel.aarkue.eu)).
`scripts/make_hpc_jobs.py` generates the table.

## Links

- Docs and examples: [rust4pm.aarkue.eu](https://rust4pm.aarkue.eu)
- Source code of Rust4PM: [github.com/aarkue/rust4pm](https://github.com/aarkue/rust4pm)
