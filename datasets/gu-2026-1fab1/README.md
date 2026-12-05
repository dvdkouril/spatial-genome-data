# NICG chromatin structures (BSMA 92)

**Paper:** Chenyang Gu, Shoji Takada & Giovanni B. Brandani, “Physics-based nucleosome-resolution modeling of epigenetic-driven chromatin domain dynamics,” *Nucleic Acids Research* (2026). [DOI: 10.1093/nar/gkag535](https://doi.org/10.1093/nar/gkag535).  
**Data:** [DOI: 10.51093/bsm-00092](https://doi.org/10.51093/bsm-00092), `NICG_simulations/` in BSMA entry 92. The deposit links the 2025 preprint of the same study.

## Data and downloads

These are coarse-grained LAMMPS/NICG configurations, in ångströms, for mouse embryonic stem-cell Pou5f1 and Sox2 loci, modified Pou5f1 variants, and synthetic chromatin/DNA systems. A normal nucleosome has 22 core beads (8 histone and 14 DNA), with optional H1 and linker-DNA beads. Linker DNA is parameterized at 10.5 bp per bead; this is nucleosome-resolution modeling, not base-pair experimental structure determination.

The notebook converts all **45 initial LAMMPS configurations**, totaling **49,384,663 bytes (47.1 MiB)**:

- 20 nucleosome-96mer, 9 Pou5f1, 3 modified Pou5f1, and 5 Sox2 replicas;
- 2 phase-separation, 3 sedimentation, 2 unwrapping, and 1 DNA-persistence configurations.

These contain 50–28,846 beads each. The LAMMPS files retain more coordinate precision than the duplicate PDB snapshots and include Sox2, for which no PDB was supplied, so PDBs are not downloaded again. The deposit README and builder code are also cached for provenance.

The full deposit is about **26 GB**, mostly raw DCD trajectories. The notebook does **not** download them all. By default it additionally downloads the 680,956-byte `unwrapping/ac/run.dcd` and converts its first frame as a tested DCD example. A fresh default run downloads about **50.1 MB (47.8 MiB)** into `data/` beside the notebook; already complete files are skipped.

## Output and running

```sh
uv run notebook.py
# or develop interactively:
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` converts every initial configuration; set it to a small integer for a trial. `CONVERT_DCD_EXAMPLE` and `MAX_DCD_FRAMES` independently control the trajectory example (`1` by default, `None` for all 1,001 frames, or `0` for none).

The default run writes **46 files** to `out/`: 45 initial structures plus DCD frame 0, with 394,961 beads in total. Each `*.arrow` file is Arrow IPC written by `pyarrow.ipc.new_file` and contains:

- `x`, `y`, `z`: float64 coordinates, unchanged from the published LAMMPS coordinates (DCD float32 values are cast without rescaling);
- `bead_serial`, `bead_type`, `atom_type_id`, `chain_id`, zero-based chain-local `bead_index`;
- derived one-based `nucleosome_index` (core/H1) and chain-local `linker_index` (linker DNA), nullable as appropriate;
- source `charge`, plus source/model/frame, units, topology, and locus provenance in schema metadata.

A successful run reopens every output, checks schemas, row counts and finite values, and prints coordinate ranges and sample rows. In this run the global minima were x/y/z = **-1277.886 / -1250.202 / -1845.393 Å** and maxima **1306.833 / 1326.998 / 1810.393 Å**.

## Caveats

- **`chr` and `coord` are intentionally omitted.** The paper names mm10 Pou5f1 and Sox2 regions, but the source has no exact per-bead genomic starts. The modeled nucleosome/linker counts also imply spans slightly longer than the nominal 50-kb and 120-kb regions, so assigning starts from the locus endpoint would invent progressively shifted positions. Target/background-chain locus notes remain in metadata; sequence indices are not genomic coordinates.
- Multi-chain fibrous LLPS and locus models are retained as complete structures with numeric `chain_id`, rather than selecting or flattening chains.
- H1 beads normally have type 20. The H1q10 sedimentation file uses two type-8, +5-charge beads after each core; they are labeled `H1` while retaining `atom_type_id = 8`. This mapping and the derived nucleosome/linker indices deserve review.
- Only the small unwrapping DCD is demonstrated. Other trajectories need their matching LAMMPS topology and remain unconverted to avoid an excessive download and one-file-per-frame expansion. The DCD reader can be reused for them.
