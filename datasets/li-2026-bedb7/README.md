# Li et al. fitted tri-nucleosome conformations

**Paper:** Shuxiang Li et al., “Molecular dynamics guided all-atom reconstruction of cryo-ET maps reveals mechanisms of histone tail mediated chromatin compaction,” *Nature Communications* (2026). DOI: [10.1038/s41467-026-77871-9](https://doi.org/10.1038/s41467-026-77871-9).

**Data:** [figshare 10.6084/m9.figshare.32399967](https://doi.org/10.6084/m9.figshare.32399967).

The deposit holds **4,800 human tri-nucleosome conformations**: 1,200 each without histone tails with 22-bp DNA linkers, and with tails with 22-, 26-, or 31-bp linkers. Each `fitted_N.pdb.gz` is one single-model, all-atom MD conformation fitted into a native human K562 cryo-ET map. The three nucleosomes contain 485, 493, or 503 bp of DNA, depending on linker length. The notebook reduces the published atomic DNA coordinates to **one base-pair center per bp**.

## Download and output

The notebook reads the figshare record and downloads these archives into `data/`, verifying their sizes and MD5 checksums and reusing valid cached files:

| Archive | Bytes |
|---|---:|
| `fitted_conformations_notail_22bp.tar` | 1,375,528,448 |
| `fitted_conformations_withtail_22bp.tar` | 1,614,325,760 |
| `fitted_conformations_withtail_26bp.tar` | 1,624,678,400 |
| `fitted_conformations_withtail_31bp.tar` | 1,637,335,040 |

The total is **6,251,867,648 bytes (6.25 GB; 5.82 GiB)**. A 4 KB NCBI FASTA for EU877045.1 is also downloaded to verify the sequence mapping. Gzipped PDB members are read directly from the tar archives; extracted PDBs are not saved.

By default, `out/<variant>_fitted_NNNN.arrow` is written for every conformation (4,800 files, approximately 120 MB). Every file is written with `pyarrow.ipc.new_file` and reopened for validation. Columns are:

- `x`, `y`, `z`: non-null float64 ångström coordinates, the mean of the two complementary DNA C1′ atoms for each base pair;
- `chr`: string, `EU877045.1` where the source-reference mapping is known, otherwise null;
- `coord`: nullable int64 one-based position in EU877045.1.

The 22-bp-linker outputs have **485 rows**, all mapped to `EU877045.1:2486–2970`. The 26/31-bp outputs have **493/503 rows**: their three unchanged 147-bp nucleosomal segments give **441 mapped rows**, while **52/62 linker rows** have null `chr` and `coord`. This deliberately avoids assigning reference positions to synthetic insertions. These are GenBank-sequence coordinates, **not chr17 assembly coordinates**.

`MAX_STRUCTURES` near the top defaults to `None` (all structures). Set it to `4` to convert the first numeric `fitted_N` from each archive; other limits are distributed across variants in round-robin order. Outputs from earlier runs are not removed when the limit is reduced.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the conversion without opening the editor:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. Inputs and outputs remain in the git-ignored `data/` and `out/` directories beside the notebook.

## Test run and caveats

A run with `MAX_STRUCTURES = 4` produced and validated four Arrow files:

| Variant | Rows | Mapped rows | x range (Å) | y range (Å) | z range (Å) |
|---|---:|---:|---|---|---|
| `notail_22bp_fitted_0001` | 485 | 485 | 1849.407–2123.328 | 7088.211–7258.549 | 254.360–358.816 |
| `withtail_22bp_fitted_0001` | 485 | 485 | 1878.400–2062.389 | 6840.112–7094.682 | 242.308–373.658 |
| `withtail_26bp_fitted_0001` | 493 | 441 | 1851.027–2059.844 | 6838.923–7087.753 | 230.980–409.412 |
| `withtail_31bp_fitted_0001` | 503 | 441 | 1916.740–2100.560 | 7059.903–7307.358 | 255.576–396.999 |

The base-pair centers are derived coordinates; histones and all non-C1′ atoms are not included. Fixed-width PDB parsing is required because adjacent coordinate fields can touch. The blank-chain strands are separated at their residue-number reset, checked as reverse complements, and paired in opposite orders. The full 4,800-conformation conversion has not been run here; the four-ensemble sample is the validated run.
