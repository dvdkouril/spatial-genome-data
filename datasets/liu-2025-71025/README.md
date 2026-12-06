# Liu et al. 2025 — Cancer 3D Genome

**Paper:** Miao Liu et al., “Tracing the evolution of single-cell 3D genomes in Kras-driven cancers.” *Nature Genetics* (2025). DOI: [10.1038/s41588-025-02297-w](https://doi.org/10.1038/s41588-025-02297-w)  
**Dataset:** <https://campuspress.yale.edu/wanglab/Cancer3DGenome/>

## Data

These are measured **mouse DNA MERFISH chromatin traces**, not simulated polymers. Experiments cover LUAD cell-line perturbations, lung tumour progression (AT2, adenoma states, LUAD), and pancreatic progression (normal duct, PanIN states, PDAC).

The notebook uses the 29 curated `CellList` MATLAB files, with one analyzed cell treated as one structure. They contain **91,021 cells**:

| Data | Structures | Loci |
| --- | ---: | --- |
| Cell lines, genome-wide | 48,830 | 473 target TADs on chr1–19, **mm9**, average 5-Mb spacing |
| Lung, genome-wide | 26,852 | same 473 mm9 TADs |
| Pancreas, genome-wide | 2,678 | same 473 mm9 TADs |
| Lung, fine-scale | 12,661 | 1,178 loci in 30 gene regions, **mm10**, mostly 5–20-kb bins |

The fine-scale workbook has 40 loci for most regions, 20 for Foxa3, and 39 each for Slc38a4 and Mlc1. Missing measurements are normal; a cell generally contains only a subset of the possible loci. The pancreas MAT files contain 2,678 cells although the paper text reports 2,677.

The archive also has `ChrTraces` files containing the same traces grouped by chromosome or gene. They are deliberately not converted a second time.

## Downloads and outputs

- `data/CodesAndData.zip`: the publisher's complete code/data archive, **932,730,875 bytes** (about 890 MiB), downloaded over HTTP from the link on the dataset page.
- `data/Supplementary_Tables_1-7.xlsx`: Nature supplementary workbook, **18,080,117 bytes**.
- Only required MAT files, READMEs, the locus helper, and one processing script are unpacked: about **450 MiB**. Raw images, code outputs, and duplicate flat trace files stay in the ZIP.

Each cell becomes `out/<dataset>__cell-<index>.arrow`, an Arrow IPC file written with `pyarrow.ipc.new_file`. Columns are:

- `x`, `y`, `z` (`float64`): published coordinates in **micrometres**, unchanged. The bundled processing code gives 0.108 µm/pixel in x/y and 0.2 µm per z step.
- `chr` (`string`): chromosome.
- `coord` (`int64`): target region's genomic **start** in bp (not its midpoint), mm9 for genome-wide and mm10 for fine-scale data.

Dataset ID, FOV, cell ID, raw cell-state label, source MAT file, assembly, and trace descriptors are stored in Arrow schema metadata. Rows flagged `r = 0` and non-finite coordinates are excluded, so zero placeholders do not appear as physical origin points. Published trace/locus order is preserved, including one non-ascending start pair on chr6.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete notebook:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts all cells. Set it to `1` or `2` for a quick test; the limit applies **per source MAT file**. Existing outputs are reused unless `OVERWRITE = True`. A full run creates 91,021 small files and can require substantial filesystem time and space.

## Validation and caveats

A test run with `MAX_STRUCTURES = 2` produced **58 structures and 5,532 valid locus rows** (7–896 rows per structure). Across those files, x/y/z ranges were **0.0802–132.057**, **2.15312–216.969**, and **−0.116080–10.4940 µm**, respectively. All five fields were present and non-null. The full 91,021-cell conversion was not run in this test.

Fine-scale regions are partial regulatory-region structures, not whole genomes. Genome-wide tables and fine-scale tables use different mouse assemblies; the notebook does not lift either over. Cell-state annotations remain the source values; the extracted category READMEs explain their meanings and experimental conditions.
