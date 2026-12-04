# Zhang et al. (2026) chromatin-compression snapshots

**Paper:** Tao Zhang, Sarthak Gupta, Madeline A. Lancaster, and Jennifer M. Schwarz, “How human-derived brain organoids are built differently from brain organoids derived from genetically-close relatives: a multi-scale hypothesis,” *Soft Matter* **22** (2026), 1979–1993. DOI: [10.1039/d5sm01116g](https://doi.org/10.1039/d5sm01116g).

**Data:** [Zenodo 10.5281/zenodo.17557600](https://doi.org/10.5281/zenodo.17557600).

## Data

The deposit contains a generic coarse-grained model motivated by human, chimpanzee, and gorilla brain organoids, not structures mapped to those species' reference genomes. Brownian-dynamics simulations represent chromatin as a crosslinked, 5,000-monomer Rouse chain inside a 10,000-particle lamina shell. There are 400 chromatin–lamina linkages (`NL=400`), 2,400–2,500 chromatin crosslinkers (`NC=2400…2500`, steps of 10), and ten ensembles per `NC`. Final snapshots are after uniaxial compression to 60% of the original plate separation. No base-pair resolution is defined.

`Chromatin_compression.zip` holds 221 snapshot files: 110 run inputs, 110 final frames, and one additional input at the archive root. Each 480,000-byte Fortran unformatted file has 15,000 records: the first 5,000 are chromatin and the last 10,000 are shell particles. The 110 run inputs contain only ten distinct payloads reused across `NC`; the root input repeats ensemble 1. Thus the 221 files contain 120 distinct coordinate payloads.

The tissue-scale `Cells_compression.zip` (3,495,460,692 bytes) and separate 3D vertex-model source archive are outside this chromatin-chain conversion and are not downloaded.

## What the notebook does

- Downloads `Chromatin_compression.zip` (552,639,749 bytes) and the layout-documenting `Compress.f90` (18,972 bytes) into `data/`; the total is 552,658,721 bytes (about 527 MiB). Existing files are reused only after size and MD5 checks.
- Reads snapshots directly from the ZIP, validates every Fortran record marker, discards the 10,000 shell particles, and retains the 5,000 chromatin coordinates unchanged.
- Writes one `out/<run-and-frame>.arrow` per source snapshot with `pyarrow.ipc.new_file`. Columns are `x`, `y`, `z` (float64), and `bead_id` (int64, 1-based source order). Run parameters, frame, source path, and units are in Arrow schema metadata.
- Reads all results back, compares every coordinate exactly with the source, validates schemas and bead IDs, and reports coordinate ranges.

`MAX_STRUCTURES` near the top defaults to `None` (all 221 snapshots); set it to a small positive integer for a trial.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

The full test run wrote **221 Arrow files** (111 initial and 110 final), **5,000 rows each**, totaling 1,105,000 rows and 35,963,474 bytes. Aggregate coordinate ranges were:

| Axis | Minimum | Maximum |
|---|---:|---:|
| x | 1.4134904758 | 42.9572796487 |
| y | -0.1361333903 | 42.9957366922 |
| z | -1.7254316183 | 40.4238152375 |

## Caveats

- `chr` and `coord` are intentionally absent. No chromosome names, assembly, genomic starts, or bead-to-bp mapping are supplied. `bead_id` identifies chain order only; it is **not** a genomic coordinate.
- Coordinates remain in published simulation length units. Paper Methods III B maps one nucleus-model length unit to **1 µm**, but the notebook does not rescale the values.
- Repeated initial snapshots are intentionally converted once per source path to preserve run provenance. Reviewers wanting only unique coordinate sets should deduplicate using the source CRC32 metadata; final-frame outputs are distinct.
