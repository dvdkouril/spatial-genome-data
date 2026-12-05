# Zou et al. 2016 chromatin structures

- **Paper:** Chenchen Zou, Yuping Zhang, and Zhengqing Ouyang, “HSA: integrating multi-track Hi-C data for genome-scale reconstruction of 3D chromatin structure,” *Genome Biology* 17, 40 (2016).
- **Paper DOI:** [10.1186/s13059-016-0896-1](https://doi.org/10.1186/s13059-016-0896-1)
- **Data:** [Zenodo 45513](https://doi.org/10.5281/zenodo.45513), `FISH.zip` (GPL-2.0)

## Data

The archive contains **26 predicted 3D chromatin structures** reconstructed from Hi-C data and used for FISH validation. These are consensus model coordinates, not FISH images or single-cell snapshots.

| Cell type | Organism | Chromosomes / resolution | HSA | BACH | ShRec3D | Total |
|---|---|---|---:|---:|---:|---:|
| GM06990 lymphoblastoid cells | Human | chr14 and chr22, 200 kb | 6 | 4 | 4 | 14 |
| MESC embryonic stem cells | Mouse | chr2 and chr11, 40 kb | 6 | 4 | 2 | 12 |

HSA includes HindIII-only, NcoI-only, and joint multi-track models. BACH has single-enzyme raw-map models. ShRec3D uses normalized maps; no normalized NcoI MESC map is included. The models contain 170–1,626 beads each.

## Download and conversion

`notebook.py` downloads `FISH.zip` to `data/` (9,467,724 bytes, about 9.0 MiB), verifies its Zenodo MD5, and reuses a valid cached copy. It reads the ZIP directly; extraction and the archive's FISH-distance spreadsheet are not needed.

Run all structures with:

```sh
uv run notebook.py
```

Or edit interactively:

```sh
uvx marimo edit --sandbox notebook.py
```

Set `MAX_STRUCTURES` near the top of the notebook to a small integer for a trial run. The default, `None`, converts all 26.

Outputs are written as `out/<cell>__<method>__<track>__<chromosome>__<resolution>.arrow`, one Apache Arrow IPC file per structure. Each has:

- `x`, `y`, `z`: `float64`, exactly the published coordinates;
- `chr`: `string`;
- `coord`: `int64`, the genomic bin start in bp.

A full run produces 26 files containing 18,782 beads (about 804 KiB total). The notebook reads the files back and validates their schemas, row counts, chromosomes, sorted positions, finite coordinates, and coordinate ranges.

## Position mapping and caveats

- HSA files contain `start`, `end`, `x`, `y`, `z` directly.
- BACH files contain only xyz. Their genomic bins come from the matching raw-map covariate table, whose first columns are chromosome, start, and end.
- ShRec3D `.xyz` files are bare xyz rows without XYZ headers. Their bins come from the first two (start/end) columns of the matching normalized contact map.
- Available bins differ by enzyme and normalization. For example, GM06990 HindIII chr22 has 170 BACH beads but 171 ShRec3D beads. The notebook maps each model to its own input and checks row counts; it does not copy positions between methods. `coord` is the bin start, not its midpoint, and gaps are preserved.
- Coordinates are not rotated, rescaled, or otherwise harmonized. Their units are not specified; BACH, HSA, and ShRec3D use different arbitrary scales.
- The archive does not explicitly state a genome assembly. No assembly or liftover is assumed.
- BACH `mode_loglike.txt` and `mode_nui.txt` are ancillary likelihood/covariate outputs rather than 3D structures and are excluded.
