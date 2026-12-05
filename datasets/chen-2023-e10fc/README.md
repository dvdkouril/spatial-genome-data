# Chen et al. (2023) SOX9 chromatin traces

**Paper:** Liang-Fu Chen et al., “Structural elements promote architectural stripe formation and facilitate ultra-long-range gene regulation at a human disease locus.” *Molecular Cell* 83(9), 1446–1461.e6 (2023). DOI: [10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009).

**Dataset:** [4DN experiment-set replicate 4DNESID7GI8N](https://data.4dnucleome.org/experiment-set-replicates/4DNESID7GI8N).

## Data

These are human H9 embryonic-stem-cell-derived cranial neural crest cells with a CRISPR deletion of the CTCF-binding site at the SOX9 promoter. ORCA/multiplexed DNA FISH (ChrTracer3) produced two biological replicate FOF-CT v0.1 core tables, one technical replicate each:

- `4DNFI5TSGDPR.csv`, experiment `4DNEXDC587AV`: 1,819 traces and 75,760 observed spots; 6,482,230 bytes.
- `4DNFICMQ1GXA.csv`, experiment `4DNEXSV9TQCK`: 1,020 traces and 37,696 observed spots; 3,189,583 bytes.

The 2,839 traces have 1–78 detected loci each. Coordinates are in nanometres. Genomic positions are GRCh38 `chr17`, with 5 kb target intervals (nominal target spacing about 50 kb). The downloaded CSVs total 9,671,813 bytes (9.67 MB), plus a small cached metadata JSON. The notebook discovers them through the 4DN metadata and downloads their public S3 URLs; companion spot-quality tables and images are not needed.

## Output and running

Run interactively or non-interactively:

```sh
uvx marimo edit --sandbox notebook.py
uv run notebook.py
```

`MAX_STRUCTURES` near the top limits conversion for a trial; `None` converts both complete replicates. Downloads go into `data/`, and output goes into `out/` next to the notebook. Existing validated downloads are reused.

There is one Arrow IPC file per trace, named `out/<core-file-accession>_trace_<Trace_ID>.arrow`. Every file has `x`, `y`, `z` (`float64`, nm as published), `chr` (`string`), and `coord` (`int64`, the source `Chrom_Start` in bp). Dataset, replicate, trace, assembly, and unit provenance are in Arrow schema metadata.

## Caveats

Only detected spots are present. Traces therefore have unequal lengths and missing loci are **not** padded or interpolated. `coord` is the target interval start, not its midpoint; `Chrom_End` is validated but not exported.

The landing-page description says 52 steps (#7–58), but the actual core files contain 78 (replicate 1) and 77 (replicate 2) distinct target intervals, spanning `chr17:70,070,319–74,022,321` when interval ends are included. The notebook uses the files' genomic fields rather than that description. Coordinates retain their published imaging frame and are not rescaled or aligned across traces.
