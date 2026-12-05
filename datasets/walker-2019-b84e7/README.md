# Walker et al. 2019 — RotoStep example chains

- **Paper:** Benjamin Walker et al., “Transient crosslinking kinetics optimize gene cluster interactions.” *PLOS Computational Biology* (2019).
- **DOI:** [10.1371/journal.pcbi.1007124](https://doi.org/10.1371/journal.pcbi.1007124)
- **Supplied link:** https://github.com/BloomLabYeast/
- **Converted source:** [BloomLabYeast/RotoStep](https://github.com/BloomLabYeast/RotoStep), pinned to commit [`697ec11`](https://github.com/BloomLabYeast/RotoStep/tree/697ec1117d9218e1da951c323f824d36f4e4ceaa).

## Data

The paper concerns *Saccharomyces cerevisiae* genome organization and describes ChromoShake/Rouse bead-spring simulations of 2,803 beads representing approximately 5 kb each. Its Data Availability statement says the very large genome-simulation files were not deposited.

The notebook converts the three static ChromoShake coordinate configurations found in the linked organization's RotoStep repository:

| File | Beads | Description |
| --- | ---: | --- |
| `pinned_chain.cfg` | 101 | One-micron linear chain with one pinned end |
| `dual_pinned_chain.cfg` | 101 | The same chain with the second end also pinned |
| `half_loop.cfg` | 300 | A planar loop-shaped chain |

These are generic DNA/chromatin examples, with nominal 10 nm spring spacing, **not** the paper's mapped full-genome simulations. They have no chromosome or base-pair assignments. The two pinned-chain files have identical XYZ coordinates; pinning changes bead masses.

## Download and conversion

The three commit-pinned raw files are downloaded into `data/`; the total is 54,643 bytes (about 53 KiB). Existing complete files are reused. No simulation is run.

`notebook.py` parses each `mass` record, follows `spring` connectivity from the lowest-ID chain endpoint, and writes coordinates unchanged in metres. It writes one Arrow IPC file per input into `out/`:

- `pinned_chain.arrow` — 101 rows
- `dual_pinned_chain.arrow` — 101 rows
- `half_loop.arrow` — 300 rows

Each file has non-null float64 `x`, `y`, and `z` columns. `chr` and `coord` are omitted because genomic positions are unavailable. Source provenance, units, and bead ordering are stored as Arrow schema metadata.

## Run

```sh
uv run notebook.py
# or edit interactively
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts all three files; set it to `1` or `2` for a smaller run.

## Caveats

These are single static configurations, not trajectories or independent full-genome structures. All three are planar (`z = 0`). Do not apply the paper's approximately 5 kb-per-bead resolution to these RotoStep examples or interpret bead IDs as genomic coordinates.
