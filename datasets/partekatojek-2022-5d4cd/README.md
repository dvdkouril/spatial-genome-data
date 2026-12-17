# ChromoLooping iPALM structures

**Paper:** Parteka-Tojek et al., “Super-resolution visualization of chromatin loop folding in human lymphoblastoid cells using interferometric photoactivated localization microscopy.” *Scientific Reports* 12, 8582 (2022). DOI: [10.1038/s41598-022-12568-9](https://doi.org/10.1038/s41598-022-12568-9).

**Dataset:** <https://github.com/SFGLab/ChromoLooping/tree/main/data>

## Data and output

The deposit contains 13 final, single-image 3D reconstructions of the same approximately 33.3 kb locus in human GM12878 lymphoblastoid cells (hg19 `chr14`). Oligopaint FISH and interferometric photoactivated localization microscopy (iPALM) supplied the measured points; a travelling-salesman path and cubic-spline interpolation produced the models. Images 4, 5, 7, 8, 10, 11, 12, 14, 17, 20, 21, 23, and 25 each have 3,331 beads. The nominal bead spacing is 10 bp, while the reported experimental genomic resolution is 120–300 bp and localization precision is about 4–22 nm.

The notebook downloads only the PDBs in `data/3d_models`, using an immutable GitHub commit. Every file is 336,421 bytes, for **4,373,473 bytes (4.37 MB)** total. Downloads are cached in this folder's `data/` directory.

It writes `out/image<ID>_smooth3331.arrow`, one Apache Arrow IPC file per model, with 3,331 rows and these columns:

- `x`, `y`, `z` (`float64`): published coordinates, unchanged, in **nm**;
- `chr` (`string`): `chr14`;
- `coord` (`int64`): 1-based hg19 genomic start of each nominal 10-bp bin.

The PDBs have no genomic annotations. `coord` is reconstructed from the paper's 10 bp/bead statement and Figure 3's mappings of bead 1000 to `chr14:23,026,030` and bead 2331 to `chr14:23,039,340`:

```text
coord = 23,016,040 + 10 × (PDB residue sequence number − 1)
```

Thus the starts run from 23,016,040 (bead 1) to 23,049,340 (bead 3331). This is a paper-derived mapping, not per-bead genomic evidence in the source files. Interpolated beads are also not independent measurements.

Raw localization files and `data/example_image21` are excluded: the latter contains demonstration inputs/intermediates and a 3,400-bead example of image 21, whereas the authors identify the 13 files in `data/3d_models` as the complete final model set.

## Run

```sh
uv run notebook.py
```

For interactive editing:

```sh
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts all 13 models. Set it to a small integer for a quicker trial; this also limits downloads. Existing complete downloads are reused, and outputs are written to `out/` alongside the notebook.
