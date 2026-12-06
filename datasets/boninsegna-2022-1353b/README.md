# Boninsegna et al. (2022) HFF genome structures

**Paper:** Lorenzo Boninsegna et al., “Integrative genome modeling platform reveals essentiality of rare contact events in 3D genome organizations,” *Nature Methods* 19, 938–949 (2022). DOI: [10.1038/s41592-022-01527-x](https://doi.org/10.1038/s41592-022-01527-x).

**Data:** [Zenodo 6540731](https://doi.org/10.5281/zenodo.6540731).

The deposit contains 1,000 genome-wide Integrative Genome Modeling (IGM) conformations of male human foreskin fibroblasts (HFF), generated with Hi-C, lamin B1 DamID, 3D HIPMap FISH, and single-cell SPRITE data. Each model has 29,838 beads representing hg38 200-kb bins. Both homologs of each autosome are present; X and Y each have one copy.

## What the notebook does

- Downloads only `HFF_1000struct_HDSF.hss` (360,573,524 bytes, about 344 MiB) into `data/`. Existing files are reused after size and MD5 checks. The modeling inputs are not needed and are not downloaded.
- Reads `/coordinates` in `(bead, model, xyz)` order and maps numeric chromosome indices through `/genome/chroms`, yielding `chr1`–`chr22`, `chrX`, and `chrY`.
- Writes one Arrow IPC file per model: `out/HFF_HDSF_0000.arrow` through `out/HFF_HDSF_0999.arrow` when converting all models. Each file has 29,838 rows and these columns:
  - `x`, `y`, `z` (`float64`): source float32 coordinates, unchanged apart from the exact type conversion;
  - `chr` (`string`): chromosome name;
  - `coord` (`int64`): 0-based genomic bin start in bp;
  - `copy` (`int64`): homolog/copy ID, needed because autosomal homologs share `chr` and `coord`.
- Stores model ID, assembly, and provenance in Arrow schema metadata, then reads every selected output back and checks all values against the HSS source.

The full run produces 1,000 files, 29,838,000 rows, and 1,447,074,000 bytes (about 1.35 GiB) of Arrow output. Reading the source coordinates requires about 342 MiB of memory, plus conversion overhead. `MAX_STRUCTURES` near the top defaults to `None` (all models); set it to a small positive integer for a trial run.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or 3.13 and `uv` are required. Marimo, PyArrow, NumPy, and h5py are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

Coordinate units are not explicitly labeled in the HSS metadata, so no rescaling is attempted. `coord` is the start of a nominal 200,000-bp bin, not its midpoint. The four-digit IDs in output filenames are zero-based model indices, not biological cell identifiers.
