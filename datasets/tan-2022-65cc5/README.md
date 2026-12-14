# Tan et al. (2022): artificial Hilbert chromatin

**Paper:** Tan et al., “Implementation of residue-level coarse-grained models in GENESIS for large-scale molecular dynamics simulations,” *PLOS Computational Biology* 18(4), e1009578. [DOI: 10.1371/journal.pcbi.1009578](https://doi.org/10.1371/journal.pcbi.1009578).

**Data:** [RikenSugitaLab/cg-development-GENESIS-1.7.0](https://github.com/RikenSugitaLab/cg-development-GENESIS-1.7.0), specifically `simulation_files/application_examples/chromatin.tar.gz`.

## Data and scope

This is an organism-independent, artificial chromatin model built from nucleosome template PDB 1KX5, di-nucleosomes, linker DNA, and an order-3 Hilbert curve. GENESIS residue-level coarse-grained molecular dynamics represents each nucleotide with phosphate, sugar, and base beads and each amino acid with one bead. The system has **1,024 nucleosomes**, one **219,213-bp poly-CG dsDNA** molecule, and **2,318,796 particles** in total.

The archive is **39,831,866 bytes (38.0 MiB)**. Its GRO snapshot is 177,900,812 bytes uncompressed and is streamed without being unpacked. It is the `t = 0` coordinate input titled `final_structure_of_Hilbert_Chromatin`; the repository explicitly excludes trajectories. The notebook also reads the small FASTA to validate sequence order and strand length.

The other repository archives contain protein/RNA/capsid applications or benchmarks (including arrays of independent nucleosomes), not additional continuous genome-scale chromatin models, so they are not converted.

## Output

`out/hilbert_chromatin.arrow` is one Arrow IPC file with **219,213 rows**, one per base pair:

| Column | Type | Meaning |
|---|---|---|
| `x`, `y`, `z` | float64 | Published first-strand DNA sugar (`DS`) bead coordinates, in **nm** |
| `chr` | string | Synthetic sequence label `poly_CG` |
| `coord` | int64 | Zero-based start in the artificial FASTA sequence, 0–219212 bp |

Only the first DNA strand is retained, avoiding a duplicate complementary-strand point at every locus. Histones and the second strand are omitted. Coordinates are copied directly, not averaged or rescaled. GENESIS-CG-tool's [GRO reader/writer](https://github.com/noinil/genesis_cg_tool/blob/master/src/lib/parser_crd.jl) confirms the nanometre units.

**Caveat:** `chr` and `coord` describe the synthetic poly-CG sequence, not a natural chromosome or genome assembly. The model's sequence order supplies the relative positions, but there is no real genomic offset. Arrow schema metadata records the selection, units, and mapping.

## Run

```sh
uv run notebook.py
```

Or edit interactively:

```sh
uvx marimo edit --sandbox notebook.py
```

Dependencies are declared in the notebook's PEP 723 header. Downloads go to `data/`, results to `out/`, and both paths are resolved relative to the notebook. Existing checksum-valid downloads are reused. `MAX_STRUCTURES = None` near the top converts the sole structure; set it to `1` for a trial or `0` to skip conversion. The final cell reads each output back and checks its schema, row count, finite coordinates, and sequence mapping.
