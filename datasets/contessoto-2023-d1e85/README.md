# Contessoto et al. (2023) NDB structures

**Paper:** Vinícius G. Contessoto et al., “Interphase chromosomes of the *Aedes aegypti* mosquito are liquid crystalline and can sense mechanical cues,” *Nature Communications* 14, 326 (2023). DOI: [10.1038/s41467-023-35909-2](https://doi.org/10.1038/s41467-023-35909-2).

**Data:** [Nucleome Data Bank](https://ndb.rice.edu), collection [`Contessoto_etal_NatComm_2023`](https://ndb.rice.edu/Data?dataset=Contessoto_etal_NatComm_2023).

These are MiChroM polymer structures generated with Langevin/GROMACS simulations. The regular models represent 100 kb per bead. The collection has nine HDF5-based OpenMiChroM-CNDB v2 files containing **12 structures**:

- Three one-frame `Human_*` comparison models using human MiChroM parameters.
- Three two-frame mosquito chromosome-1 models with undeformed, stretched, or compressed centromere–telomere separation (`L0`, `L0+0.3L0`, `L0-0.3L0`).
- One diploid full-nucleus model, one quenched chromosome-1 model, and one 314-segment coarsened representation of that quenched model.

## Notebook

`notebook.py` downloads the nine CNDB files into `data/` (1,511,736 bytes total, about 1.51 MB), skipping complete cached files. It reads every root-level numeric frame and writes one Arrow IPC file per frame to `out/`. `MAX_STRUCTURES` near the top defaults to `None` (all 12); set it to a small integer for a trial.

The outputs contain `x`, `y`, `z` as float64, copied unchanged from the CNDB. Genomic columns are assigned as follows:

- Seven regular chromosome-1 structures: 3,109 rows each, `chr="1"`, and 0-based bin starts `coord = bead_index * 100000` bp.
- Full nucleus: 23,904 rows with chains 1, 2, 3, 1, 2, 3 and lengths 3,109, 4,745, 4,098, 3,109, 4,745, 4,098. `coord` restarts at zero every chain; maternal/paternal identity is not guessed.
- Coarsened chromosome: 314 rows with `chr="1"`, but no `coord`.
- Three human-parameter comparison structures: 3,109 rows each with only `x`, `y`, `z`.

In total, a full run writes **12 Arrow files and 55,308 rows**. Eight terminal non-genomic `UN` helper particles are omitted (one per uncoarsened mosquito source frame, including the full nucleus). Arrow metadata records the source frame, source bead count, units, and mapping rationale. Every output is read back and checked for schema, row count, finite coordinates, and coordinate ranges.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

`uv` and Python 3.12 or 3.13 are required. Marimo, h5py, NumPy, and PyArrow are declared inline. `data/` and `out/` are git-ignored.

## Caveats

- Every CNDB declares `genomic_position_provenance="bead_index_only"`; its stored positions are indices, not bp. The supplied `coord` values are reconstructed from the paper's 100 kb model resolution and the chain layout in the paper/supplement. They are model-bin starts, not an experimental locus table or a lift-over to a named assembly.
- The 314 coarsened geometric segments do not equal the 311 groups expected from simply grouping 3,109 beads by ten. No exact segment-to-locus lookup is stored, so `coord` is deliberately omitted rather than approximated.
- The `Human_*` chain count and A/B mask match mosquito chromosome 1, consistent with the main text's human-parameter comparison. Their names alone do not establish human genomic coordinates, and Supplementary Fig. 2 discusses a different human chromosome-10 comparison. `chr` and `coord` are therefore left out.
- CNDB headers declare nanometer coordinates. Values are preserved as published; no calibration or rescaling is attempted. The full-nucleus numbers are on a different numeric scale from the isolated chromosomes.
- In the development environment, NDB's HTTPS certificate chain did not validate. The downloader retries its fixed NDB URLs without certificate verification and warns; this fallback can be removed for strict-TLS environments.
