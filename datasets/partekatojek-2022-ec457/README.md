# Parteka-Tojek et al. (2022) iPALM chromatin-loop models

**Paper:** *Super-resolution visualization of chromatin loop folding in human lymphoblastoid cells using interferometric photoactivated localization microscopy*. DOI: [10.1038/s41598-022-12568-9](https://doi.org/10.1038/s41598-022-12568-9).

**Data:** [PMC supplementary archive](https://pmc.ncbi.nlm.nih.gov/articles/PMC9122977/bin/41598_2022_12568_MOESM2_ESM.zip), with the identical [Nature static-content archive](https://static-content.springer.com/esm/art%3A10.1038%2Fs41598-022-12568-9/MediaObjects/41598_2022_12568_MOESM2_ESM.zip) as a fallback.

The data are image-derived 3D chromatin-loop traces from human GM12878 lymphoblastoid cells, obtained by FISH/iPALM and reconstructed with a travelling-salesman path and spline interpolation. The target is a 33 kb region (13 kb loop plus flanks) at hg19 `chr14:23.016–23.049 Mb`.

## Structures and resolution

- `data/3d_models/`: **13 final models**, one per selected cell image, with **3,331 beads each**.
- `data/example_image21/`: **3 example traces** for image21: 124 grouped localization peaks, the same 124 peaks after TSP ordering, and a 3,400-bead smoothed trace. These are processing stages of one image, not independent cells.

The final models' beads are geometric interpolation samples, not genome bins with a fixed bp spacing. The paper reports approximately 120–300 bp genomic resolution for probe localization, but the PDB rows have no individual base-pair assignments.

## What the notebook does

It downloads the 15,759,975-byte (15.0 MiB) ZIP into `data/`, unless a valid copy is already present. The archive expands to 87.4 MB and also contains code, localization tables, distance maps, and images; the notebook reads only its 16 PDB members directly from the ZIP.

Each PDB becomes one `out/<PDB-name>.arrow` file, written with `pyarrow.ipc.new_file`. Outputs contain:

- `x`, `y`, `z`: float64 coordinates, with the published numeric values unchanged;
- `chr`: string, `chr14` for every bead because all traces image that target region;
- no `coord`: per-bead genomic starts and trace orientation are not supplied. PDB atom/residue numbers must not be interpreted as bp positions.

Source, target, and unit provenance are stored in Arrow schema metadata. The archive's code specifies 133 nm/pixel for X/Y and nm for Z, so coordinates are interpreted as **nanometres**, not converted as PDB ångströms.

`MAX_STRUCTURES` near the top defaults to `None` (all 16). Set it to a small integer for a trial; final models are selected first in numeric image order.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

Requires Python 3.12+ and `uv`; inline dependencies are marimo, NumPy, and PyArrow. Inputs and results stay in git-ignored `data/` and `out/` beside the notebook. The notebook reads every output back and validates its schema, row count, chromosome values, and finite coordinate ranges.

## Caveats

PMC may return a CAPTCHA HTML page to automated clients; the notebook detects this and uses the publisher mirror. All 16 PDBs are converted for completeness, including the image21 intermediates and its alternative 3,400-bead smoothing example. The lack of bead-to-genome mapping means the known 33 kb target interval is not artificially spread across the beads.
