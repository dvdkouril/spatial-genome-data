# Tan et al. 2023 — mouse cerebellum 3D genomes

- Paper: **Lifelong restructuring of 3D genome architecture in cerebellar granule cells**
- DOI: [10.1126/science.adh3253](https://doi.org/10.1126/science.adh3253)
- Input link: [BioProject PRJNA933352](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA933352), whose processed data are in [GEO GSE246785](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE246785)
- Data: diploid single-cell 3D genome structures from mouse cerebellum, generated with Dip-C/Pop-C/vDip-C and hickit; genome assembly **mm10**.

## What is converted

The notebook defaults to all **1,871 one-megabase models**: 935 female and 936 male. Each `.3dg` file is one single-cell structure. The default downloads are the two GEO archives below (159,708,597 bytes total, about 160 MB):

- `GSE246785_mouse.3d_model_female.1m.tar.gz` — 80,435,907 bytes
- `GSE246785_mouse.3d_model_male.1m.tar.gz` — 79,272,690 bytes

The series also offers the mouse models at 200 kb, 50 kb, and 20 kb, plus cleaned 20 kb variants. Add their keys from `ARCHIVE_SPECS` to `SELECTED_ARCHIVES` to convert them. All ten model archives total 17.35 GB compressed and would need much more space as Arrow, so higher resolutions should first be tried with `MAX_STRUCTURES` set to a small integer. No human `3d_model` coordinate archives are listed in this GEO series; its human files are contacts and other derived products.

## Output and validation

`out/<source-name>.arrow` contains one structure per Apache Arrow IPC file. Columns are:

- `x`, `y`, `z` (float64): published coordinates, unchanged;
- `chr` (string): chromosome without the hickit `a`/`b` homolog suffix;
- `coord` (int64): genomic bin start in bp;
- `haplotype` (string): `pat` or `mat`.

Schema metadata records the source file, sex, resolution, `#unit`, and header chromosome lengths. The default full run produced **1,871 files, 9,778,742 rows, and 472,002,782 bytes**. Every female model has 5,266 rows and every male model 5,187. Across all outputs, coordinate ranges are x `[-10.375166, 10.504073]`, y `[-10.727192, 10.478351]`, and z `[-10.690454, 10.545033]`. The notebook reads every output back and checks its schema, row count, nulls, finite coordinates, and genomic bin alignment.

## Run

```sh
uv run notebook.py                    # download if needed, convert, validate
uvx marimo edit --sandbox notebook.py # inspect or edit interactively
```

Downloads and outputs go to `data/` and `out/` beside the notebook and are git-ignored. Complete cached archives are reused. Set `MAX_STRUCTURES = 4` near the top for a quick trial; `None` converts all models in the selected archives.

## Caveats

- Coordinates remain in hickit's model coordinate system. `#unit` is a model distance scale, not a documented physical unit; the optional Dip-C rescaling is **not** applied.
- `coord` is a bin start (including zero), not a base-pair midpoint or bin end. The bin width is in `resolution_bp` metadata.
- Hickit `a`/`b` means paternal/maternal. Following the Dip-C project's conversion convention, unsuffixed male X and Y are maternal and paternal respectively.
- Higher-resolution and clean files are alternative versions of models, not additional independent biological samples. No source chromosome lengths or XYZ values are modified by this converter.
