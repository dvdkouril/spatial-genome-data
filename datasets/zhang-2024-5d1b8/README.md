# Zhang et al. (2024) nucleosome-array models

- **Paper:** Meng Zhang et al., “Angle between DNA linker and nucleosome core particle regulates array compaction revealed by individual-particle cryo-electron tomography,” *Nature Communications* 15, 4395 (2024). DOI: [10.1038/s41467-024-48305-1](https://doi.org/10.1038/s41467-024-48305-1).
- **Dataset:** [10.6084/m9.figshare.25658517](https://doi.org/10.6084/m9.figshare.25658517).

## Data

The deposit contains individual-particle cryo-ET reconstructions and flexibly fitted atomic models of in-vitro nucleosome arrays. The constructs use Widom 601 nucleosome-positioning DNA and *Xenopus laevis* nucleosome core particles. This notebook converts the **223 fitted PDB models** in `SupFig12-223_Paticle_Model_PDBs.zip` (the source's spelling):

| Array | Models | Observed DNA rows/model |
| --- | ---: | ---: |
| Mononucleosome | 47 | 456 bp |
| Dinucleosome | 33 | 632 bp |
| Trinucleosome | 45 | 818 bp |
| Tetranucleosome | 31 | 1,008 bp |
| Tetranucleosome | 67 | 1,004 bp |

Output resolution is one DNA base-pair bead per row. Coordinates remain in PDB ångströms. This is not a sequencing resolution: the paper says the underlying density maps were low-pass filtered to 4.5 nm.

## Download

The outer `SupFig12-223_Particles.zip` is **7.37 GB** and is **not downloaded**. HTTP range requests retrieve only its nested PDB archive: **181.3 MB transferred**, cached as **190.2 MB** in `data/`. The PDBs total **994.9 MB uncompressed** and are streamed from that ZIP rather than extracted. Raw tilt series, density maps, EMDB reports, and micrographs are not downloaded.

## Output

A full run writes `out/particle_001.arrow` through `out/particle_223.arrow`: **223 files, 177,614 rows, 7.66 MB** total. Each Arrow IPC file is written with `pyarrow.ipc.new_file` and contains:

- `x`, `y`, `z` (non-null float64): midpoint of the two complementary DNA C1′ atoms, after reversing the second strand; no scaling or rigid-body alignment;
- `model_id` (non-null int64): particle number from the PDB filename;
- `bp_index` (non-null int64): 1-based construct-local DNA index.

The measured global coordinate ranges are **x −849.3115 to 595.4835 Å**, **y −660.5035 to 698.818 Å**, and **z −629.076 to 616.9805 Å**. Schema metadata records provenance, array type, units, and the coordinate reduction.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the conversion:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts all models. Set it to a small non-negative integer for a trial. Existing selected outputs are replaced; files from earlier runs are not deleted.

## Caveats

- These engineered constructs have no source chromosome, genome assembly, or genomic offset. Therefore `chr` and genomic `coord` are omitted. `bp_index` is only a source-model index, not a genomic position.
- A C1′ midpoint is a simple base-pair bead, not a fitted DNA helical-axis center. Histone and other non-DNA atoms are omitted.
- The methods give nominal DNA lengths of 456, 632, 818, and 1,008 bp, but 67 deposited tetranucleosome PDBs actually contain 1,004 bp. The notebook preserves their observed rows and does not pad or reindex them to 1,008 bp.
- Particle filenames do not explicitly encode salt or H1 condition; the notebook does not infer condition labels.
