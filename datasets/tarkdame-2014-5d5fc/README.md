# Tark-Dame et al. (2014) polymer conformations

**Paper:** Tark-Dame M, Jerabek H, Manders EMM, van der Wateren IM, Heermann DW, van Driel R, *Depletion of the Chromatin Looping Proteins CTCF and Cohesin Causes Chromatin Compaction: Insight into Chromatin Folding by Polymer Modelling*. PLOS Computational Biology 10(10): e1003877 (2014). DOI: [10.1371/journal.pcbi.1003877](https://doi.org/10.1371/journal.pcbi.1003877).

**Data:** [heiDATA, doi:10.11588/DATA/10028](https://doi.org/10.11588/DATA/10028) (CC BY 4.0).

## What is here

These are generic coarse-grained chromatin polymers simulated with Dynamic Loop Models using bond-fluctuation Monte Carlo, in the context of human fibroblast chromatin. Each snapshot has one 1,050-monomer chain. There is no actual genomic resolution or locus assignment: the paper says a monomer should represent a DNA stretch of **at least 50 kb**, but does not define a fixed bp-per-monomer mapping, chromosome, or genomic start.

The notebook converts every `.conf` coordinate snapshot in all three archives:

| Archive | Main snapshots | Initialization snapshots | Total |
| --- | ---: | ---: | ---: |
| `globules_7.zip` | 21,696 | 384 | 22,080 |
| `globules_8.zip` | 30,658 | 384 | 31,042 |
| `globules_9.zip` | 8,000 | 88 | 8,088 |
| **Total** | **60,354** | **856** | **61,210** |

The initialization files are in `init_saw/` and `init_bond_intra/`; they are included because they also contain complete 3D conformations.

## Download and output

The notebook downloads the deposit README and three ZIPs into `data/`. The ZIPs total **479,174,078 bytes (about 479 MB / 457 MiB)**, plus the 2,437-byte README. Downloads are checked against the sizes and MD5 values in the heiDATA API and skipped when already valid. The four FISH tables are not downloaded because they contain distance measurements, not model coordinates.

Each snapshot becomes `out/<archive>__<parameter-folder>__<optional-stage>__<snapshot>.arrow`, written as Arrow IPC with `pyarrow.ipc.new_file`. Each file has 1,050 rows and exactly three columns:

- `x`, `y`, `z` (`float64`): published integer lattice coordinates converted to float64, without centering or rescaling.
- `chr` and `coord` are deliberately omitted because no genomic mapping is supplied.

The output filename preserves the archive, parameter directory, initialization stage when present, and snapshot number. Arrow schema metadata additionally records the source member, Monte Carlo step, chain/monomer/bond counts, and coordinate-unit caveat. A complete run produces about **1.58 GiB** across 61,210 files.

## Run

```sh
uv run notebook.py
# or, to edit interactively:
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts everything. Set it to a positive integer for a small trial (the three source ZIPs are still downloaded). Downloads and existing Arrow files are reused; writes use temporary files and rename atomically, so a run can resume.

## Verified result and caveats

A complete local run produced all **61,210 files / 64,270,500 rows**, with 1,050 rows per file. Read-back validation found finite values and the expected `x/y/z` schema in every file. Global coordinate ranges were x = **−251 to 202**, y = **−250 to 194**, and z = **−252 to 247** simulation lattice units. Total Arrow size was **1,581.84 MiB**.

These are simulation conformations, not reconstructed structures of particular genomic regions. Monomer order is retained, but it must not be interpreted as a base-pair coordinate. Physical coordinate units are not supplied.
