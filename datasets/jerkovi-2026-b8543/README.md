# Jerković et al. 3D-FISH structures

**Paper:** Jerković et al., “A scaffolding element rewires local 3D chromatin architecture during differentiation,” *Nature Communications* (2026). [DOI: 10.1038/s41467-026-77603-z](https://doi.org/10.1038/s41467-026-77603-z)  
**Data:** [GitHub `Figures` directory](https://github.com/cavallifly/Jerkovic_et_al_NatCommun_2026/tree/main/Figures).

The selected data are mouse embryonic stem cell (ESC) and neural progenitor cell (NPC) **three-colour 3D-FISH** measurements at the *Zfp608* promoter and elements A and B. Nine replicate tables contain wild-type ESC/NPC measurements and NPC enhancer-A deletion (`dA`) measurements. These are observed three-locus configurations in individual nuclei, not full chromosome polymer models. Wild-type probes span about 10 kb; the deletion probe spans about 15 kb. Imaging sampling is **40 × 40 × 140 nm** (x/y/z).

## Download and conversion

The notebook downloads only the five CSVs in `Figure_4/Raw_data` and four in `ExtDataFigure_7/Raw_data`, **1,074,632 bytes total** (45–203 KB each), into `data/`. Existing files with the expected sizes are reused.

Each complete source row is one Prom–EnhA–EnhB triangle and becomes one `out/<source>__row_NNNNNN.arrow` file with exactly three records. The conversion covers **3,408 structures** from 4,151 source rows; 743 rows with any missing coordinate are skipped. Raw x/y values are multiplied by 40 and z by 140, following the authors' R scripts, so output coordinates are in nm.

Each Arrow IPC file has:

- `x`, `y`, `z`: float64 nanometre coordinates;
- `chr`: string, always `chr18`, as stated for the mm10 *Zfp608* locus in the paper Methods;
- `observation_id`, `locus`, `image_id`, `dapi_id`, `focus_id`, and `source_row`: observation traceability and locus labels.

`coord` is omitted: the tables and Methods do not give exact starts for the three FISH probes, and deletion breakpoints are not treated as probe coordinates. The 2D PCA coordinates in `Aligned_data/*AfterAPC.csv` are not substituted for the raw 3D measurements. Contact matrices, insulation tracks and simulation summaries elsewhere under `Figures` are not 3D structures and are not downloaded.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

`MAX_STRUCTURES = None` converts all 3,408 structures. Set it to a nonnegative integer to convert only that many complete triangles, in source-table order. All nine small inputs are downloaded even for a limited run. Outputs from earlier runs are not deleted.

## Caveats

Eight complete source rows in the Extended Data Figure 7 tables contain anomalously large, integer-looking coordinates (for example `734125` amid values near `734.1`), suggesting that decimal points may have been lost. The notebook retains them exactly as published, without guessing corrections or filtering them. Consequently, global maxima reach 39,018,880 nm (x), 32,762,680 nm (y), and 4,973,360 nm (z); review these eight observations before quantitative use. A nucleus can contribute multiple triangles, represented by separate Arrow files.
