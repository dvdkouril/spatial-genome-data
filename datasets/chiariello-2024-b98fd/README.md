# Chiariello et al. (2024) DDX58 polymer structures

**Paper:** Andrea M. Chiariello et al., “Multiscale modelling of chromatin 4D organization in SARS-CoV-2 infected cells,” *Nature Communications* 15, 4014 (2024). DOI: [10.1038/s41467-024-48370-6](https://doi.org/10.1038/s41467-024-48370-6).

**Dataset:** [Supplementary Data 1 on PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC11091192/bin/41467_2024_48370_MOESM4_ESM.zip). The notebook downloads the [publisher's copy](https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-024-48370-6/MediaObjects/41467_2024_48370_MOESM4_ESM.zip) of the same ZIP because the supplied PMC URL currently returns 404.

The data are coarse-grained molecular-dynamics models of the human DDX58 locus in ACE2-expressing A549 cells: 1,200 Mock structures and 1,200 structures 24 hours after SARS-CoV-2 infection. The hybrid polymer model combines chromatin-binding proteins and loop extrusion, calibrated with Hi-C and CTCF data. Each structure has 800 beads at 500 bp genomic resolution. This supplement contains DDX58 only, not the IFIT or chromosome 11 models described in the paper.

## Download and output

The ZIP is 43,204,950 bytes (41.2 MiB). It contains two Excel Binary Workbooks (`.xlsb`), together 43,582,902 bytes uncompressed. Each workbook has 960,000 coordinate rows. The archive and extracted workbooks are stored under `data/`; downloads and extractions already present and matching the expected checksum are reused.

The notebook splits every workbook by its `Structure Index` and writes **2,400 Arrow IPC files**, one per structure:

```text
out/DDX58_Mock_0000.arrow          ... out/DDX58_Mock_1199.arrow
out/DDX58_SARS-CoV-2_0000.arrow    ... out/DDX58_SARS-CoV-2_1199.arrow
```

Each file has 800 rows and non-null columns `x`, `y`, `z` (float64, unchanged from the workbook), `chr` (string), and `coord` (int64, genomic start in bp). Source condition, model index, workbook, assembly, and mapping are also stored as Arrow schema metadata. A full conversion is about 82.9 MB of Arrow files. `MAX_STRUCTURES` near the top defaults to `None` (all models); set it to a positive integer for a trial run.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, PyArrow, and pyxlsb are declared inline. The notebook reads back every output and validates its schema, row count, finite coordinates, chromosome, and coordinate sequence.

## Genomic mapping caveat

The paper specifies the model locus as **hg19 chr9:32,300,000-32,700,000** and 500 bp per bead. It also says the 900-bead simulation has 50 inert flanking beads added on each side. The workbooks contain exactly 800 beads, matching the 400 kb core interval, so the notebook interprets them as core-only structures and assigns:

```text
chr   = chr9
coord = 32,300,000 + 500 * zero_based_bead_index
```

Thus starts run from 32,300,000 through 32,699,500 bp. **The workbooks do not explicitly document removal of the flanking tails**, so reviewers should check this otherwise exact interval/bead-count match against the authors' simulation configuration if precise genomic alignment matters.

The XYZ columns have no unit labels. The paper estimates the DDX58 model length scale σ at about 30 nm, but it does not define how the workbook numbers were scaled; this notebook therefore preserves them without a unit conversion. Structures unavailable in this deposit (IFIT and chromosome 11) are not inferred or generated.
