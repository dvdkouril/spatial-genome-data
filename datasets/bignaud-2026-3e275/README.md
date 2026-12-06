# Bignaud et al. PAK_P3 infection time-course structures

**Paper:** Amaury Bignaud et al., “Bacteriophage PAK_P3 genome structuration and dynamics during infection of *Pseudomonas aeruginosa* reveal specific interaction patterns,” *Science Advances* (2026). DOI: [10.1126/sciadv.aef2512](https://doi.org/10.1126/sciadv.aef2512).

**Data:** [Zenodo 10.5281/zenodo.17529627](https://doi.org/10.5281/zenodo.17529627), CC BY 4.0.

The seven convertible structures are Hi-C–inferred PASTIS-NB/3D Genome Builder consensus models at 0, 3, 5, 7, 10, 13, and 16 minutes after phage addition. Each contains beads for the *Pseudomonas aeruginosa* strain PAK host chromosome (`LR657304.1`, 6,395,872 bp) and bacteriophage PAK_P3 (`NC_022970.1`, 88,097 bp). The nominal modeling resolution is 1 kb. These are single time-point models, not simulation trajectories or ensembles.

## Download and output

The notebook queries the Zenodo record and downloads only `PAKP3_T{0,3,5,7,10,13,16}.pdb` into `data/`, plus the small record JSON. The seven PDBs total **3,358,615 bytes (3.36 MB)**. Existing files are reused after size and MD5 validation. The rest of the approximately 699 MB deposit—27 bigWig tracks, 15 MCool matrices, and two BED tables—is not needed or downloaded.

Each PDB becomes `out/PAKP3_T<time>.arrow`, written with `pyarrow.ipc.new_file`. The test run produced seven files with **5,591–5,816 rows each** (39,986 beads in total). Columns are:

- `x`, `y`, `z`: float64, unchanged from the fixed-width PDB ATOM fields;
- `chr`: string, `LR657304.1` for chain A/C01 or `NC_022970.1` for chain B/C02.

Schema metadata records the source DOI, time point, chain mapping, and nominal resolution. The notebook reopens every output, checks its schema and finite coordinates, and reports row counts, coordinate ranges, and the first three rows.

`MAX_STRUCTURES` near the top defaults to `None` (all seven). Set it to a small non-negative integer to convert only the first time points.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Inputs and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

**`coord` is intentionally absent.** Although the chromosome identities and nominal 1-kb resolution are known, exact retained-bead positions are not recoverable from the published PDBs. The 3D Genome Builder workflow filters low-count bins, interpolates gaps, removes uncovered ends and outlier beads, and the authors' PDB postprocessor discards original bin indices. The full references imply 6,396 host bins plus 89 phage bins, but the cleaned models contain only 5,591–5,816 total beads. Consequently, `coord = 1000 * row_index` would be wrong wherever bins were removed. Recovering exact positions would require the authors' pre-cleaning PDB or retained-bin mask.

Coordinates are exported as published. The deposit does not declare physical model units, so no ångström conversion is assumed. The chromosome mapping follows the authors' [reference FASTA and analysis scripts](https://github.com/mmarbout/PAK_P3_infection_analysis); the constant PDB `resSeq` value is not used as a genomic coordinate.
