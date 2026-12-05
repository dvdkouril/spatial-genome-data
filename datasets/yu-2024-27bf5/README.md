# Yu et al. 2024 — SnapFISH-IMPUTE coordinates

**Paper:** Hongyu Yu et al., “SnapFISH-IMPUTE: an imputation method for multiplexed DNA FISH data.” *Communications Biology* (2024). DOI: [10.1038/s42003-024-06428-7](https://doi.org/10.1038/s42003-024-06428-7).

**Dataset:** [https://zenodo.org/records/10088109](https://zenodo.org/records/10088109), CC BY 4.0.

## Data

Mouse multiplexed DNA FISH structures from four published subsets:

| Subset | Method / resolution | Coordinate tables | Traces per table |
|---|---|---:|---:|
| `mESC_5kb_Huang_et_al` | mESC chromatin tracing, Sox2 locus, 5 kb bins; 41 loci and both 129/CAST alleles | 4 | 2,832 |
| `mESC_25kb_Takei_et_al` | mESC DNA seqFISH+, 25 kb bins; 60 loci per chromosome region | 4 | 16,757 |
| `mESC_1Mb_Takei_et_al` | mESC DNA seqFISH+, approximately 1 Mb probe spacing | 4 | 28,292 |
| `mBCC_1Mb_Takei_et_al` | mouse-brain DNA seqFISH+, approximately 1 Mb probe spacing; excitatory neurons excluded | 3 | 21,044 observed; 19,963 per imputed table |

The tables are observed coordinates (`wnan`) and linear, cubic-spline, or SnapFISH-IMPUTE (`recover`) variants. Raw and imputed tables overlap and are not independent biological replicates. The 1 Mb tables contain 25 kb probe windows spaced about 1 Mb apart.

The notebook downloads only `data.zip` (428,534,890 bytes; 408.7 MiB) into `data/`. The ZIP holds 15 coordinate tables and four genomic annotation tables, 1.71 GB uncompressed. It is streamed without extraction.

## Output

Each contiguous `(source table, region, haploid)` trace becomes `out/<dataset>__<method>__<region>__<haploid>.arrow`, written with `pyarrow.ipc.new_file`. A complete run produces **252,494 Arrow files and 25,952,593 rows**, so allow for substantial file counts and output storage. The 41/60-locus traces are small; 1 Mb traces vary with the chromosome.

Columns are:

- `x`, `y`, `z`: `float64`, unchanged source coordinates (the archive does not state their units).
- `chr`: `string`, when the chromosome is known.
- `coord`: `int64`, genomic bin start in bp, obtained by joining `region` and `pos` to the annotation.

Blank observed coordinates are Arrow nulls, retaining their loci without imputing values. Source identifiers are retained in filenames and Arrow schema metadata.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute non-interactively:
uv run notebook.py
```

`MAX_STRUCTURES` near the top limits structures **per coordinate table**; `None` converts everything. A value of 2 is a quick test covering all 15 tables.

The validation run used `MAX_STRUCTURES = 2` and produced 30 files / 3,286 rows. Traces had 41, 60, or 177 rows; finite coordinates spanned 534.25–177,846.5 across all axes. Every sampled output had `chr` and `coord`. The committed setting is restored to `None` after the test.

## Caveats

- Numeric regions 1–19 map to `chr1`–`chr19`, and region 20 maps to `chrX` following the source seqFISH+ convention. Sox2 `129` and `CAST` are alleles of the chr3 locus.
- The raw mouse-brain table includes chrX, but its supplied annotation only covers regions 1–19. Its chrX Arrow files therefore include `chr` and omit `coord`; coordinates are not borrowed from the mESC annotation.
- The genomic assembly and coordinate units are not explicitly documented in this deposit. No unit conversion or coordinate rescaling is applied.
- Imputed tables do not all have the same missing values or trace sets: in particular, the imputed mouse-brain tables omit chrX and some traces, and the Huang `recover` table retains a small number of missing coordinates.
