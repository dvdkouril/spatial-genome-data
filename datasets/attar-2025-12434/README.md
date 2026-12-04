# Attar et al. (2025) chromatin snapshots

**Paper:** Ali Göktuğ Attar et al., “Peripheral heterochromatin tethering is required for chromatin-based nuclear mechanical response,” *Nucleic Acids Research* 53(15), gkaf763 (2025). DOI: [10.1093/nar/gkaf763](https://doi.org/10.1093/nar/gkaf763).

**Data:** [Zenodo record 15889204](https://zenodo.org/records/15889204) (`Attar_etal_2025.tar.gz`, 40,602,029,594 bytes / 40.6 GB).

## Data and conversion

The study uses coarse-grained LAMMPS molecular-dynamics models of mouse nuclei. Eight chromosomes contain 6,002 beads each; chromosome 1 and chromosome 2 compartment profiles each occur in four copies. Each bead represents 40 kb, and the coordinate unit is 1 σ, approximately 150 nm. The source snapshots also contain a 15,000-bead nuclear lamina.

The notebook converts all ten **DoubleTether/DoubleCross** replicates (`r1`–`r10`). Each `data.pulled` file is one stretched-nucleus snapshot at timestep 200,000, with 63,016 total atoms. Conversion omits the 15,000 lamina beads and retains 48,016 chromatin beads per snapshot.

The whole 40.6 GB archive is not downloaded. Zenodo supports HTTP ranges, but gzip tar members must be decompressed sequentially from the start. The notebook therefore downloads only the first **64 MiB** (67,108,864 bytes) into `data/`; this prefix contains the ten complete DoubleCross snapshots. Existing complete prefix files are reused. This is a deliberately scoped conversion, not an inventory or conversion of every structure elsewhere in the large archive.

## Output

Ten `out/DoubleTether_DoubleCross_r<N>.arrow` files are written with `pyarrow.ipc.new_file`. My run produced 48,016 rows and 4,132,522 bytes per file. Columns are:

- `x`, `y`, `z` (`float64`): published coordinates, unchanged;
- `chr` (`string`) and `coord` (`int64`): chromosome labels and model genomic starts;
- `chain_id`, `atom_id`, `bead_index`, `molecule_id`, and `atom_type`: copy-specific chain and source identifiers.

Rows are sorted by source atom ID to restore chain order. Every Arrow file is read back and validated. `MAX_STRUCTURES = None` near the top converts all ten snapshots; set it to a small positive integer for a trial.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

- **Model positions, not reference alignments:** the paper states 40 kb per bead, and the authors' generator puts chromosome 1 profiles in chains 1–4 and chromosome 2 profiles in chains 5–8. The notebook therefore sets `coord = bead_index × 40,000`, from 0 to 240,040,000 bp. These are idealized 240 Mb models based on mouse chromosome 1/2 compartments, not positions aligned to mm9/mm10; the model length need not match real chromosome lengths. `chain_id` distinguishes otherwise duplicated chromosome labels.
- Coordinates remain in LAMMPS σ units (approximately 150 nm). Periodic image flags are not applied.
- Only chromatin is exported; the lamina and other simulation conditions are not.
- `xyz_change1.csv` files are excluded. The authors' analysis code shows that they contain nucleus-wide radial/deformation summaries over time, not bead x/y/z structures.
- Other snapshots and trajectories in the archive remain unconverted. Extending coverage requires a larger sequential prefix (or a separately supplied full archive) and broader member selection.
