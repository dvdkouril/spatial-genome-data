# Mali et al. (2025) Drosophila chromosome-X conformations

**Paper:** Samira Mali, Igor S. Tolokh, Elizabeth Cross, and Alexey V. Onufriev, “Quantifying conformational heterogeneity of 3D genome organization in fruit fly,” *PLOS ONE* 20(7), e0326927 (2025). DOI: [10.1371/journal.pone.0326927](https://doi.org/10.1371/journal.pone.0326927).

**Data:** [github.com/Onufriev-Lab/hi-c_model_validation](https://github.com/Onufriev-Lab/hi-c_model_validation), pinned to commit `ff95c3f31a62293c1287e5f83fa819885b2d8ee9`.

The repository contains 170 single-timestep VTF snapshots of TAD-resolution Langevin-dynamics models, reused from Tolokh et al. (2023), in ten sets under `Conformations_Tolokh_2023/`. Each snapshot represents the euchromatic chromosome X of female *Drosophila melanogaster* with 184 variable-size beads. A bead represents two paired homologous TADs; the average TAD/bin size used in the analysis is 118,020 bp. CIS/TRANS and other tags in filenames identify model conditions.

## Download and output

`notebook.py` uses one GitHub tree request to discover the VTFs and downloads only the source README and selected snapshots. All 170 VTFs total **4,155,850 bytes (about 4.16 MB)**; with the README and manifest the download is about 4.22 MB. Files are cached under `data/` with their repository paths, and complete existing files are skipped. The movie, figures, analysis scripts, and CSV results are not downloaded.

Each snapshot becomes `out/<set>__<frame-and-model-tags>.arrow`, written with `pyarrow.ipc.new_file`. Columns are:

- `x`, `y`, `z`: float64 coordinates copied unchanged from the VTF `timestep ordered` block;
- `chr`: string, `X` for every bead;
- `bead_id`: int64, the zero-based local VTF coordinate-row index.

Source path/commit, set, frame, model ID, bead semantics, and unit/position caveats are stored as Arrow schema metadata. The notebook reads every output back and validates its schema, 184 rows, finite coordinates, bead order, chromosome labels, and metadata. With `MAX_STRUCTURES = None`, it writes all 170 files (31,280 beads). Set this variable near the top to a small integer for a trial run.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

- **`coord` is omitted.** No exact TAD start/end table, chromosome offset, or genome assembly is supplied. The documented 118,020 bp value is an average used in distance calculations, so multiplying bead IDs by it would create unsupported genomic coordinates.
- The VTFs do not explicitly declare coordinate units. The associated papers express model lengths in micrometres, so these appear to be micrometre-scale simulation coordinates; no unit conversion is attempted.
- The Methods describes ten sets of 18 structures, but the deposit has 170 VTFs rather than 180: sets 1, 3, 5, and 6 contain 17 each, sets 9 and 10 contain 15 each, and the other sets contain 18. The notebook converts the files actually present and does not infer missing conformations.
- One source file is only 11.3 KB rather than about 24.5 KB because its coordinates use shorter decimal text. It still contains all 184 beads.
- The CSVs contain distance/heterogeneity statistics, not more structures. `Data/LamSites_bID_0.txt` contains bead radii/lamina flags, not genomic intervals.

A full validation run produced 170 Arrow files with 184 rows each and global coordinate ranges x `[47.9742, 52.0105]`, y `[47.9725, 52.0158]`, and z `[47.955, 51.9802]`.
