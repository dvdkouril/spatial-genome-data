# Xu et al. (2025) single-cell 3D genome structures

**Paper:** Xu et al., “Three-dimensional genome structures of single mammalian sperm,” *Nature Communications* 16, 3805 (2025). DOI: [10.1038/s41467-025-59055-z](https://doi.org/10.1038/s41467-025-59055-z).

**Data:** [GEO GSE277040](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE277040).

The deposit contains 1,815 whole-genome models reconstructed from optimized single-cell Hi-C using hickit's force-directed graph algorithm. Beads represent nominal 20-kb genomic bins. The models are:

- **1,028 HS:** human sperm (*Homo sapiens*), GRCh38.
- **739 BJ:** mouse sperm (*Mus musculus*), GRCm38.
- **48 ESCO:** mouse embryonic stem cells, GRCm38, with maternal and paternal chromosome labels.

These are deposited candidate structures generated with different random initializations, not 1,815 distinct biological cells. The paper describes generating five models and selecting three candidates per sample.

## Download and output

The notebook downloads GEO's `filelist.txt` manifest (258,606 bytes) and the selected `.3dg.txt.gz` files directly from their GSM sample directories into `data/`. All 1,815 structure files total **7,325,027,651 bytes (6.82 GiB)**; individual files are 2.4–7.3 MiB. Complete cached files are skipped. The 11.17 GB combined tar, pairs files, and mcool contact matrices are not downloaded.

With the default settings, `out/<GSM-accession>_<model>.arrow` is written for every structure using `pyarrow.ipc.new_file`. Each uncompressed Arrow IPC file contains:

- `x`, `y`, `z`: float64 coordinates, copied unchanged.
- `chr`: string chromosome name, including `(mat)`/`(pat)` where present.
- `coord`: int64 genomic bin start in bp.

Schema metadata records the source filename and URL, GEO sample and model IDs, organism, cell type, genome assembly, and 20-kb bin size. A full run needs roughly another 10 GB for the Arrow files. Both `data/` and `out/` are git-ignored.

`MAX_STRUCTURES` near the top defaults to `None` (all structures). Set it to a small integer for a trial. `STRUCTURE_NAMES` can optionally select exact structure IDs; the three example IDs in the comment provide one model of each type.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. The notebook downloads only the selected structures, converts them, reads the Arrow files back, and validates their schemas, row counts, metadata, genomic positions, and finite coordinates.

## Caveats

Coordinate units are not specified in the source files, so no unit conversion, scaling, or centering is applied. `coord` is a bin **start**; no end position is added. The nominal 20-kb grid has gaps because unsupported particles and other omitted regions are absent from the published models; the notebook does not fill those gaps.
