# Wu et al. single-cell Micro-C structures

**Paper:** Honggui Wu, Jiankun Zhang, Longzhi Tan, and Xiaoliang Sunney Xie, “Single-cell Micro-C profiles 3D genome structures at high resolution and characterizes multi-enhancer hubs,” *Nature Genetics* (2025). [DOI: 10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)  
**Data:** [NCBI GEO GSE279479](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE279479).

## Data

Human GM12878 lymphoblastoid cells, single-cell Micro-C with 600U MNase titration. Diploid structures were generated with **hickit v0.1.1** against **hg38**. The deposit is expected to hold **2,628 `.3dg.txt` models**: 1,314 standard and 1,314 corresponding `.clean` models, evenly divided among 5-, 10-, and 20-kb resolutions. There are 96 cells and numbered replicate structures; the first archive contains five replicates per resolution in both variants.

The source is tab-separated hickit text (`chromosome`, genomic start, `x`, `y`, `z`). Standard files have chromosome-length and model-unit comments; clean files usually have no header. Coordinates are copied without scaling, centering, or smoothing.

## Download and output

The notebook avoids GEO's 51-GB aggregate TAR and downloads the **96 per-cell `tar.gz` archives**, totaling **50.82 GiB** (about 403–658 MiB each). These archives also contain contacts, HIC/mcool matrices, and bigWigs; only `.3dg.txt` members are read, directly from the tar stream. Downloads and `model_manifest.json` go in `data/`.

By default, an archive is deleted after all its Arrow outputs exist. Set `KEEP_ARCHIVES = True` to retain originals. Partially processed archives are kept for resumption. Complete cached outputs and expected byte sizes are reused.

Each model becomes `out/<GSM>_<cell>_<resolution>_<replicate>[.clean].arrow`, written with `pyarrow.ipc.new_file`:

- `x`, `y`, `z`: float64, exactly the published model coordinates;
- `chr`: string, preserving labels such as `chr1a`/`chr1b` and `chr1(mat)`/`chr1(pat)`;
- `coord`: int64, genomic bead start in bp (hg38).

## Run

For a small trial, first set `MAX_STRUCTURES = 2` near the top of `notebook.py`; the default `None` requests all structures. Then:

```sh
uvx marimo edit --sandbox notebook.py
# or execute the notebook:
uv run notebook.py
```

## Caveats

An unrestricted run transfers all 50.82 GiB and creates **many tens of GiB of uncompressed Arrow files**, so it needs substantially more than 20 GB of free output space. Conversion is streamed to limit memory and cached archive use, not total output size. The 2,628-model inventory was established by inspection; the test conversion does not independently enumerate all 96 archives. The notebook's final full-run checklist reports the actual output count.

A two-model test of the first standard/clean pair produced 606,210 and 570,960 rows, respectively. Both had all 46 haplotype chromosome labels, non-null `chr`/`coord`/XYZ values, and readable Arrow schemas. Different models can have very different coordinate ranges; this is retained rather than normalized.
