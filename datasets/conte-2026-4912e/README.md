# Conte et al. ecDNA polymer trajectories

**Paper:** Mattia Conte et al., “Phase separation of ecDNA condensates establishes in-trans contact domains that boost selective MYC regulatory interactions,” *Nature Communications* 17, 9414 (2026). [DOI: 10.1038/s41467-026-76447-x](https://doi.org/10.1038/s41467-026-76447-x)  
**Data:** [Zenodo 10.5281/zenodo.18623255](https://doi.org/10.5281/zenodo.18623255), CC BY 4.0.

The deposit contains Strings-and-Binders Brownian/molecular-dynamics models of the MYC-harboring ecDNA in human COLO320-DM colorectal cancer cells. Each circular polymer has 101 coarse-grained beads at **50 kb/bead** resolution. The 190 nested XYZ trajectories cover 1, 2, 5, or 10 ecDNA rings, plus 30 one-ring `_saw` runs without binders. Production trajectories have 151 frames; `_saw` trajectories have 134. Thus there are **28,180 polymer snapshots** in total.

## Download and conversion

The notebook downloads only `raw_simulation_data.zip` (**213,171,233 bytes; 203 MiB**) into `data/`. It checks the recorded size and MD5 and reuses a complete cached download. Nested ZIPs and XYZ files are read in memory without being extracted.

For each frame, the first `101 × n` rows are polymer beads; trailing BRD4 particles are discarded. This layout is confirmed by the authors' [companion code deposit](https://doi.org/10.5281/zenodo.18622487). The converter also checks particle types, row ordering, ring type sequences, and finite coordinates.

One Arrow IPC file is written per snapshot with `pyarrow.ipc.new_file`, named like `out/n5_dyn_01_step_000000000.arrow`. Each has exactly:

- `x`, `y`, `z`: float64, unchanged from the published wrapped LAMMPS coordinates;
- `chr`: string, `ecDNA`;
- `coord`: int64, zero-based **model-local** bead start in bp.

Timestep, replica, ring count, excluded binder count, source member, and coordinate-unit notes are stored as Arrow schema metadata. Existing outputs are reused and every selected output is read back and validated.

With the default `MAX_STRUCTURES = None`, the expected result is:

| Group | Trajectories | Arrow files | Rows/file |
|---|---:|---:|---:|
| `n=1` | 30 | 4,530 | 101 |
| `n=1_saw` | 30 | 4,020 | 101 |
| `n=2` | 30 | 4,530 | 202 |
| `n=5` | 50 | 7,550 | 505 |
| `n=10` | 50 | 7,550 | 1,010 |
| **Total** | **190** | **28,180** | **13,216,860 rows overall** |

A complete run produced about **562 MiB** of Arrow files. Global ranges were x = −20.1727…20.1623, y = −20.1398…20.1328, and z = −20.1608…20.1539 in raw simulation units.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Set `MAX_STRUCTURES` near the top to a small integer for a quick trial, or `None` for everything. A limited run takes the earliest frames of the first sorted trajectories. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

- The paper gives the 50 kb resolution but no exact bead-to-WT-fragment table. `coord` is therefore inferred as `0, 50000, …, 5000000` within each ring, and `chr = "ecDNA"` is a model label. **These are not hg19 coordinates.** Multi-ring files concatenate 101-bead ring blocks, so `coord` restarts at zero for each separate ecDNA copy.
- Spatial coordinates are raw LAMMPS Lennard-Jones units of σ; the paper estimates σ ≈ 64 nm. They are not rescaled or unwrapped across the periodic box. Neighbor beads can consequently appear on opposite sides of the box.
- Early, non-equilibrated frames are included because the notebook converts the complete trajectories. Production runs end at timestep 101,000,000; `_saw` runs end at 84,000,000.
