# Le et al. 2026 ORCA structures

**Paper:** Derek J. Le et al., “Single-cell 3D genome imaging shows super-enhancer hubs are rare, nonspecific, and neither necessary nor sufficient for transcriptional bursting,” *Cell Genomics* 6, 101331 (2026).  
**DOI:** https://doi.org/10.1016/j.xgen.2026.101331  
**Dataset:** “ORCA data for mESC super-enhancers,” https://doi.org/10.5281/zenodo.21014658

## Data and conversion

The deposit contains mouse embryonic stem-cell measurements made with Optical Reconstruction of Chromatin Architecture (ORCA). Three 4DN FOF-CT v1.0 tables provide measured XYZ positions for targeted super-enhancer regions on two alleles in individual cells. Positions use the **mm10** assembly and **microns**; almost all target intervals are **15 kb** (a few have end minus start equal to 14,999 bp, retained as published).

The notebook converts all **42,242 source traces** and **6,178,147 spots** when `MAX_STRUCTURES = None`: 10,737 WT-E14 traces, 28,059 perturbation traces, and 3,446 RNA–DNA traces. Each file in `out/` is one source trace, named with its experiment, `Trace_ID`, `Cell_ID`, and `Allele_ID`.

Each Arrow IPC file has:

- `x`, `y`, `z` (`float64`): unchanged published micron coordinates.
- `chr` (`string`) and `coord` (`int64`): chromosome and interval start in bp.
- `chrom_end`, `trace_id`, `cell_id`, `allele_id`, and `spot_id`: source interval end and identifying fields.
- Schema metadata recording the DOIs, source table, assembly, units, and trace identifiers.

A trace commonly includes multiple separately targeted, non-contiguous loci rather than one continuous 15 kb-resolution polymer. Missing detections remain missing, duplicate measurements remain duplicated, and no quality filter or coordinate transformation is applied. Do not interpret straight-line connections between successive rows as a continuous chromosome chain. The cell and quality CSVs remain unused inside the source ZIP.

## Download and run

The notebook downloads the deposit README and **FOF-CT_spot_tables.zip** only: **371,438,751 bytes (354.2 MiB)** for the ZIP, plus 1.3 KiB. The three core CSVs total about **562.2 MiB uncompressed** but are streamed directly from the ZIP, not extracted. Existing downloads are verified by size and MD5. Outputs go to `out/`; `data/` and `out/` are git-ignored.

```sh
uvx marimo edit --sandbox notebook.py
# or run the complete conversion non-interactively:
uv run notebook.py
```

For a quick trial, set `MAX_STRUCTURES = 6` near the top. Restore `None` to convert the full deposit. A limited run leaves any outputs from earlier runs in place. The full output is about **600 MiB** in 42,242 files. Arrow ranges across all three experiments are approximately x 2.748–219.132, y 2.748–219.132, and z 0.293–10.322 microns.
