# Cheng et al. (2021) X-chromosome chromatin traces

**Paper:** Yubao Cheng, Miao Liu, Mengwei Hu & Siyuan Wang, “TAD-like single-cell domain structures exist on both active and inactive X chromosomes and persist under epigenetic perturbations,” *Genome Biology* 22, 288 (2021). DOI: [10.1186/s13059-021-02523-8](https://doi.org/10.1186/s13059-021-02523-8).

**Data:** [Authors' GenomeBiology2021 page](https://campuspress.yale.edu/wanglab/GenomeBiology2021); identical archive on [Zenodo](https://doi.org/10.5281/zenodo.5548147).

The structures are chromatin-tracing observations (multiplexed sequential DNA FISH) of single active-X (Xa) and inactive-X (Xi) copies in female human IMR-90 and hTERT-RPE-1 cells under nine control/perturbation conditions. The package has 18 MATLAB files and **4,450 structures** in total. Every trace represents one 840 kb hg18 chrX region as 28 consecutive 30 kb target segments, with measured 3D segment centers in micrometers:

- Main region, chrX:76,800,000–77,640,000: `5Aza`, `amanitin`, `DMOG`, `GSK126`, `IMR90_Control`, `RPE1_Control`, and `TSA_NaBu`.
- Closed region, chrX:8,280,000–9,120,000: `IMR90_Control_NewClosedTAD`.
- Open region, chrX:100,040,000–100,880,000: `IMR90_Control_NewOpenTAD`.

## Notebook and outputs

The notebook downloads `CodesAndDataPackage.zip` (**3,110,332 bytes**, about 3.0 MiB) into `data/`, reusing a checksum-verified cached copy. It reads the MATLAB structs directly from the ZIP; the bundled analysis scripts need not be run.

With the default `MAX_STRUCTURES = None`, it converts every struct into one `out/<condition>_<Xa|Xi>_<model>.arrow` file, written with `pyarrow.ipc.new_file`. The 4,450 outputs occupy about **19.1 MB** and contain:

- `x`, `y`, `z`: float64 micrometer coordinates, unchanged where detected;
- `chr`: `chrX` for all rows;
- `coord`: int64 hg18 start of each 30 kb segment;
- `r`: original uint8 detection flag (`1` observed, `0` missing), retained as an extra column.

Each file has 28 rows (124,600 rows overall). In this run, 111,595 rows were observed and 13,005 were missing. Arrow schema metadata records the condition, chromosome state, source member, 1-based model index, region, assembly, units, and provenance.

Set `MAX_STRUCTURES` near the top of `notebook.py` to a small integer for a trial. The notebook reads back every selected output and validates its schema, row count, positions, detection flags, nulls, and finite observed coordinates.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, SciPy, NumPy, and PyArrow are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

The `.mat` files contain segment indices, not base-pair positions. `chr` and `coord` are therefore derived from the three regions and 28-by-30-kb layout explicitly stated in the paper; `coord` is a **segment start**, not a measured center or an assembly-lifted position. No lift-over or spatial rescaling is performed.

For `r = 0`, source x/y/z values are zero-filled placeholders. They become Arrow nulls rather than false observations at the origin; the genomic `coord` remains available. Consumers should ignore null coordinates or select `r = 1`. All deposited traces are converted, including those below the detection thresholds used for particular analyses in the paper. A model index identifies position within its source struct array, not a persistent cell identifier across files.
