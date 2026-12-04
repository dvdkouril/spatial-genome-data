# Wu et al. (2025), GSE278191

**Paper:** “Single-cell Micro-C profiles 3D genome structures at high resolution and characterizes multi-enhancer hubs,” *Nature Genetics* (2025). DOI: [10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)

**Data:** https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE278191

## Data and conversion

This GEO subseries contains human GM12878 lymphoblastoid single-cell Micro-C data (1000U MNase), with diploid 3D models reconstructed by hickit on hg38. There are **2,802 models from 96 cells** at **5, 10, and 20 kb**:

- 1,440 original models: five replicates per cell at each resolution (480 per resolution).
- 1,362 cleaned derivative models: 454 per resolution, with three to five replicates per cell.

The notebook downloads GEO's small `filelist.txt` manifest and then individual gzip-compressed `.3dg.txt.gz` files from each GSM supplementary directory. It avoids the 55.6 GiB series TAR and unrelated contacts, matrices, and bigWigs. All 2,802 coordinate files total **26.49 GiB**; individual files are **3.89–18.25 MiB**. Existing downloads with the expected size are reused.

For each model, `out/<source-stem>.arrow` is written using Arrow IPC. Its columns are:

- `x`, `y`, `z` (`float64`): published coordinates, unchanged;
- `chr` (`string`): `chr1`–`chr22` or `chrX`;
- `coord` (`int64`): zero-based genomic bin start in bp;
- `haplotype` (`string`): source `a`/`b` or `mat`/`pat`, retained to distinguish the two chains in a diploid model.

GEO accession, cell, resolution, replicate, original/clean status, assembly, source URL, chromosome-length headers, and the source `#unit` token are stored as Arrow schema metadata.

## Run

```sh
uv run notebook.py
# or, interactively:
uvx marimo edit --sandbox notebook.py
```

Downloads go into `data/` and results into `out/`, both beside the notebook. `MAX_STRUCTURES` near the top limits the run. It is `None` (all models) in the delivered notebook; set it to `6` to reproduce the tested original/cleaned pairs at all three resolutions for cell 001, replicate 1.

The six-model test produced six valid files and **4,119,545 rows** in total:

| Resolution | Original rows | Cleaned rows |
|---|---:|---:|
| 5 kb | 1,212,418 | 1,141,613 |
| 10 kb | 606,210 | 570,800 |
| 20 kb | 303,106 | 285,398 |

Every tested model has 23 chromosomes and two haplotype chains, split into 46 Arrow record batches. All converted files have both `chr` and `coord` filled.

## Caveats

- Coordinates are not rescaled. GEO does not define a physical coordinate unit; original `#unit` values vary by model, and cleaned files have no `#unit` header.
- Cleaned files omit genomic bins. Those bins are not imputed, and cleaned models are not merged with originals.
- Arrow IPC output is uncompressed. The six test outputs total about 182 MiB; extrapolating from these samples, a full run needs roughly **80–90 GiB for Arrow output**, plus the downloaded data, and will take substantial time. Use the limit for an initial run.
