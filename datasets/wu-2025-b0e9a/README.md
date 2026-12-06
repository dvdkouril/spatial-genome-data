# Wu et al. 2025 — GSE279583

**Paper:** Wu et al., “Single-cell Micro-C profiles 3D genome structures at high resolution and characterizes multi-enhancer hubs.” *Nature Genetics* 57, 1777–1786 (2025). [DOI: 10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)

**Data:** [GSE279583](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE279583), the 800 U MNase subset of the study.

## What is here

Homo sapiens GM12878 lymphoblastoid cells, assayed by single-cell Micro-C and modeled with hickit v0.1.1 against hg38. GEO has 96 per-cell archives (`GSM8576413`–`GSM8576508`). The inspected archive contains 30 haplotype-resolved structures: five random-seed replicates at 5, 10, and 20 kb, each in original and `dip-c clean3` variants. That layout implies up to 2,880 structures across 96 cells; the notebook discovers actual archive members rather than assuming this count.

The individual downloads total **274.9 GB** (0.677–6.434 GB per archive; seven exceed 5 GB). The notebook downloads the small GEO manifest and selected individual archives, not the 274.9 GB aggregate TAR. Archives are cached in `data/`. Structures are streamed directly from each TAR.GZ without extracting FASTQ, contact, bigWig, `.hic`, or `.mcool` data.

## Outputs

One Arrow IPC file per structure in `out/`, named by GSM, cell, resolution, replicate, and variant. Each has:

- `x`, `y`, `z`: float64 coordinates, unchanged from the source;
- `chr`: string chromosome/homolog label;
- `coord`: int64 genomic bin start in bp.

Original files have chromosome-length headers and labels such as `chr1a`/`chr1b`; cleaned files have no headers and use `chr1(mat)`/`chr1(pat)`. Labels are preserved verbatim. Source order, all available beads, filenames, resolution, replicate, and variant are retained; provenance is also in Arrow schema metadata.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute once:
uv run notebook.py
```

The default `CELL_IDS = None` and `MAX_STRUCTURES = None` select the full deposit. For a small trial, set:

```python
CELL_IDS = [4]          # smallest archive, 0.677 GB
MAX_STRUCTURES = 2      # original and clean 10 kb replicate 1
```

A full run needs 274.9 GB of archive storage plus Arrow outputs and network transfer. Optionally set `DELETE_ARCHIVES_AFTER_CONVERSION = True` to bound archive storage; outputs and cached completed archives are reused otherwise. Seven individual archives exceed 5 GB.

## Caveats and validation

- Coordinate units are not declared in the 3DG files. Original and cleaned variants also pass through different processing/rescaling steps, so they remain separate outputs; no alignment or unit conversion is attempted.
- Cleaning removes beads. The test cell's original 10 kb replicate had 606,210 beads versus 594,536 in its cleaned variant; both had 46 haplotagged chromosomes, no null/nonfinite coordinates, and complete `chr` and `coord`.
- GEO's textual supplementary-file descriptions omit some models. Archive member listings are therefore authoritative.
- Only the two structures above were converted during validation, not the entire 275 GB deposit. Both were checked by reading the resulting IPC files, and a second notebook run successfully reused them.
