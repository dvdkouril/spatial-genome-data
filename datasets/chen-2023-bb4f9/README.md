# Chen et al. (2023) ORCA traces

- **Paper:** “Structural elements promote architectural stripe formation and facilitate ultra-long-range gene regulation at a human disease locus.”
- **DOI:** [10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009)
- **Dataset:** [4DN experiment set 4DNESEQDL9UR](https://data.4dnucleome.org/experiment-set-replicates/4DNESEQDL9UR)

## Data

ORCA/multiplexed-FISH chromatin tracing of the SOX9 locus in wild-type human H9 embryonic stem cells differentiated to cranial neural crest cells. The two biological replicates contain **3,378 single-cell traces**. FOF-CT v0.1 core tables provide nanometre XYZ coordinates and GRCh38 intervals for **152,760 observed spots**. Spots are 5-kb genomic windows, nominally about 50 kb apart, across roughly 2.6 Mb of chr17; the files contain 78 distinct intervals in replicate 1 and 77 in replicate 2.

The notebook downloads only these two coordinate CSVs into `data/`:

| Replicate | File | Size | Coordinate rows | Traces |
|---|---|---:|---:|---:|
| 1 | `4DNFI6FI9J53.csv` | 6,989,951 bytes | 81,635 | 1,777 |
| 2 | `4DNFIMISJKAP.csv` | 6,060,447 bytes | 71,125 | 1,601 |

Total download: **13.05 MB** (12.45 MiB). Cached files are checked against the published sizes and MD5 hashes. The companion FOF-CT spot-quality tables (`4DNFIBUCTMC4.csv` and `4DNFIIXU8Y6W.csv`) are not downloaded or used for filtering.

## Output

Each `Trace_ID` becomes one Arrow IPC file in `out/`, named `<source-accession>_trace_<trace-id>.arrow`. Each file has `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). Coordinates are copied in nm without centring or scaling; `chr` is filled from `Chrom`, and `coord` is the GRCh38 `Chrom_Start`. Trace, replicate, source, assembly, and unit information is also stored as Arrow schema metadata.

With all structures enabled, the run produces **3,378 files**, with 1–77 spots per trace and every `chr`/`coord` value populated. Across both replicates, x and y span approximately **462.000–2618.000 nm**, and z spans **400.000–8736.095 nm**. Traces have missing observations and variable lengths; these are preserved with no padding or interpolation, including four one-spot traces. The dataset description says 52 steps, which disagrees with the row-level intervals, so the notebook does not impose that description on the data.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run the complete conversion non-interactively:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts all traces. Set it to a small non-negative integer for a global trial limit across the two replicates. Existing selected outputs are overwritten; a limited run does not remove files left by an earlier larger run. Both `data/` and `out/` are git-ignored.
