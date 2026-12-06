# Wu et al. (2025) single-cell Micro-C structures

**Paper:** Honggui Wu et al., “Single-cell Micro-C profiles 3D genome structures at high resolution and characterizes multi-enhancer hubs.” *Nature Genetics* 57, 1777–1786 (2025). DOI: [10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6).

**Data:** [GEO GSE281150](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE281150), a SuperSeries for human GM12878 lymphoblastoid cells assayed by single-cell Micro-C. Hickit 0.1.1 generated diploid 3D models on hg38 at 5, 10, and 20 kb resolution, with up to five models per cell/resolution and standard and `.clean` variants.

## What the notebook downloads

`notebook.py` uses the small GEO file manifest and downloads only selected structures into `data/`; existing complete downloads are reused. It supports:

- **3,804 direct models** in the 1000U and SDS subseries (38.68 GB compressed total), fetched one file at a time.
- **288 per-cell processed archives** in the 200U, 600U, and 800U subseries (386.02 GB total). Only `.3dg.txt` members are read; contacts and other assay files are not extracted. Seven archives over 5 GB are skipped, leaving up to 343.47 GB of archive downloads.

The default `MAX_STRUCTURES = None` attempts every accessible model under the 5 GB single-file cap. **A full run therefore needs over 382 GB for inputs plus space for Arrow output and considerable time.** Start with `MAX_STRUCTURES = 2`. `SERIES_FILTER`, `SOURCE_NAME_GLOB`, and `INCLUDE_CELL_ARCHIVES` provide additional optional limits. No aggregate GEO TAR is downloaded.

## Output

One uncompressed Arrow IPC file per source model is written as `out/<sample>_<experiment>_<cell>_<resolution>_<model>[.clean].arrow` using `pyarrow.ipc.new_file`. Columns are:

- `x`, `y`, `z`: float64 coordinates exactly as published.
- `chr`: chromosome string.
- `coord`: int64 genomic bin start in bp (hg38).
- `haplotype`: `mat`/`pat`, or the source's `a`/`b` code.
- `end`: int64 `coord + resolution`.

Sample accession, experiment, cell, model, resolution, clean status, assembly, and source provenance are retained in filenames and Arrow schema metadata. Maternal and paternal rows remain together in each diploid model, and clean and standard models remain separate.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the notebook:
uv run notebook.py
```

A four-model smoke test converted direct clean SDS and 1000U files, a direct standard SDS file, and a standard member of a 600U archive. Outputs contained 273,170–606,210 rows, all with `chr`, `coord`, and haplotype filled.

## Caveats

- GEO does not specify coordinate units; no rescaling is performed. Standard and clean models can have different coordinate scales.
- Clean models tested use `mat`/`pat`; standard models use `a`/`b`. The notebook preserves `a`/`b` rather than guessing their parental assignment.
- Standard files may begin with `#chromosome:` comments; these are skipped. Some clean files have no header.
- GSE192759's separate **102.11 GB** structure archive exceeds the 5 GB limit and is not downloaded. Seven 800U per-cell archives (5.66–6.43 GB each) are also skipped. Thus the notebook does not convert every structure in the SuperSeries; these are the known coverage gaps to revisit with a download strategy permitted to stream larger archives.
