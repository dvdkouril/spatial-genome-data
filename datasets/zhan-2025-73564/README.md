# Zhan et al. H1 and HFF IGM genome populations

**Paper:** Yuxiang Zhan, Asli Yildirim, Lorenzo Boninsegna, and Frank Alber, “Unveiling the role of chromosome structure morphology on gene function through chromosome conformation analysis,” *Genome Biology* 26, 30 (2025). [DOI: 10.1186/s13059-024-03472-8](https://doi.org/10.1186/s13059-024-03472-8)  
**Data:** [Zenodo 10.5281/zenodo.7563402](https://doi.org/10.5281/zenodo.7563402) (GPL-3.0-or-later).

The deposit contains human **H1-hESC embryonic stem-cell** and **HFFc6 fibroblast** genome populations generated with the Integrated Genome Modeling (IGM) platform from ensemble Hi-C data. Each population has **10,000 diploid whole-genome structures**. Every structure has **29,838 beads at 200-kb resolution**, indexed on **hg38**. The paper specifies nanometre model units (approximately 118 nm bead radii).

## Download and output

The notebook downloads and MD5-checks both source files into `data/`, resuming interrupted downloads and reusing complete cached files:

- `H1_igm-model.hss`: 3,585,648,500 bytes;
- `HFF_igm-model.hss`: 3,585,680,004 bytes.

The total download is **7.17 GB (6.68 GiB)**. The HDF5 coordinate arrays are `(bead, model, xyz)` float32 arrays. A bead-by-selected-model slab is read once per source to avoid rescanning the native chunks for every model.

Each model becomes `out/H1_model_NNNNN.arrow` or `out/HFF_model_NNNNN.arrow`, written with `pyarrow.ipc.new_file`. Columns are:

- `x`, `y`, `z`: float64, numerically unchanged from the published float32 values, in nm;
- `chr`: string chromosome name;
- `coord`: int64 zero-based genomic interval start in bp;
- `copy`: int8 IGM homolog identifier (0 or 1), needed because autosomal homologs share `chr` and `coord`.

Chromosome names use the authoritative `/genome/chroms[/index/chrom]` mapping. This gives standard `chrX` and `chrY` names; the separate `/index/chromstr` array unusually labels those beads `chr23` and `chr24`. The source configuration specifies one X and one Y copy, so sex chromosomes occur only in copy 0 while autosomes have copies 0 and 1.

Schema metadata records the source, zero-based model index, hg38 assembly, 200-kb resolution, and coordinate units. A complete conversion produces **20,000 files, 29,838 rows each**, approximately **24.8 GB** of Arrow output. With the sources retained, allow about **32 GB free disk** and roughly **5 GiB free RAM** per source during conversion. Existing Arrow files are reused; after changing the conversion code, remove affected outputs to regenerate them.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

`MAX_STRUCTURES_PER_SOURCE = None` near the top converts all 20,000 models. Set it to `1` for a quick trial of model zero from each population (two files, about 1.24 MB each), or `0` to skip downloads and conversion.

## Checks and caveats

The trial run converted and reopened H1 and HFF model 0. Both had 29,838 rows, valid schemas, finite coordinates, and filled `chr`, `coord`, and `copy`. H1 model 0 coordinate ranges were x = −4857.27…4854.10, y = −4830.62…4858.91, z = −4865.51…4849.25 nm; HFF model 0 ranges were x = −7694.24…7685.45, y = −6331.68…6337.25, z = −2328.44…2329.31 nm. Spot checks matched the source coordinates exactly, including H1 bead 0 at `chr1:0`, copy 0.

The complete 20,000-model conversion was **not** run during preparation because of its output size; only the two-model trial was executed. The default is restored to full conversion. The notebook handles the complete population without list-based rows or a single 596,760,000-row table, but a reviewer running it should check the disk and memory requirements above. Coordinates are not rescaled or centered.
