# Girelli et al. (2020) Chromflock structures

**Paper:** Gabriele Girelli et al., “GPSeq reveals the radial organization of chromatin in the cell nucleus,” *Nature Biotechnology* 38, 1184–1193 (2020). DOI: [10.1038/s41587-020-0519-y](https://doi.org/10.1038/s41587-020-0519-y).

**Data:** [GEO GSE135882](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE135882).

The structures are putative single-cell, whole-genome models of human haploid HAP1 cells, generated with Chromflock at non-overlapping 1 Mb resolution. There are four ensembles of 10,000 structures (40,000 total), each with 3,043 beads: Hi-C only or Hi-C + GPSeq, using either all Hi-C contacts or intrachromosomal contacts only. These are models, not direct imaging measurements.

## Download and conversion

The notebook downloads the four `GSE135882_chromflock.*.zip.gz` archives, the shared metadata CSV, and the deposit README into `data/`. The archives total 2,174,447,216 bytes (2.03 GiB); metadata and README add about 7.5 KiB. Existing files with the expected sizes are skipped. One archive at a time is temporarily decompressed under `data/` so that Python can read its ZIP index, and that temporary ZIP is deleted after conversion.

It writes `out/chromflock_<ensemble>_cf_NNNNNN.arrow`, one Arrow IPC file per model. Columns are:

- `x`, `y`, `z`: float64, copied unchanged from the source;
- `chr`: string and `coord`: int64, joined by row number from the shared metadata, with `coord = start_mb * 1,000,000` (zero-based bin start in bp);
- `r`: float64, the published distance from the origin;
- `s`: float64, the published GPSeq score, only in the two `G` ensembles; source `nan` values are preserved (416 NaN beads in each inspected GPSeq model, leaving 2,627 finite scores).

Source and model identifiers, resolution, and units/assembly caveats are stored in Arrow schema metadata. Existing output files are reused; delete them to regenerate. The full run creates 40,000 files, approximately 6.53 GB (6.08 GiB) of Arrow output.

`MAX_STRUCTURES` near the top limits the number converted **from each ensemble** (`None` means all 10,000). `ENSEMBLES` can select fewer ensembles to reduce the initial download. With the limit set to 1 and all four ensembles selected, the notebook still downloads the full 2.03 GiB; select `ENSEMBLES = ("10000G",)` for a smaller trial.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. `data/` and `out/` are git-ignored.

## Caveats

- The Chromflock README does not specify coordinate units or name the reference assembly, so no coordinate rescaling or lift-over is attempted. Settings files in the related GPSeq deposits use `hg19.chr_size.HAP1.Philadelphia_corrected.txt`, and the chr1 metadata length matches hg19; the genomic positions therefore come from an HAP1/Philadelphia-translocation-corrected hg19 workflow rather than an unmodified reference.
- `chr9:22` and `chr22:9` are the HAP1 derivative chromosomes for t(9;22)(q34;q11.2), and are retained exactly rather than renamed to ordinary chromosomes.
- The other `Exp*` ZIPs and raw data in GSE135882 are GPSeq score/read data, not additional 3D structures. The paper also describes 1,000 structures at 100 kb resolution, but their coordinates are not among the GSE135882 files; this notebook converts the four deposited 1 Mb ensembles only.
