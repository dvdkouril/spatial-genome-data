# CSynth example structures

**Paper:** Stephen Todd et al., “CSynth: an interactive modelling and visualization tool for 3D chromatin structure,” *Bioinformatics* 37(7), 951–955 (2021; published online 2020). DOI: [10.1093/bioinformatics/btaa757](https://doi.org/10.1093/bioinformatics/btaa757).

**Dataset:** <https://csynth.org/examples>

## Data

The linked interactive Example 1 contains two saved 3D models of the mouse (*Mus musculus*) alpha-globin locus on `chr11`. CSynth models chromatin from erythroid and embryonic stem-cell Tri-C data; the current loader names these particular files **Red** and **White**. Each has 1,200 beads. The viewer assigns 250 bp per bead over the inferred extent `chr11:32,001,350–32,301,350`. (The example's separately downloadable contact matrices are at 4-kb resolution.)

Examples 2–4 load contact matrices and model interactively rather than loading saved coordinates. Example 5 shows non-genomic virus geometry. This conversion therefore covers the two saved genomic structures loaded by the linked examples, not the contact-matrix ZIP downloads.

## Downloads

`notebook.py` downloads these resources into `data/`, skipping existing files:

- `orient_red.xyz`: 37,324 bytes
- `orient_white.xyz`: 37,326 bytes
- `loadrsse.js`: 3,213 bytes, for the start, resolution, and bead count
- `genes.bed`: 491 bytes, to validate the chromosome annotation

Total: 78,354 bytes (about 77 KiB).

## Output

`out/orient_red.arrow` and `out/orient_white.arrow` are Arrow IPC files, one per model, each with 1,200 rows and these columns:

- `x`, `y`, `z` (`float64`): coordinates exactly as published
- `chr` (`string`): `chr11`
- `coord` (`int64`): bead start in bp, calculated as `32,001,350 + 250 * point_index`

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run non-interactively:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts both models. Set it to `1` for a quick trial. Downloads and outputs stay beside the notebook in the git-ignored `data/` and `out/` directories.

## Caveats

- The XYZ files do not contain chromosome, genomic positions, coordinate units, or cell-type labels. Genomic metadata comes from the active viewer loader and BED annotations. The genome assembly is not explicitly stated there.
- The examples page discusses erythroid and ES models, but the current loader labels the two coordinate files only Red and White. The output filenames retain those labels without assigning a cell type to either file.
- Coordinates are not centered, rescaled, rotated, or unit-converted. Each `coord` is an inferred interval start, not a bead midpoint.
