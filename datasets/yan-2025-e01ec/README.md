# Yan et al. (2025) mouse genome structures

**Paper:** Meng Yan et al., “Visualization of chromosomal reorganization induced by heterologous fusions in the mammalian nucleus,” *Nature Communications* (2025). DOI: [10.1038/s41467-024-55582-3](https://doi.org/10.1038/s41467-024-55582-3).

**Data:** [Zenodo 10.5281/zenodo.14129270](https://doi.org/10.5281/zenodo.14129270), CC BY 4.0.

The deposit contains *Mus musculus* genome models generated at 100 kb resolution. Most were calculated with nuc_dynamics from single-cell-like K-matrices downsampled from population Hi-C; the SIC archive contains comparison models calculated with Si-C. There are **4,999 coordinate structures**:

- 480 nuc_dynamics PDB files with 10 internal `MODEL` blocks each: 800 structures each in `mrb_models.7z`, `zq_models.7z`, and `zq_tissue.7z`; 1,200 in `srb_models.7z`; and 600 each in `nc_models.7z` and `tissue_models.7z`.
- 199 single-model Si-C PDB files (100 A8 models and 99 O48 models).

## What the notebook does

- Downloads the seven model archives into `data/` (1,165,431,721 bytes, about 1.09 GiB), verifying sizes and MD5 digests and reusing complete cached files. It does not download `SourceData.7z`, which was inspected and contains derived figure tables, not coordinates; its nested PGS archive is chromosome-distance text.
- Extracts one archive at a time, splits every internal PDB `MODEL`, and removes temporary PDBs afterward.
- Writes one `out/<archive>__<source-model>[__Mnn].arrow` file per structure with `pyarrow.ipc.new_file`. Columns are `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64, the genomic bin start in bp). Source identifiers, mm10, resolution, and mapping provenance are stored as Arrow schema metadata.
- Reads every output back and checks its schema, row count, finite coordinates, annotations, and provenance.

The complete run produced **4,999 files, 128,486,660 rows, and 5,202,855,806 bytes (4.84 GiB) of Arrow data**. Files have 25,612–26,574 rows. Allow additional temporary space of about 3.1 GiB for the largest extracted archive. `MAX_STRUCTURES` near the top defaults to `None`; set it to a small integer for a trial run.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 and `uv` are required. Marimo, NumPy, PyArrow, and py7zr are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Genomic mapping and caveats

- The extended nuc_dynamics PDB records explicitly give genomic starts in their final field. Chains `a`–`t` map to mm10 `chr1`–`chr19`, `chrX`; chain `u` maps to `chrY`. ChrY occurs in 360 ZQ-tissue structures. Not every 100 kb bin is present, particularly near chromosome starts and unmappable sequence.
- Si-C uses a nonstandard ATOM layout, with the chain letter in column 20. Residue `i` is assigned start `(i - 1) * 100000`. This mapping is inferred, but every one of its 20 chain lengths exactly matches `ceil(mm10 chromosome length / 100000)`, and residues are contiguous from one. The paper specifies mm10 and 100 kb models.
- Coordinates are copied unchanged. Their physical units are not stated, no rescaling is performed, and some consecutive beads have identical coordinates. A few ZQ-tissue models have much larger coordinate ranges than the rest; these are source values, not conversion artifacts. Across all outputs, x/y/z ranges are respectively [-214.946, 232.348], [-234.251, 262.377], and [-260.277, 270.890].
- Si-C `.assign.dat` files contain ±1 annotations but no genomic positions; they are not included in the Arrow outputs.
