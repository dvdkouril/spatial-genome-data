# Meng et al. (2021) Si-C structures

**Paper:** Luming Meng, Chenxi Wang, Yi Shi, and Qiong Luo, “Si-C is a method for inferring super-resolution intact genome structure from single-cell Hi-C data,” *Nature Communications* 12, 4369 (2021). DOI: [10.1038/s41467-021-24662-z](https://doi.org/10.1038/s41467-021-24662-z).

**Data:** [TheMengLab/Si-C_3D_structure](https://github.com/TheMengLab/Si-C_3D_structure), commit `b848c3152b06e1dbf5c773f2b6fd4c2348e83821`.

## Data

Si-C models inferred from single-cell Hi-C for eight G1-phase haploid mouse embryonic stem cells (*Mus musculus*). Each bead represents a genomic bin. The deposit contains **498 structures**:

- Cell 1: 18 replicas at each of 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, and 1024 kb.
- Cell 1: 20 replicas at each of 20, 40, 80, 160, 320, 640, and 1280 kb.
- Cells 1–8: 20 replicas per cell at 10 kb (160 structures).

There are 462 PDB-like text files and 36 tar-gzip archives; each archive contains one PDB-like model. Downloading everything uses **4.985 GB** for the source files, plus space for the Arrow results. A small GitHub tree inventory is also cached.

## What the notebook produces

`notebook.py` downloads the selected sources into `data/source/`, skips files already present with the expected byte size, and writes one `out/cellN_Rkb_conf_replicaK.arrow` file per structure with `pyarrow.ipc.new_file`.

The verified full run produced **498 Arrow files (5.745 GB)** containing **142,141,732 beads**. Individual structures have 2,068–2,633,789 rows, depending on resolution.

Every output has `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). Coordinates are unchanged from the source. `coord` is the zero-based genomic bin start, `(source_bin_index - 1) × resolution`. Cell, replica, resolution, source path, commit, and interpretation notes are stored in Arrow schema metadata. The notebook checks source serials, chromosome/bin ordering, per-chromosome bead counts, output schemas, row counts, finite values, and coordinate ranges.

`MAX_STRUCTURES` near the top defaults to `None` (all 498). Set it to a small integer for a trial. Note that a trial beginning at the smallest numeric resolution downloads the large 1 kb archives first.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Inputs and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

The model repository's README is blank. Chromosome decoding (`a`–`s` = `chr1`–`chr19`, `t` = `chrX`), mm10 interpretation, and the genomic start calculation are recovered from the companion Si-C source-code ordering and rounded chromosome lengths. The bead-count convention is `floor(rounded_length / resolution) + 1`; this can create a nominal terminal bin beyond the exact chromosome end. These mappings should be reviewed if exact reference-interval semantics matter.

The PDB-like files overflow nominal fixed-width fields: large bin indices and coordinates can lack separating spaces, and atom serials wrap from 999999 to 0. The notebook therefore uses an anchored row grammar, not a strict PDB reader. Coordinate units are unspecified, so no ångström or other unit conversion is applied.

The paper discusses 20-replica ensembles and 100 kb structures, but this deposit does not contain every mentioned ensemble: several cell-1 resolutions have 18 replicas, cells 2–8 have only 10 kb models, and there is no 100 kb directory. The notebook converts the deposited structures only.
