# Brandani et al. (2024) chromatin structures

**Paper:** Brandani, Gu, Gopi & Takada, “Multiscale Bayesian simulations reveal functional chromatin condensation of gene loci,” *PNAS Nexus* 3, pgae226 (2024). [DOI: 10.1093/pnasnexus/pgae226](https://doi.org/10.1093/pnasnexus/pgae226)  
**Data:** [Zenodo 11207120](https://doi.org/10.5281/zenodo.11207120), `HiC_metainference_data.zip`.

## Data

Mouse embryonic stem-cell chromatin modeled with Hi-C metainference, plus synthetic polymer controls. The locus models are 1 kb coarse-grained Nanog, Sox2, and Pou5f1 polymers and a 200 bp / nucleosome-resolution (1CPN) Nanog model. The source files are single-frame starting or fitted configurations; the many trajectory frames are separate simulation data.

The notebook converts all **847 one-frame configurations** in the archive:

- 652 PDB files, with all coarse-grained `ATOM` beads;
- 193 LAMMPS data files, retaining the 50 type-1 nucleosome centers as in the authors' analysis code;
- two initial, one-frame LAMMPS dumps, also retaining type-1 centers.

Rows per structure range from 50 to 800: 196 files have 50 rows, 1 has 100, 261 have 200, 387 have 300, 1 has 400, and 1 has 800. The archive also contains 642 DCD trajectories, one XTC trajectory, and 192 multi-frame LAMMPS dumps. These are **not expanded**; doing so would generate hundreds of thousands of Arrow files. Thus this notebook covers every static configuration, not every simulation frame.

The outer ZIP is **8,173,781,553 bytes**, so it is not downloaded wholesale. HTTP Range requests inspect its directory and fetch only the selected members and README into `data/`. These total 64,712,457 bytes uncompressed before the README and central directory (roughly 37 MiB occupied by `data/` in the test run). Existing correctly sized files are skipped. With the inventory and selected members cached, conversion needs no network.

## Output

`out/` receives **one Arrow IPC file per source configuration**, with the source path encoded in the filename. Each has non-null `x`, `y`, `z` (`float64`). When a locus can be identified, it also has `chr` (`string`) and `coord` (`int64`), the genomic bin start in bp. The full run writes 847 files, 179,400 rows, and about 7.98 MB of Arrow data.

`chr` and `coord` are filled in **515 files** using mm10 coordinates from the supplied Hi-C filenames and analysis notebooks:

| Locus | Chromosome | First bead start | Bead spacing | Beads |
|---|---|---:|---:|---:|
| 1 kb Nanog | chr6 | 122,600,000 | 1,000 bp | 200 |
| Sox2 | chr3 | 34,620,000 | 1,000 bp | 300 |
| Pou5f1 | chr17 | 35,420,000 | 1,000 bp | 300 |
| 1CPN Nanog | chr6 | 122,701,000 | 200 bp | 50 |

The other 332 files describe synthetic priors, copolymer/TTAGGG controls, or the shared generic Sox2/Pou5f1 template and contain only `x`, `y`, `z`.

Coordinates are copied exactly as published, without centering, rotation, unwrapping, or unit scaling. The 1 kb PDB values are reduced simulation coordinates despite PDB's nominal ångström convention. The 1CPN LAMMPS files use LAMMPS `real` units (ångström). The Arrow schema records the source member, format, selection rule, coordinate convention, and genomic mapping.

## Run

```sh
uv run notebook.py
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts every static configuration; set it to a small integer for a trial. The test run converted and validated all 847 outputs by reading them back. Global coordinate ranges were x **−749.033 to 797.750**, y **−992.967 to 997.815**, and z **−751.211 to 759.182**.

Reviewers should note that repeated replicas are retained as separate source structures, while binary restart files, redundant LAMMPS topology copies of PDB inputs, and trajectory ensembles are not emitted separately. Extending conversion to trajectory frames would require a frame suffix in output names and substantially larger downloads and outputs.
