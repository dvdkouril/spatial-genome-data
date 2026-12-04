# Chen et al. (2025): ChromPolymerDB example structures

**Paper:** Min Chen et al., “ChromPolymerDB: a high-resolution database of single-cell 3D chromatin structures for functional genomics,” *Nucleic Acids Research* 54(D1), D994–D1004 (published online 2025). DOI: [10.1093/nar/gkaf1233](https://doi.org/10.1093/nar/gkaf1233).

**Data:** [ChromPolymerDB](https://chrompolymerdb.bme.uic.edu/).

The portal contains about 100 million inferred human single-cell chromatin conformations across more than 60,000 loci and 50 cell types/conditions. Models were reconstructed at 5 kb resolution from population Hi-C data using sequential Bayesian inference (sBIF); they are ensembles of inferred structures, not direct measurements of individual cells. The paper maps the input data to hg38.

## What the notebook does

Because this is a multi-study database rather than a small deposit, the notebook converts one portal example: **GM12878 chr8:127,200,000–127,750,000**, spanning MYC. It sends the same JSON POST request as the website to `/api/downloadFullChromosome3DPositionData` and downloads one **54,392,971-byte (51.9 MiB) CSV** into `data/`. Existing complete files are skipped, and downloads over 5 GiB are refused.

The CSV contains 5,000 models (`sampleid` 0–4999), each with 110 beads, for 550,000 rows total. Models are sorted by `pid` within `sampleid`. Following the website, the genomic start of bead *i* is `ceil(start_value / 5000) * 5000 + i * 5000`; these beads cover 127,200,000–127,750,000 bp.

By default, all 5,000 models are written as `out/GM12878_chr8_127200000_127750000_sample_<id>.arrow`, one `pyarrow.ipc.new_file` IPC file per model. Each file has 110 rows and exactly these columns:

- `x`, `y`, `z` (float64): published coordinates, unchanged;
- `chr` (string): `chr8`;
- `coord` (int64): bead start in bp, from 127,200,000 through 127,745,000.

Model ID, cell line, locus, hg38 assembly, resolution, and source are stored in Arrow schema metadata. Every output is read back and checked. The full conversion produces **33,610,000 bytes (32.1 MiB) of Arrow data** in 5,000 files. Set `MAX_STRUCTURES` near the top to a small integer for a quicker trial; `None` means the full 5,000-model ensemble.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12+, `uv`, and network access are required. Marimo, NumPy, and PyArrow are declared inline. Downloads and results stay in the git-ignored `data/` and `out/` folders next to the notebook.

## Caveats

- The CSV does not name coordinate units. The paper uses an 80 nm Euclidean-distance contact threshold and the portal labels distances `nm`; coordinates are retained unchanged under that convention.
- `pid` determines bead order but is not a genomic coordinate. Per-bead `coord` values are derived from the portal's 5 kb mapping rather than supplied explicitly in the CSV.
- `expected_bytes` validates the current cached example. If the portal changes that example, update this value after inspecting the new download. For another locus, edit `EXAMPLE` and set `is_example=False` unless it is one of the site's five listed examples. Every locus request returns 5,000 models, so long loci can be very large.
- The separate NPZ API contains pairwise distance matrices, not coordinates, and is not converted.
