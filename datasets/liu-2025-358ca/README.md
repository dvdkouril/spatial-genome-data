# Liu et al. (2025) single-cell chromatin traces

**Paper:** Miao Liu et al., “Tracing the evolution of single-cell 3D genomes in Kras-driven cancers,” *Nature Genetics* 57, 3075–3087 (2025). DOI: [10.1038/s41588-025-02297-w](https://doi.org/10.1038/s41588-025-02297-w).

**Data:** [4DN publication e83173f7-95e4-40ad-9748-e13b2a518fc6](https://data.4dnucleome.org/publications/e83173f7-95e4-40ad-9748-e13b2a518fc6/#expsets-table).

The data are multiplexed-FISH chromatin traces from mouse (*Mus musculus*) lung and pancreatic tissue, cancer models, and cell lines. Coordinates are single-cell FOF-CT DNA-spot/trace localizations, not fitted polymer ensembles. The assembly is mm10/GRCm38 and XYZ units are microns.

There are **29 CSVs in 22 experiment sets**, containing **1,182,597 chromosome traces and 16,899,953 detected spots**. Each trace belongs to one cell and one chromosome and contains 2–49 detected spots (6–49 in the standard files). There are:

- 24 standard files: 791,063 traces over 473 TADs on the 19 autosomes. Genomic intervals vary from 100 kb to 5.12 Mb.
- Five fine-scale lung files: 391,534 traces over 30 targeted regions, with 5–20 kb genomic intervals and an additional `GeneName` field.

The remaining publication experiment set is Hi-C/raw sequencing and is excluded because it has no 3D coordinates.

## What the notebook does

- Uses a checked-in manifest of immutable 4DN accessions and public S3 `open_data_url` locations. It downloads only the source CSVs needed for the requested number of structures into `data/`; valid cached files are skipped. The complete download is **1,604,736,292 bytes (1.49 GiB)**. Individual files range from 219,385 to 564,737,121 bytes. Size and MD5 are checked.
- Parses the `##columns=` declarations, resolves fields by name, and handles both the standard and `GeneName` layouts. Records are streamed by `(Dataset ID, FOVid, CellID, Trace_ID)` rather than loading a whole CSV.
- Writes one Arrow IPC file per trace with `pyarrow.ipc.new_file`, named `out/<4DN-accession>__trace-<Trace_ID>.arrow`.
- Writes `x`, `y`, `z` (float64, unchanged), `chr` (string), and `coord` (int64, the genomic start in bp), followed by `chrom_end`, `spot_id`, and, for fine-scale files, `gene_name`. Trace, cell, FOV, dataset, source, assembly, and unit information are stored in Arrow schema metadata.
- Reads back three examples per processed source, verifies schemas, row counts, values, and finite coordinates, and previews beads.

**Scale warning:** `MAX_STRUCTURES = None` in the notebook means all **1,182,597 output files**. A full conversion may therefore take substantial time and filesystem inodes even though the input is only 1.49 GiB. Set `MAX_STRUCTURES` to 100 or 500 for a trial. Sources are ordered so a 500-trace trial exercises both CSV layouts.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Inputs and outputs stay beside the notebook in the git-ignored `data/` and `out/` directories.

## Verification run

With `MAX_STRUCTURES = 500`, the notebook wrote 500 files (343 standard and 157 fine-scale) containing 5,759 spots, with 7–37 spots per file. All 500 outputs were then read back and checked. Their XYZ ranges were x = 1.559735–165.0, y = 2.20181–165.0, and z = 0.05592001–11.2 microns. `chr` and `coord` were populated for every row. The committed setting is restored to `None`.

## Caveats

Undetected loci are absent in the source and are **not imputed**; source row order is retained. A trace is one chromosome, not a whole-cell genome—use the metadata to relate traces from the same cell. Chromosome capitalization is copied as published (`chr…` in standard files and `Chr…` in fine-scale files). `coord` is the start of each variable-width interval, not its midpoint. No coordinate scaling or centering is applied. The fine-scale source can contain non-printing control characters in `Dataset ID`; these are preserved in metadata and do not affect output names.
