# Li et al. (2026) tri-nucleosome MD structures

- **Paper:** Shuxiang Li et al., “Molecular dynamics guided all-atom reconstruction of cryo-ET maps reveals mechanisms of histone tail mediated chromatin compaction,” *Nature Communications* (2026). DOI: [10.1038/s41467-026-77871-9](https://doi.org/10.1038/s41467-026-77871-9).
- **Dataset:** [10.6084/m9.figshare.32145079](https://doi.org/10.6084/m9.figshare.32145079), “Tri-nuc project all MD simulation trajectories.”

## Data

All-atom GROMACS simulations of human tri-nucleosomes, with three 147 bp nucleosome cores and two 22 bp DNA linkers (**485 bp** total). There are three replicates each with and without histone tails. The DNA sequence is from the TP53 region, **GenBank EU877045.1:2486–2970**, as specified in the paper's Methods.

The deposit has 12 unique initial/final PDB snapshots and six XTC trajectories. Each XTC contains **4,001 frames**, from 0 to 4,000,000 ps at 1 ns spacing. The notebook reduces each all-atom structure to a **1-bp-resolution DNA trace**: each bead is the midpoint of the two C1′ atoms in a Watson–Crick base pair. Histone atoms are excluded.

## Download and output

The notebook downloads 18 unique files into `data/`: **68.5 MB of PDBs** and **6.64 GB of XTCs**, **6.71 GB total** (6.25 GiB). It checks sizes and MD5 hashes and reuses valid cached files. Duplicate PDB entries in the figshare listing have identical names/hashes and are downloaded only once.

A full run writes **24,018 Arrow IPC files** into `out/` (12 snapshots plus 24,006 trajectory frames), with **485 rows and about 24.6 KB per file**, 11,648,730 rows and 591.8 MB in total. Names are:

- `initial_notail_trj1.arrow` (and the other PDB snapshot names);
- `notail_trj1__frame_00000.arrow` through `..._04000.arrow` (and likewise for the other five XTCs).

Each file has `x`, `y`, `z` (float64, Å), `chr` (string), and `coord` (int64). `chr` is the sequence namespace `EU877045.1`; `coord` runs from 2486 through 2970. Source file, frame, time, units, and reduction method are recorded in schema metadata. Files are written with `pyarrow.ipc.new_file` and replaced atomically.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the conversion:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts everything. Set it to a non-negative integer for a trial; PDB snapshots are selected first, then XTC frames. For example, `14` converts all 12 PDBs and two frames of the first XTC, while `2` avoids XTC downloads entirely. Lowering the limit does not remove existing outputs. Python is restricted to 3.12–3.13 so uv can use an MDAnalysis binary wheel.

## Caveats

- These are accession-local positions, **not GRCh37/GRCh38 coordinates**. The accession is used instead of `chr17` to avoid implying an assembly mapping. The embedded 485-base reference was checked against NCBI and exactly matches one PDB strand; the reversed other strand is complementary.
- C1′ midpoints approximate base-pair centers; this is a lossy DNA-only representation, not the original atomic model.
- Coordinates remain in the published simulation frame. There is no alignment, centering, or periodic-boundary unwrapping, so positions may be negative or lie outside the nominal box. XTC values are converted from native nm to Å by MDAnalysis.
- Initial/final PDBs reproduce trajectory endpoint frames at PDB precision and are retained separately, so those endpoints are intentionally represented twice in different output names.
- The paper's other deposits (26/31 bp-linker systems and fitted conformations) are outside this dataset link. The Methods describe 100 ps analysis sampling, but the XTCs actually deposited here contain 1 ns-spaced frames.

## Verified run

The complete notebook ran successfully in about 3.5 minutes after dependency installation. All 24,018 outputs were reopened and checked for schema, row count, finite coordinates, and `chr`/`coord` values. Across all outputs, the minima are **(−39.125, −6.710, −83.480) Å** and maxima **(356.140, 432.800, 309.040) Å**.
