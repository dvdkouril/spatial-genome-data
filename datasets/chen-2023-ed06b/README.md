# Chen et al. (2023) SOX9 chromatin traces

**Paper:** Liang-Fu Chen et al., “Structural elements promote architectural stripe formation and facilitate ultra-long-range gene regulation at a human disease locus,” *Molecular Cell* 83, 1446–1461.e6. DOI: [10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009).

**Dataset:** [4DN experiment set 4DNESNIOLISN](https://data.4dnucleome.org/experiment-set-replicates/4DNESNIOLISN), “Chromatin tracing of Sox9 in CNCC.”

## Data

These are experimental 3D chromatin traces from human H9 embryonic stem cells differentiated to cranial neural crest cells, with CRISPR deletion of the CTCF-binding site at E1.35. The method is ORCA/multiplexed-FISH chromatin tracing (ChrTracer3 localization), with two biological replicates and one technical replicate each. The GRCh38 target is the approximately 4 Mb SOX9 locus on chr17; localized targets are 5 kb genomic intervals, generally spaced about 50 kb apart. Coordinates are published microscopy coordinates in nanometers.

The two FOF-CT v0.1 DNA-spot/trace core CSV files contain **3,565 variable-length single-chromatin traces and 152,063 spots**:

| File | Replicate | Size | Traces | Spots |
|---|---|---:|---:|---:|
| `4DNFIKB7G5HE.csv` | biological 1, technical 1 | 6,151,719 bytes | 1,675 | 71,856 |
| `4DNFI93ME446.csv` | biological 2, technical 1 | 6,843,167 bytes | 1,890 | 80,207 |

The spot-quality, target-region BED, and oligo FASTA companions are not needed for conversion and are not downloaded.

## What the notebook does

`notebook.py` downloads the two CSV files into `data/` (12.99 MB total), skipping existing files after checking their sizes and MD5 checksums. It parses the commented FOF-CT header, groups rows by `Trace_ID`, and writes one Arrow IPC file per trace into `out/`.

Each output contains:

- `x`, `y`, `z` (`float64`): coordinates unchanged, in nm;
- `chr` (`string`): copied from `Chrom`;
- `coord` (`int64`): genomic interval start copied from `Chrom_Start`, in bp.

Output names preserve both the source accession and trace ID, for example `4DNFIKB7G5HE_trace_1.arrow`. Set `MAX_STRUCTURES` near the top to a positive integer for a trial run, or leave it as `None` for all traces. A new run removes old `.arrow` files from `out/` first.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete notebook:
uv run notebook.py
```

The full run produces 3,565 Arrow files (9.5 MiB of file contents, plus filesystem overhead). Traces contain 1–67 spots in replicate 1 and 1–75 in replicate 2. Missing localizations remain missing; no positions are imputed, no spot-quality filtering is applied, and even single-spot traces are exported. The notebook reads every result back to verify its schema and row count and reports coordinate ranges.
