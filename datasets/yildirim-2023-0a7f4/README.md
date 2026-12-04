# Yildirim et al. 2023 GM12878 genome structures

**Paper:** Asli Yildirim et al., “Evaluating the role of the nuclear microenvironment in gene function by population-based modeling,” *Nature Structural & Molecular Biology* 30, 1193–1206 (2023). DOI: [10.1038/s41594-023-01036-1](https://doi.org/10.1038/s41594-023-01036-1).

**Data:** [Zenodo record 7352276](https://doi.org/10.5281/zenodo.7352276).

## What the data is

A population of **10,000 full diploid genome structures** for the human lymphoblastoid GM12878 cell line, generated with Integrated Genome Modeling (IGM). Models use the **hg38** assembly and **200-kb genomic bins** on chr1–chr22 and chrX. Each model has **30,332 beads**: 15,166 genomic bins for each of two homologous copies. Coordinates are stored as float32; a separate per-bead radius array is not part of the Arrow output.

## Download

The notebook downloads into `data/`:

- `GM12878_200kb_10000str.hss`: HDF5 coordinates, **3,645,044,413 bytes (3.40 GiB)**.
- `README.txt`: the authors' format documentation, 2,161 bytes.

Complete cached files are skipped. A new HDF5 download is checked against Zenodo's byte count and MD5. `GM12878_200kb_stfeat.txt` (4.15 MB) is not downloaded because it holds derived structural features rather than source coordinates.

## Output

`out/` receives one Arrow IPC file per selected model, named `GM12878_200kb_model_00000.arrow` through `GM12878_200kb_model_09999.arrow` for a complete run. Model numbers are zero-based indices into the source coordinate array. Every file has 30,332 rows and exactly these columns:

- `x`, `y`, `z` (`float64`): coordinates converted from the published float32 values, without rescaling.
- `chr` (`string`): from `genome/chroms[index/chrom]`.
- `coord` (`int64`): genomic bin start in bp, directly from `index/start`.

Both homologous copies and the original bead order are retained: rows 0–15,165 are all copy-0 bins and rows 15,166–30,331 are all copy-1 bins, so genomic loci intentionally occur twice. The required Arrow schema has no copy column; split at row 15,166 or consult `/index/copy` in the HDF5 if copy labels are needed.

Converting all models produces 10,000 files and requires roughly **12 GB** for Arrow output in addition to the 3.40 GiB download. Conversion uses batches of 1,000 models (about 348 MiB of coordinates per batch), rather than loading the 3.40 GiB coordinate array all at once. Because each uncompressed HDF5 chunk spans all models, a full conversion scans the source ten times; even a small trial may read most of it. Lower `MODEL_BATCH_SIZE` to reduce memory use at the cost of more scans.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the conversion:
uv run notebook.py
```

The dependency declaration selects Python 3.12 or 3.13 for h5py wheel compatibility. Set `MAX_STRUCTURES` near the top to a small integer for a trial or `None` for all 10,000. Valid existing Arrow files are reused, and new files are written atomically. Paths are resolved relative to the notebook.

## Caveats

- The deposit README does not explicitly state the coordinate unit. Values are preserved as published; their scale is consistent with the nanometer-based modeling setup, but no unit conversion is applied.
- Some final chromosome bins have rounded ends extending beyond exact chromosome lengths. `coord` uses the source start unchanged.
- The output omits radii, bin ends, and homolog copy labels to match the requested uchimata schema. Assembly, model ID, resolution, and provenance are stored as Arrow schema metadata.
