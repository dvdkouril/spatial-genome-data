# Wang et al. Tensor-FLAMINGO predictions

- **Paper:** Hao Wang et al., “Tensor-FLAMINGO unravels the complexity of single-cell spatial architectures of genomes at high-resolution,” *Nature Communications* (2025). DOI: [10.1038/s41467-025-58674-w](https://doi.org/10.1038/s41467-025-58674-w).
- **Data:** [Zenodo record 13645233](https://doi.org/10.5281/zenodo.13645233).

## Structures

The deposit contains **781 predicted single-cell chromosome models**, not whole-genome models, plus **four simulated benchmark structures**. Human GM12878 Dip-C and K562 snHi-C predictions are for **chr21**; mouse embryonic stem cell (mESC) scHi-C and snm3C predictions are for **chr19**. Chromosome assignments come from the paper and dataset context.

| Resolution | Dataset / assay | Models |
|---|---|---:|
| 10 kb | GM12878 Dip-C | 14 |
| 10 kb | K562 snHi-C | 18 |
| 10 kb | mESC scHi-C | 7 |
| 10 kb | mESC snm3C | 350 |
| 30 kb | GM12878 Dip-C | 15 |
| 30 kb | K562 snHi-C | 19 |
| 30 kb | mESC scHi-C | 8 |
| 30 kb | mESC snm3C | 350 |
| | **Single-cell total** | **781** |

The simulation archive adds `consensus_1`, `consensus_2`, `consensus_3`, and `consensus_all`, each with **500 beads**. These are XYZ-only simulated chromosomes with no genomic chromosome, bp position, or assay resolution, making **785 deposited structures in total**.

Each single-cell model is one numbered cell at one resolution. Cell numbering is local to a dataset/resolution group and should not be used to match cells across resolutions.

## What the notebook does

`notebook.py` downloads `predictions.zip` (77,736,130 bytes, about 74 MiB) and `simulation.zip` (530,186 bytes) into `data/`. It skips valid cached archives and checks their published sizes and MD5s. The predictions archive contains about 167 MiB of model text plus a PNG and a placeholder text file, which are not converted. The simulation archive contains the four XYZ benchmark files and downsampled contact matrices; only the XYZ structures are converted.

The four tab-delimited model columns are `frag_id`, `x`, `y`, `z`. The notebook uses the FLAMINGO 1-based binning convention:

- genomic start (`coord`) = `(frag_id - 1) * resolution_bp + 1`;
- genomic end = `frag_id * resolution_bp`.

It writes one Arrow IPC file per prediction to `out/<resolution>__<dataset>__<chr>__cell_<ID>.arrow` and per simulation to `out/simulation__<name>.arrow`, using `pyarrow.ipc.new_file`. Prediction columns are `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). Simulation files contain only `x`, `y`, `z`. Fragment gaps are preserved; no beads or genomic positions are interpolated. Provenance and binning information are included in schema metadata.

Set `MAX_STRUCTURES` near the top of the notebook to a positive integer for a trial run. The default, `None`, converts all 785 structures. The limit applies across both archives, selecting predictions before simulations.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete conversion:
uv run notebook.py
```

Dependencies are declared in the notebook with PEP 723. Both `data/` and `out/` are git-ignored.

The full test run wrote **785 Arrow files** (781 predictions and four simulations), **2,810,098 rows**, and about **117 MB** of output. Structures contain 500–5,789 rows; each simulation has 500 rows. Overall XYZ ranges are:

- x: **−1.49629 to 1.59621**
- y: **−1.54474 to 1.54245**
- z: **−1.51019 to 1.50978**

`chr` is populated for every prediction row and omitted from simulations. Prediction `coord` is populated except for five 10 kb mESC snm3C rows whose published `frag_id` is `NA` (cells 203, 204, 207, 249, and 279). Their finite XYZ values are retained with null `coord`.

## Caveats

- XYZ values are published normalized/arbitrary spatial coordinates, not bp or physical distances. The four simulations have no defensible genomic mapping, so their Arrow files omit `chr` and `coord`.
- The prediction text files do not record a genome assembly, so no assembly is asserted in the outputs. Confirm the appropriate assembly before genomic annotation or liftover.
- Fragment subsets vary between cells and resolutions; this is not gap-filled whole-chromosome coverage. For example, the maximum known `coord` is 45,990,001 in the deposited 30 kb mESC scHi-C models and 61,290,001 in their 10 kb counterparts.
- The notebook converts the 350 snm3C models actually present at each resolution and preserves all other group-specific file names and cell numbering.
