# Cheng et al. (2020) chromosome simulation trajectories

**Paper:** Ryan R. Cheng et al., “Exploring chromosomal structural heterogeneity across multiple cell lines,” *eLife* 9, e60312 (2020). DOI: [10.7554/eLife.60312](https://doi.org/10.7554/eLife.60312).

**Data:** [Nucleome Data Bank](https://ndb.rice.edu/Data), in the eight `Cheng_etal_*_eLife_2020` collections.

## Data

These are human MEGABASE/MiChroM molecular-dynamics models at 50-kb resolution, using hg19 genomic positions. The paper reports 40 replicate Langevin simulations per chromosome. NDB holds 22 autosome files for each of H1-hESC, HMEC, HUVEC, HeLa-S3, IMR90 and K562, plus IMR90 and K562 chr21 loop-perturbation files: 134 CNDB/ZIP files, approximately 1.09 TB in total.

The inspected `H1-hESC-C21.cndb` file is 3,695,692,533 bytes (3.44 GiB). It contains 40 trajectories, each with 8,001 coordinate frames of 964 beads. One frame is one 3D structure. Other files were catalogued but not exhaustively opened.

## What the notebook downloads and produces

The notebook converts two portal examples by default: H1-hESC chr21, replica 1, frames 1 and 8001. It does **not** download the 3.44-GiB source file or the roughly 1.09-TB collection. Instead it:

- checks the remote size, HDF5 signature, and HTTP byte-range support;
- uses the NDB-recommended OpenMiChroM/CNDBTools revision `b7498f2` to stream only the embedded index, bead metadata, and selected coordinates;
- caches the approximately 2.2-MB index under `data/` and reuses it (about 2.4 MB is transferred on a fresh example run, plus small HEAD/range probes);
- writes one Arrow IPC file per selected replica/frame into `out/`, named like `H1-hESC-C21_replica1_chr21_frame1.arrow`.

Each output has `x`, `y`, `z` (float64, unscaled source coordinates), `chr` (string), and `coord` (int64 genomic start in bp). `chr` is `chr21`; `coord` comes from the CNDB genomic start/end intervals, which are 1-based and closed. Replica and frame identity is in the filename. Outputs are read back to check schema, row counts, coordinate ranges, and non-finite values.

`MAX_STRUCTURES = None` converts all frames in `REQUESTED_FRAMES` (two by default), not every frame in NDB. Set it to `1` for a smaller trial, or edit the source URL, trajectory, and explicit frame IDs for another indexed example.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

Python 3.12 or 3.13, `uv`, Git, and network access are required. Dependencies are declared inline. Inputs and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

- Coordinate units are not declared in the inspected CNDB metadata. Values are preserved without interpreting them as bp or converting them to nm.
- NDB's certificate chain failed normal verification in the extraction environment. `VERIFY_SSL = False` enables a narrowly scoped workaround for public range requests; use `True` where NDB's chain verifies correctly. Revisit the pinned private-module patch when CNDBTools exposes TLS configuration for streaming.
- Five catalogue entries are ZIP rather than indexed CNDB: H1-hESC C01/C03, HMEC C21/C22, and HUVEC C03. The notebook cannot range-stream inside those archives. No large archive is downloaded.
- The complete trajectories, other chromosomes, and other cell lines were not all validated. Selecting thousands of frames will eventually transfer the full trajectory over time; keep explicit, small example lists for interactive use.
