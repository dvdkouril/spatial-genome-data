# Devos et al. 2024 — pyHiM small dataset

**Paper:** Xavier Devos et al., *pyHiM: a new open-source, multi-platform software package for spatial genomics based on multiplexed DNA-FISH imaging*, Genome Biology 25, 47 (2024). [DOI: 10.1186/s13059-024-03178-x](https://doi.org/10.1186/s13059-024-03178-x)

**Data:** [OSF pyHiM_small_dataset](https://osf.io/6egdc/), under [pyHiM](https://osf.io/ct73n/). The only downloadable file is `test_dataset.zip`.

## Data and conversion

The deposit is a small 3D DNA-FISH imaging test dataset acquired with Qudi-HiM and processed with pyHiM. It contains six TIFF stacks and an Astropy ECSV localization table. The table has **6,919 detections**, **25 barcode IDs**, and one ROI (`ROI # = 5`). All rows have `CellID # = 0`. The organism, genomic locus, and genomic resolution are not specified in this deposit.

There are **no assembled chromatin traces** in the table: no trace IDs or genomic barcode map are supplied. The notebook therefore exports one ROI-level 3D localization point cloud, rather than claiming that every detection is a structure or inventing traces by clustering. All repeat detections are retained in source order.

The notebook produces:

- `out/roi_5_localizations.arrow`: 6,919 rows; `x`, `y`, `z` are float64 coordinates copied unchanged from `xcentroid`, `ycentroid`, `zcentroid`.
- `barcode`, `detection_id`, `roi`, `cell_id`, `buid`, and zero-based `source_row` preserve detection identities and grouping.
- `chr` and `coord` are **absent**, because barcode IDs cannot be mapped to chromosomes or base-pair positions from the supplied files.

Observed coordinate ranges are x = 4.52364063–2044.26941, y = 1.68455029–2047.84009, and z = 6.42323923–20.9464359. These are raw source-table units, not micrometers. The pinned pyHiM v0.9.1 parameters document 0.1 µm/pixel in XY and a 0.5 µm binned Z step (0.25 µm × `zBinning = 2`); these factors are metadata only and are **not applied**.

## Downloads and running

From this directory:

```sh
uvx marimo edit --sandbox notebook.py
# or run the complete conversion non-interactively:
uv run notebook.py
```

The notebook downloads into `data/`, skips valid cached files, and verifies sizes and SHA-256 checksums:

- `test_dataset.zip`: **398,880,155 bytes** (about 380 MiB), from the OSF storage URL. The TIFFs remain inside the ZIP and are not extracted or processed.
- `pyhim-v0.9.1-parameters.json`: **3,843 bytes**, from the paper's pyHiM release, pinned to commit `0755221cc53ecdca04bf20f803781a7fb8eb1c10`.

Outputs are written to `out/`. `MAX_STRUCTURES = None` converts all ROI point clouds (one here); set it to an integer to limit trial runs without subsampling detections. The test run wrote and read back one 723,242-byte Arrow IPC file.

## Caveats / next steps

- The output is a **localization point cloud, not a genome model or sequential chromatin trace**. Consecutive rows are not inferred polymer connectivity.
- `CellID # = 0` is unassigned/background in pyHiM, not a validated single-cell trace. Assembled traces would require running pyHiM segmentation and trace-building steps, which would create derived analysis results.
- A barcode-to-locus table is needed before adding `chr` or genomic `coord`. Reviewers should also confirm whether a downstream visualization should apply the documented pixel scales.
