# Wu et al. (2025), GSE280482

**Paper:** “Single-cell Micro-C profiles 3D genome structures at high resolution and characterizes multi-enhancer hubs.” *Nature Genetics* 57, 1777–1786 (2025). [DOI: 10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)  
**Data:** [GEO GSE280482](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE280482), the SDS-procedure subseries of the paper's data collection.

## Data and conversion

The deposit contains **1,002 haplotype-resolved, diploid whole-genome 3D models from 35 human GM12878 lymphoblastoid cells**, generated with single-cell Micro-C and hickit. The assembly is **hg38**. There are 525 original models and 477 `dip-c clean3`-filtered models, at 5, 10, and 20 kb resolution (334 files at each resolution). Original sets have five random-seed replicates per cell and resolution; some cleaned models were not deposited. This notebook covers only GSE280482, not the other subseries in GSE281150.

`notebook.py` downloads the 95 KiB GEO file catalog and the selected per-sample `.3dg.gz` files into `data/`, reusing complete cached files. It does not fetch the 31 GiB combined raw archive or the contact matrices, contact pairs, and bigWig tracks. All structure files together are **10.23 GB (9.53 GiB) compressed**; each is 3.95–19.15 MB. A full run also needs tens of GB for Arrow output.

Each source model produces `out/<name-without-.3dg.gz>.arrow`, via `pyarrow.ipc.new_file`, with:

- `x`, `y`, `z`: float64, copied without rescaling;
- `chr`: string, retaining haplotype (`chr1a`/`chr1b` in originals, `chr1(mat)`/`chr1(pat)` in clean files);
- `coord`: int64 genomic bin start in bp.

Assembly, source URL, resolution, replicate, processing variant, and any source `#unit` value are included as schema metadata. Clean files can omit genomic bins. Original files have chromosome/unit headers, while clean files have none. Coordinate units are not interpreted or standardized, so original and clean coordinate scales should not be assumed to match. No bin end is added.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete workflow:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts all 1,002 structures. Set it to a small integer for a test; the first two are an original/clean 20 kb pair. Existing files in `data/` and `out/` are git-ignored.

## Validation performed

A run with `MAX_STRUCTURES = 2` converted and read back both replicate-1, 20 kb models for cell `SDS-GM_001`:

| Model | Rows | X range | Y range | Z range |
|---|---:|---:|---:|---:|
| Original | 303,106 | −5.672555 to 4.440735 | −5.485779 to 5.524784 | −5.933196 to 5.148822 |
| Clean | 283,382 | −62.223 to 44.6623 | −48.0705 to 54.8236 | −56.2733 to 54.7971 |

Both outputs have all five required columns, finite XYZ values, genomic starts from 0 to 248,940,000 bp, and 46 chromosome/haplotype labels. The full 1,002-file conversion was not run locally because of its download and output size; remaining files use the same catalog and filename conventions but should still be spot-checked by the reviewer.
