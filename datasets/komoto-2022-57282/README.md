# Komoto et al. (2022) chromosome structures

**Paper:** Komoto T, Fujii M, Awazu A. “Epigenetic-structural changes in X chromosomes promote Xic pairing during early differentiation of mouse embryonic stem cells.” **Biophysics and Physicobiology** (2022). DOI: [10.2142/biophysico.bppb-v19.0018](https://doi.org/10.2142/biophysico.bppb-v19.0018).

**Source:** [PMC Supplementary Table ZIP](https://pmc.ncbi.nlm.nih.gov/articles/PMC9174021/bin/19_e190018_Supplementary_Table.zip), with [Europe PMC's supplementary-files API](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC9174021/supplementaryFiles) as a download fallback.

## Data

Mouse embryonic stem (ES) cells and cells two days after differentiation onset; genomic positions are **mm9**. Ten CSVs contain 20 independently inferred chromosome structures each (chr1–chr19 and chrX), for **200 structures**:

- S1–S4: 160 Hi-C-derived PASTIS MDS2, NMDS, PM1, and PM2 chromosome models, at 40-kb bead resolution.
- S5: 40 coarse-grained basic blob-chain models with variable genomic intervals (approximately 0.1–10 Mbp in the paper), not simulation time-series snapshots.

The PMC table ZIP is **13,507,367 bytes** (about 37.4 MB uncompressed). If PMC presents a browser challenge, the fallback downloads a **16,373,683-byte** bundle containing figures, a PDF, and the identical nested table ZIP, then extracts just that ZIP. Downloads and caches stay in `data/`; existing verified files are reused.

## Notebook and outputs

`notebook.py` documents the source format, parses all CSVs, and writes one Arrow IPC file per chromosome structure into `out/`. Each file contains exactly:

- `x`, `y`, `z`: float64, published coordinates in **micrometres**, without scaling or centering;
- `chr`: string chromosome name;
- `coord`: int64 genomic interval start in bp.

The default `MAX_STRUCTURES = None` converts all 200. Set it to a positive integer for a smaller trial. A full run wrote **200 files, 530,413 rows, and 22,243,432 bytes**; structures contain **33–4,930 rows**. Every output is read back and its schema, source coordinates, genomic positions, and missing-value counts are checked.

## Caveats

- Each chromosome was fitted independently. These are 200 chromosome traces, not ten complete nuclear configurations in a shared coordinate frame.
- There are **28,870 rows with source `nan,nan,nan`**. They remain in place with null x/y/z, preserving genomic order without inventing coordinates.
- S5b row `chr. 9-19` has the invalid source interval `3.75E+11`. Its XYZ and `chr9` annotation are retained, but its `coord` is null. This is the only null `coord`; all other positions are filled.
- The CSV unit label is mangled as `(_m)`. The paper's analysis specifies μm, so values are treated as micrometres without conversion.

## Run

```sh
uv run notebook.py
# or, to edit interactively:
uvx marimo edit --sandbox notebook.py
```
