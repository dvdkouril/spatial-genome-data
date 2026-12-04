# Wang et al. (2025) Tensor-FLAMINGO structures

**Paper:** Wang et al., “Tensor-FLAMINGO unravels the complexity of single-cell spatial architectures of genomes at high-resolution,” *Nature Communications* (2025). DOI: [10.1038/s41467-025-58674-w](https://doi.org/10.1038/s41467-025-58674-w).

**Data:** [Supplementary Data 4 on PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC11986053/bin/41467_2025_58674_MOESM4_ESM.xlsx) (`41467_2025_58674_MOESM4_ESM.xlsx`), the paper's source-data workbook. It contains 33 human Tensor-FLAMINGO coordinate predictions:

- **Figure1:** 14 GM12878 Dip-C single-cell models of chromosome 21 at **10 kb resolution**. Each has 3,310–3,431 coordinate rows and a one-based source `Bin` ID.
- **Figure3:** 19 K562 models associated with the STORM benchmark at **30 kb resolution**. Each has 63 coordinate rows. The paper places this benchmark in chr21:29,372,390–31,322,257.

The remaining worksheets hold supporting statistics, contact calls, interactions, and methylation results rather than XYZ structures.

## Download and outputs

The notebook downloads the 43,265,818-byte (43.3 MB) workbook into `data/` and checks its size and SHA-256. The supplied PMC alias returned 404 during preparation, so the notebook downloads the identical file from [Nature's static supplement host](https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-025-58674-w/MediaObjects/41467_2025_58674_MOESM4_ESM.xlsx). A complete cached workbook is skipped.

It writes one `out/<worksheet>_<block-number>_<model>.arrow` IPC file per selected structure using `pyarrow.ipc.new_file`:

- Every file has unchanged `x`, `y`, `z` (float64) and `chr = "chr21"` (string).
- Figure1 files also have `coord` (int64), the genomic bin start in bp, and `source_bin` (int64). The authors' pipeline code verifies that bins are one-based (`floor(position / resolution) + 1`), so `coord = (source_bin - 1) * 10000`.
- Figure3 files instead have zero-based `bead_index` (int64) recording worksheet row order.

Arrow schema metadata retains the worksheet title, model label, source columns, experiment, resolution, and mapping caveat. The block number makes filenames unique even though Figure1's last block repeats the label `Cell4`.

`MAX_STRUCTURES` near the top defaults to `None` (all 33); use a small positive integer for a trial.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, NumPy, openpyxl, and PyArrow are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook. The notebook reads every Arrow file back and validates its schema, row count, finite coordinates, and genomic mapping.

## Caveats

Coordinate units are not specified, so coordinates are not rescaled or rotated. Figure1 bin IDs are not fully consecutive; the notebook preserves the supplied IDs rather than filling missing bins. The workbook does not label a genome assembly.

Figure3 supplies no bin IDs or per-bead positions. Its chromosome and benchmark interval come from the paper, but the workbook does not say which 63 bins its rows represent, so they cannot be mapped unambiguously to that interval. Therefore `coord` is deliberately absent; `bead_index` is **row order, not a genomic position**.
