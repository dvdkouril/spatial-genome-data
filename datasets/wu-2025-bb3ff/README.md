# Wu et al. (2025) single-cell Micro-C structures

**Paper:** Honggui Wu, Jiankun Zhang, Longzhi Tan, and Xiaoliang Sunney Xie, “Single-cell Micro-C profiles 3D genome structures at high resolution and characterizes multi-enhancer hubs,” *Nature Genetics* 57, 1777–1786 (2025). DOI: [10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6).

**Data:** [NCBI GEO GSE279732](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE279732), the 200 U MNase subset of the study.

## Data and conversion

The dataset contains **96 human GM12878 lymphoblastoid single cells**, assayed with single-cell Micro-C (scMicro-C). Hickit reconstructions are aligned to **hg38**. Each cell archive contains **30 structures**: five models at each of **20, 10, and 5 kb** resolution, in raw and clean variants, for **2,880 structures** in total.

The notebook downloads the required per-cell `*_processed.tar.gz` archives into `data/`, reusing existing files. Individual archives are roughly 444–714 MiB; the first, used by a two-structure trial, is 510,635,589 bytes (487 MiB). A full download is about **56.6 GB (52.7 GiB)**. The notebook does not download the combined series tar or extract the archives' contact maps, valid-pair files, and bigWig.

Each selected `.3dg.gz` member becomes one `out/<cell>_<resolution>_<model>[.clean].arrow` file, written with `pyarrow.ipc.new_file`. Columns are:

- `x`, `y`, `z`: float64 coordinates, unchanged from the source;
- `chr`: source chromosome/haplotype label;
- `coord`: int64 zero-based genomic bin start in bp (bin width is the model resolution).

GEO sample, cell, assembly, resolution, model, raw/clean status, source member, and raw source headers are saved as Arrow schema metadata. Existing outputs are reused and validated.

`MAX_STRUCTURES` near the top defaults to `None` (all structures). Set it to `2` for a quick raw-plus-clean trial in cell 1. A complete run needs substantial time and output space in addition to the approximately 56.6 GB of downloads. A two-structure, 10 kb trial produced 606,210 raw rows (25.1 MB Arrow) and 595,298 clean rows (27.0 MB Arrow).

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, PyArrow, and NumPy are declared inline. Downloads and outputs stay beside the notebook in the git-ignored `data/` and `out/` directories.

## Caveats

- Raw labels (`chr1a`/`chr1b`) and clean labels (`chr1(mat)`/`chr1(pat)`) are retained as published; no equivalence between the two naming schemes is inferred.
- Clean files filter bins, so their genomic positions need not be contiguous. Raw and clean coordinates also have different scales and are not normalized or compared.
- Raw files include chromosome lengths and a numeric `#unit` header, but GEO does not state its physical meaning. Both are preserved; no nanometer conversion is assumed.
- The notebook reports nonfinite coordinates rather than silently changing them. Both trial outputs had none and contained 46 chromosome/haplotype labels.
