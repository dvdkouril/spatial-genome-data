# Chen et al. (2023): SOX9 chromatin traces

- **Paper:** “Structural elements promote architectural stripe formation and facilitate ultra-long-range gene regulation at a human disease locus”
- **DOI:** [10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009)
- **Dataset:** [4DN experiment set 4DNESL3FF6MP](https://data.4dnucleome.org/experiment-set-replicates/4DNESL3FF6MP)

## Data

ORCA/multiplexed-FISH chromatin tracing of the SOX9 locus in wild-type, undifferentiated H9 human embryonic stem cells. The deposit contains 1,225 incomplete single-chromatin traces (`Trace_ID`) with 63,033 localized DNA spots in total. All are on GRCh38 chr17. There are 78 observed 5 kb target loci spanning 70,070,319–74,022,321 bp, sampled at approximately 50 kb steps. Individual traces contain 1–78 detected loci. XYZ values are spot centres in nanometres, not base-pair-resolution polymer atoms.

## Download and output

The notebook downloads only `4DNFI2979QSV.csv`, the FOF-CT v0.1 DNA-spot/trace core table, into `data/` (5,365,571 bytes, approximately 5.1 MiB; MD5 `1392d95ca2b7fa881d665429a15133b5`). It uses 4DN's public S3 object URL because the portal `@@download` endpoint returned HTTP 403 during testing. The spot-quality CSV, target BED, and oligo FASTA are not needed.

With the default `MAX_STRUCTURES = None`, it writes 1,225 files named `out/trace_0001.arrow` through `out/trace_1225.arrow`, one per trace. Each Apache Arrow IPC file has:

| column | type | source |
|---|---|---|
| `x`, `y`, `z` | float64 | `X`, `Y`, `Z`, unchanged and in nm |
| `chr` | string | `Chrom` |
| `coord` | int64 | `Chrom_Start`, the target interval start in bp |

Rows are ordered by genomic start. Arrow schema metadata retains the Trace_ID, source accession, paper DOI, assembly (`GRCh38`), and coordinate unit (`XYZ_unit=nm`). Set `MAX_STRUCTURES` near the top of the notebook to a small integer for a quicker trial.

## Run

```sh
cd datasets/chen-2023-e53d3
uv run notebook.py                    # download and convert
uvx marimo edit --sandbox notebook.py # inspect/edit interactively
```

Both `data/` and `out/` are git-ignored. Valid cached downloads are reused, and output files are replaced atomically.

## Caveats

The experiment description mentions 80 sequential steps, but only 78 distinct loci occur in this core table. Most loci are missing from any given trace. The converter retains only detected observations and does not interpolate missing beads. Consequently, output files represent incomplete imaging traces, including two files with one row each. `coord` is the 5 kb interval start, not its centre; `Chrom_End` and the separate quality measurements are not included in the Arrow schema.
