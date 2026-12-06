# Chowdhury et al. (2025): ec3D structures

**Paper:** “Reconstructing the three-dimensional architecture of extrachromosomal DNA with ec3D.” Nature Communications. DOI: [10.1038/s41467-025-67614-7](https://doi.org/10.1038/s41467-025-67614-7).

**Dataset:** [Source Data ZIP](https://pmc.ncbi.nlm.nih.gov/articles/PMC12830899/bin/41467_2025_67614_MOESM16_ESM.zip) (the notebook falls back to the publisher's mirror if PMC returns 404).

## Data

The ZIP contains 12 XLSX source-data workbooks. Two genomically indexed consensus structures are in `Source data Supplementary Figure 14.xlsx`:

- **GBM39:** 251 beads for an EGFR-containing extrachromosomal DNA (ecDNA) model.
- **GBM39HSR:** 251 beads for the isogenic, intrachromosomal EGFR amplification (homogeneously staining region).

These are human glioblastoma-cell models reconstructed with **ec3D from Hi-C at 5-kb resolution**. XYZ values are the published model coordinates; their physical units are not specified. The Supplementary Figure 11 XYZ table is excluded because it contains time-indexed microscopy clique centroids, not genomic loci.

## Downloads and outputs

The notebook downloads into `data/`:

- `41467_2025_67614_MOESM16_ESM.zip`: 4,362,908 bytes (4.36 MB).
- `41467_2025_67614_MOESM6_ESM.xlsx` (Supplementary Data 4): 9,718 bytes.

Only the 2.08-MB Supplementary Figure 14 workbook is extracted. Existing downloads are reused. Outputs are written to `out/GBM39.arrow` and `out/GBM39HSR.arrow` as Arrow IPC files with `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64 bin start in bp). Set `MAX_STRUCTURES` near the top to a small integer for a trial run; `None` converts both.

Run non-interactively:

```sh
uv run notebook.py
```

Or edit in a sandbox:

```sh
uvx marimo edit --sandbox notebook.py
```

## Genomic-position mapping and caveats

The XYZ workbook does not itself include genomic positions. The notebook joins it to the ordered segment annotation in Supplementary Data 4. For both samples, the paper gives three forward **hg38 chr7** segments. Following ec3D's own binning code, segment endpoints are rounded to the nearest 5 kb, yielding 72, 91, and 88 bins (251 total):

1. chr7:54,765,000–55,125,000
2. chr7:55,155,000–55,610,000
3. chr7:55,610,000–56,050,000

Every Arrow row therefore has `chr = "chr7"` and a reconstructed 5-kb bin start in `coord`; rows retain their published order and the three segment transitions. Reviewers should verify this annotation join if a different ec3D version or binning convention is intended. The models are inferred consensus conformations, not direct experimental coordinates.
