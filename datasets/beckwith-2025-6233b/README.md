# Beckwith et al. (2025) DNA traces

**Paper:** K. S. Beckwith et al., “Nanoscale 3D DNA tracing in non-denatured cells resolves the Cohesin-dependent loop architecture of the genome in situ,” *Nature Communications* 16, 6673 (2025). DOI: [10.1038/s41467-025-61689-y](https://doi.org/10.1038/s41467-025-61689-y).

**Data:** [figshare 27613239, version 2](https://doi.org/10.6084/m9.figshare.27613239).

The deposit contains experimentally measured 3D DNA traces from human RPE1 and HeLa Kyoto cells, including denaturing/non-denaturing FISH comparisons and acute RAD21, CTCF, or WAPL depletion experiments. Coordinates come from Gaussian fits to imaged DNA loci. There are **154,756 single-cell traces with 3,910,241 loci** in total. Traces contain 10–30 points across roughly 0.1–1.8 Mb genomic regions; locus spacing is irregular and there is no single genomic resolution.

| Source table | Traces | Locus rows |
| --- | ---: | ---: |
| Denaturing/non-denaturing comparison | 36,277 | 902,469 |
| Combined RPE1/HeLa Kyoto perturbation data | 118,479 | 3,007,772 |

## Download and outputs

The notebook downloads only `looptrace_experimental_data.zip` into `data/`: **278,547,456 bytes (265.7 MiB)**. Its two nested gzip CSVs are about 786.7 MB uncompressed and are streamed without extraction. Size and MD5 are checked, and an existing verified download is reused. `Source_data.zip` is omitted because it holds derived distances, contacts, scaling measurements, and statistics rather than additional coordinate tables.

A full run writes **154,756 files**, one `out/<trace-name>.arrow` per trace, using `pyarrow.ipc.new_file`. The local run's files total 741.8 MB; filesystem allocation can be larger for this many small files. Each file has:

- `x`, `y`, `z`: float64, unchanged global spot coordinates in nm;
- `chr`: string chromosome name;
- `coord`: int64 hg38 genomic position in bp, rounded to the nearest integer;
- `g_pos`: float64, the original fractional source position, retained to avoid losing precision.

Cell type, experiment, imaging field, region, trace/source-row identity, locus names, units, assembly, and provenance are stored in Arrow schema metadata. All rows have `chr` and `coord`.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, pandas, NumPy, and PyArrow are declared inline. `MAX_STRUCTURES = None` near the top converts everything; set a positive integer for a trial. Trial selection alternates between the two tables so both parsing paths are tested. Lowering the limit does not remove outputs from earlier runs.

## Caveats

The comparison CSV has explicit trace IDs. The combined CSV does not: after sorting by its preserved unnamed row-index column, each `Dp001` row starts a new trace. The notebook validates this reconstruction and uses the first source-row number in output names. Source `g_pos` is generally non-integer; `coord` uses NumPy `rint` (nearest bp, ties to even), while `g_pos` preserves the published value. Genomic spacings and locus sets vary by region and experiment, so consumers should not infer a fixed bead resolution.
