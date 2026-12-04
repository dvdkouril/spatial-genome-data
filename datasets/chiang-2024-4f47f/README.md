# Chiang et al. (2024) HiP-HoP chromosome 19 configuration

**Paper:** Michael Chiang et al., “Genome-wide chromosome architecture prediction reveals biophysical principles underlying gene structure,” *Cell Genomics* (2024). DOI: [10.1016/j.xgen.2024.100698](https://doi.org/10.1016/j.xgen.2024.100698).

**Data:** [Edinburgh DataShare, 10.7488/ds/7821](https://doi.org/10.7488/ds/7821).

The deposit contains simulation code and figure data for HiP-HoP coarse-grained polymer models of human genome organisation. Its one coordinate configuration is a LAMMPS snapshot of GM12878 chromosome 19 (hg19), saved at timestep 115,000. The model has 59,129 chromatin beads at 1 kb resolution plus 10,000 non-genomic transcription-factor particles. The code README describes the configuration as the example's initial chromatin fibre; this is one configuration, not the paper's full simulation ensemble.

## What the notebook does

- Downloads `code.tar.gz` (152,879,305 bytes, about 145.8 MiB) and the deposit README (1,706 bytes) into `data/`. Complete cached files are skipped. Only the LAMMPS configuration and its bead map are read, directly from the tar archive; simulation software is not built or run.
- Matches each atom ID to `bead-list_GM12878_hg19_chr_19_0-59128983_run_1.dat`, retains the 59,129 mapped chromatin atoms, and excludes the 10,000 protein particles.
- Writes `out/GM12878_hg19_chr_19_0-59128983_run_1.arrow` using `pyarrow.ipc.new_file`, with `x`, `y`, `z` (float64), `chr` (string, always `chr19`), and `coord` (int64). `coord` contains genomic **start** positions 0 through 59,128,000 bp in 1 kb steps, derived from the source's bead midpoints by subtracting 500 bp. The last bead ends at 59,128,983 bp and is therefore 983 bp long.
- Records source, assembly, timestep, coordinate convention, and excluded-particle counts in Arrow schema metadata; reads the result back and validates its schema, mapping, coordinate ranges, and sample rows.

`MAX_STRUCTURES` near the top defaults to `None` (all configurations found; currently one). Set it to a small integer for a trial run.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

Coordinates are copied as published in reduced Lennard-Jones units, without physical-unit conversion or unwrapping. They are wrapped in a periodic box spanning −52 to +52 on each axis. The LAMMPS image flags would unwrap them as `x + 104*ix`, `y + 104*iy`, and `z + 104*iz`; these flags are not included in the Arrow output because the required coordinate columns preserve the published values.

The figure archives were inspected and contain contact matrices, microscopy images, and tabular analysis data, not further 3D coordinate files. The deposit README also links to the external 3DGene database for additional gene-structure snapshots; that separate resource is outside this deposit and is not downloaded here.
