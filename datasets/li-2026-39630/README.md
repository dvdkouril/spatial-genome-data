# Li et al. (2026) tri-nucleosome snapshots

**Paper:** Shuxiang Li, Maria J. Aristizabal, Sergei A. Grigoryev & Anna R. Panchenko, “Molecular dynamics guided all-atom reconstruction of cryo-ET maps reveals mechanisms of histone tail mediated chromatin compaction,” *Nature Communications* 17, 10811 (2026). DOI: [10.1038/s41467-026-77871-9](https://doi.org/10.1038/s41467-026-77871-9).

**Data:** [figshare 32372565](https://doi.org/10.6084/m9.figshare.32372565), “Tri-nuc project all MD simulation trajectories 2.”

## Data and scope

The deposit contains all-atom GROMACS molecular-dynamics models of human tri-nucleosomes. The DNA uses a TP53-derived sequence (GenBank EU877045.1:2486–2970) with linker insertions. Two systems have 26- or 31-bp linker DNA and 493 or 503 bp per DNA strand, respectively; each has three independent replicates. Simulations used AMBER 14SB/OL15 and OPC water. Initial PDBs follow equilibration and final PDBs represent the ends of production runs.

There are **12 static PDB snapshots** (initial/final × two linker lengths × three replicates) and **six XTC trajectories**. The paper reports 4 µs per run, coordinates every 100 ps, and 40,000 frames per run. The notebook converts every static PDB but does **not** download or expand the XTC files: their 240,000 frames would produce an impractical number of large Arrow files. This is therefore a complete static-snapshot conversion, not a conversion of every trajectory frame.

The 12 PDBs total **74,717,094 bytes (71.26 MiB)** and are downloaded individually with size and MD5 checks. The full figshare record is 7,306,951,606 bytes (6.81 GiB); the six skipped XTC files account for 6.74 GiB. Figshare metadata and downloads are cached in `data/`.

## Output

One `out/<PDB-stem>.arrow` IPC file is written per selected PDB with `pyarrow.ipc.new_file`. Every source atom, including hydrogen, is retained:

- `x`, `y`, `z` (`float64`): published PDB coordinates in ångströms, unchanged;
- `atom_serial`, `atom_name`, `residue_name`, `residue_number`, `residue_index`: source atom/residue identifiers;
- `molecule_id`, `molecule_type`: inferred labels for 24 histone chains and two DNA strands.

`chr` and `coord` are omitted. The DNA residue numbers are relative model labels (`-246…246` or `-251…251`), and the deposit supplies no reference-assembly coordinate mapping. The TP53 source fragment should not be treated as a contiguous assembly interval after the linker insertions.

My full run converted and read back **12 files, 945,786 atom rows, and 80,698,776 bytes (76.96 MiB)**. Each 26-bp-linker snapshot has **78,499 rows** (31,279 DNA and 47,220 histone atoms); each 31-bp-linker snapshot has **79,132 rows** (31,912 DNA and 47,220 histone atoms). Across all outputs, coordinate ranges are x **23.90…395.95 Å**, y **6.42…389.89 Å**, and z **−56.29…299.27 Å**. All values are finite.

## Run

```sh
uv run notebook.py
uvx marimo edit --sandbox notebook.py
```

Python 3.12+ and `uv` are required; Marimo, NumPy, and PyArrow are declared inline. `MAX_STRUCTURES = None` near the top converts all 12 PDBs; set it to a small non-negative integer for a trial. Outputs and downloads stay in the git-ignored `out/` and `data/` directories beside the notebook.

## Caveats

- Chain IDs and `TER` records are absent. Molecule boundaries are inferred from residue-type changes and breaks in consecutive residue numbering, then checked against the expected histone and DNA layout.
- These are atom coordinates, not one bead per base pair or per nucleosome. Use `molecule_id` to distinguish the DNA strands and histone chains; residue number alone is not unique.
- No periodic-image unwrapping, centering, rotation, or unit conversion is applied.
- A future XTC converter should pair each trajectory with its matching PDB topology, use frame/time-specific output names, and explicitly handle native XTC nanometre units. A frame stride or selected time windows is advisable.
