# Shinkai et al. 2026 — fission-yeast locus trajectories

- Paper: **Integrative modeling of the genome structure and dynamics in fission yeast**, PNAS 123(37), e2612002123.
- Paper DOI: [10.1073/pnas.2612002123](https://doi.org/10.1073/pnas.2612002123)
- Data: [10.24631/ssbd.repos.2026.02.493](https://doi.org/10.24631/ssbd.repos.2026.02.493), SSBD:repository 493 (CC BY 4.0).
- Organism: *Schizosaccharomyces pombe* (fission yeast).

## Data and conversion

The deposit contains **4,751 single-locus G2-cell trajectories**, covering 131 tagged loci (62 on chromosome I, 44 on II, and 25 on III). LacO/LacI–GFP marked one locus per cell; SPB and nucleolus markers were also imaged. Deconvolved 3D images were tracked every 30 seconds for 1,800 seconds, giving 61 frames per trajectory. Tagged sites are approximately 90 kb apart; that is target spacing, not the resolution of a whole-genome bead model. These are sparse time series, **not whole-genome conformations**.

`data/data_XYZT_in_G2.zip` is the only download: **24,016,880 bytes** (22.9 MiB), SHA-256 `b6ff1f7a8485cfd8feeadbda1e063a01dc25f21fdeb2e2bba0d3f2230d6c8d09`. The notebook reads members directly from the ZIP and reuses a valid cached file. It does not download the roughly 3.9 TB of microscopy or unrelated Hi-C/PHi-C files.

PNAS Dataset S1 supplies the locus-ID, chromosome, and genomic-position lookup that SSBD lacks. Its exact 143-row, 3,838-byte CSV is embedded in the notebook (MD5 `fa6ac39f20b5c27a7eb45ee6c9db9186`) and cached in `data/`, avoiding unreliable automated supplement downloads. [Dataset S1 source](https://www.pnas.org/doi/suppl/10.1073/pnas.2612002123/suppl_file/pnas.2612002123.sd01.csv).

Each input cell file becomes `out/<locus-name>_<locus-ID>_cell_<final-cell-ID>.arrow`, written with `pyarrow.ipc.new_file`. Columns are:

- `x`, `y`, `z` (float64): published locus coordinates in micrometres, from source columns 4–6;
- `chr` (string): `I`, `II`, or `III`, mapped from locus prefixes A, B, and C;
- `coord` (int64): Dataset S1's `Genomic position [bp]`, repeated on all 61 frames;
- `frame`, `time_seconds`, `locus_name`, `locus_id`, `final_cell_id`, and `batch_tag` as additional identifiers.

SPB and nucleolus coordinates are omitted because they are different objects. Coordinates are not centred, aligned, or rescaled.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run the complete conversion non-interactively:
uv run notebook.py
```

`MAX_STRUCTURES` near the top defaults to `None` (all 4,751). Set it to a small integer for a trial. Each run removes existing `out/*.arrow` files before writing the selected set, so stale files do not survive a smaller run.

## Verified result and caveats

The full run produced and read back **4,751 Arrow files**, all with **61 rows** (289,811 rows total; about 37 MB of Arrow data). `chr` and `coord` are non-null throughout. Overall locus-coordinate ranges are:

| axis | minimum (µm) | maximum (µm) |
|---|---:|---:|
| x | 0.840055 | 80.874001 |
| y | 1.053480 | 80.722801 |
| z | 0.100000 | 7.870360 |

All rows in one output describe the same tagged locus at successive times. A static 3D viewer will show the trajectory as a point cloud; consumers wanting individual conformations or animation should group/slice by `frame` or `time_seconds`. The supplement calls `coord` a genomic position, not a bin interval, so no start/end coordinates or alternative base convention are inferred.
