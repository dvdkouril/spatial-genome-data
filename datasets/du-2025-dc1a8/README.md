# Du et al. (2025) chromatin conformations

**Paper:** Lin Du, Hammad Farooq, Pourya Delafrouz, and Jie Liang, “Structural basis of differential gene expression at eQTLs loci from high-resolution ensemble models of 3D single-cell chromatin conformations.” *Bioinformatics* 41(2), btaf050 (2025). DOI: [10.1093/bioinformatics/btaf050](https://doi.org/10.1093/bioinformatics/btaf050).

**Source:** [UIC Indigo project](https://indigo.uic.edu/projects/Constructing_High-Resolution_Ensemble_Models_of_3D_Single-Cell_Chromatin_Conformations_of_eQTL_Loci_from_Integrated_Analysis_of_4DN-GTEx_Data_towards_Structural_Basis_of_Differential_Gene_Expression/190164), specifically [dataset 24992874](https://indigo.uic.edu/articles/dataset/Interaction_data_of_3_loci_in_GM12878_HMEC_and_IMR90/24992874) (dataset DOI: [10.25417/uic.24992874.v2](https://doi.org/10.25417/uic.24992874.v2)).

## Data

The deposit contains simulated single-cell 3D chromatin conformations reconstructed from Hi-C data for three human cell lines: GM12878 (`GM`), HMEC (`H`), and IMR90 (`IMR`). For each cell line, it has 50,000 conformations at each of three loci:

| Locus | 5 kb beads per structure |
| --- | ---: |
| chr2:230805000-231690000 | 177 |
| chr16:85845000-86580000 | 147 |
| chr18:10530000-11160000 | 126 |

That is **450,000 structures** in nine cell-line/locus ensembles. Each bead has three floating-point coordinates. The source README specifies 5 kb resolution but not coordinate units or a reference genome assembly. Coordinates are copied unchanged; genomic positions come from the locus in each archive path. The associated code repository uses hg38-style `b38` variant IDs, but the deposit itself does not explicitly identify the assembly.

## Download and output

The notebook downloads into `data/` (existing files are size- and MD5-checked):

- `3d_chromatin_data.tar.gz`: 322,263,458 bytes (307 MiB), about 2.22 GB uncompressed.
- `source_README.md`: 1,231 bytes.

It does not download `specific_interactions.tar.gz`, which contains contact tables rather than coordinate models.

Structures are streamed directly from the tarball; 450,000 text files are not extracted. For each conformation, the notebook writes `out/<cell>.<chromosome>.<locus_start>.<locus_end>.<model_id>.arrow` using Arrow IPC. Every file contains:

- `x`, `y`, `z`: float64, as published;
- `chr`: string chromosome;
- `coord`: int64 genomic bead start in bp, calculated as `locus_start + zero_based_row_index * 5000`.

Cell line, locus, and model ID are retained in the filename because model IDs repeat between ensembles. A complete run creates **450,000 Arrow files**, approximately 3.2 GB based on the tested outputs, and requires enough free disk space and inodes.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run non-interactively:
uv run notebook.py
```

`MAX_STRUCTURES` near the top is `None` by default to convert everything. Set it to a small integer for a trial. A limit of 9 selects model 0 from every ensemble; other small limits are distributed across ensembles where possible. The notebook checks bead counts, finite values, source checksums, and (for a complete run) 50,000 structures per ensemble.

The development run used `MAX_STRUCTURES = 9` and successfully produced one Arrow file for each of the nine ensembles (126, 147, or 177 rows each), with both `chr` and `coord` filled. `MAX_STRUCTURES` was then restored to `None`.
