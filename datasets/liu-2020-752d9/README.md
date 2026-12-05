# Liu et al. (2020) MINA chromatin traces

**Paper:** Miao Liu, Yanfang Lu, Bing Yang, et al., “Multiplexed imaging of nucleome architectures in single cells of mammalian tissue,” *Nature Communications* 11, 2907 (2020). DOI: [10.1038/s41467-020-16732-5](https://doi.org/10.1038/s41467-020-16732-5).

**Data:** [Wang Lab MINA page](https://campuspress.yale.edu/wanglab/MINA/), which links to [`Data.zip`](http://192.99.37.111/downloads/MinaData/Data.zip).

The structures are super-resolution MINA chromatin traces from E14.5 mouse fetal liver tissue (four biological replicates). `Chr.mat` has **32,606** large-scale Chr19 traces with 50 TAD-associated loci each; `5kb_res_trace.mat` has **7,212** fine-scale traces with 19 loci upstream of *Scd2*. The large-scale beads represent the central targeted 100-kb region of each TAD; the fine-scale beads represent targeted 5-kb regions. Genomic coordinates use mouse assembly **mm9**. Spatial coordinates are in **micrometres**.

## Download and output

The notebook downloads the 135,837,242-byte (129.6 MiB) `Data.zip` and the paper’s Supplementary Data 1–2 workbooks (22,352 bytes total) into `data/`. It extracts only the two tracing MAT files (56,937,773 bytes uncompressed), not the much larger segmentation, clustering, or expression files. Existing complete downloads are skipped.

It writes **39,818 Arrow IPC files** when run without a limit, one per source trace:

- `out/tad_00001.arrow` … `out/tad_32606.arrow`
- `out/scd2_5kb_00001.arrow` … `out/scd2_5kb_07212.arrow`

Each file has `x`, `y`, `z` (float64, unchanged source values in µm), `chr` (string, always `chr19`), and `coord` (int64, mm9 targeted-region start in bp). Source model index, DatasetID, FOV, numeric CellType, and detection counts are retained as Arrow schema metadata. Undetected loci (`r=0`, consistently stored as `(0,0,0)` placeholders) are filtered. Exported structures contain 10–50 measured loci for TAD traces and 5–18 for fine-scale traces; there are 1,267,605 and 68,964 retained rows, respectively. The full output is 152.8 MiB by file size (actual filesystem usage can be higher because there are many small files).

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, NumPy, SciPy, openpyxl, and PyArrow are declared inline. `MAX_STRUCTURES` near the top defaults to `None` (all traces); set it to a small integer to convert at most that many traces **from each** MAT file. Results and downloads stay in git-ignored `out/` and `data/` beside the notebook. The final cells read and validate every output and report row counts and coordinate ranges.

## Caveats

- The MAT files do not encode chromosome or base-pair positions. These are recovered from the official Supplementary Data 1–2 tables cited by the paper. For TAD traces, `coord` is the start of the central **targeted region**, not the start of the whole TAD; TAD 37’s targeted region is specially shifted downstream of *Scd2*.
- The fine-scale table has an intentional 5-kb gap between loci 5 and 6, so starts are read from the table rather than inferred by arithmetic.
- The two tracing schemes remain separate datasets. Files contain no explicit CellID; DatasetID, FOV, and source model order are the available model identifiers.
- A full run creates nearly 40,000 small files, which can be slow on some filesystems. Use `MAX_STRUCTURES` for a quick trial.
