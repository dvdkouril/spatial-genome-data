# Adam et al. (2023) chromatin micelle models

**Paper:** “Regulation of chromatin microphase separation by adsorbed protein complexes”  
**DOI:** [10.7554/eLife.82983](https://doi.org/10.7554/eLife.82983)  
**Data:** [Zenodo record 7977176](https://zenodo.org/record/7977176), DOI [10.5281/zenodo.7977176](https://doi.org/10.5281/zenodo.7977176)

## Data

Generic coarse-grained chromatin, not an organism- or reference-genome-specific model. LAMMPS molecular simulations use Lennard-Jones reduced units. The chromatin is one 100,000-bead multiblock polymer with alternating 100-bead active and inactive blocks; there is no bead-to-bp resolution or genomic mapping.

The deposit contains 12 coordinate snapshots:

- the initial chain at timestep 0;
- three Figure 5A final configurations at timestep 10,010,000 (`K=0,2,10`);
- eight Figure 5C final dump frames (`K=0,1,1.5,2,3,4,5,10`), whose files do not record a timestep.

Final configurations also contain 50,000 protein-complex particles. These are atom type 3 and are excluded; chromatin atom types 1 and 2 are retained and sorted by atom ID to restore polymer order.

## Download and output

`notebook.py` downloads `eLIfe-82983-code-and-data.zip` (66,073,265 bytes, about 63 MiB) into `data/` and verifies its size and MD5. It reads the approximately 189 MB of uncompressed content directly from the ZIP rather than extracting it.

It writes one Arrow IPC file per configuration to `out/`: `initial.arrow`, `fig5a_K*.arrow`, and `fig5c_K*.arrow`. Each has 100,000 rows and exactly `x`, `y`, `z` float64 columns. The complete output is about 24 MiB. `chr` and `coord` are deliberately absent.

Run interactively:

```sh
uvx marimo edit --sandbox notebook.py
```

Run once from the command line:

```sh
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts all 12. Set it to a small integer to test only the first few.

## Caveats

Coordinates remain in their published reduced units, without rescaling or periodic unwrapping (all source image flags are zero). Figure 5A and Figure 5C files at the same K are retained as separate snapshots. Bonds, atom types, and protein particles are not included in the coordinate-only Arrow schema; source provenance and selection details are stored in schema metadata.

The test run converted and validated all 12 files. Across outputs, coordinate ranges were x = -103.044 to 101.398, y = -95.1971 to 104.26094, and z = -98.57092 to 90.016.
