# Ay et al. (2014) — *P. falciparum* 3D genome models

**Paper:** Ferhat Ay et al., “Three-dimensional modeling of the *P. falciparum* genome during the erythrocytic cycle reveals a strong connection between genome architecture and gene expression.” *Genome Research* 24:974–988 (2014). DOI: [10.1101/gr.169417.113](https://doi.org/10.1101/gr.169417.113).

**Dataset link:** <http://www.genome.org/cgi/doi/10.1101/gr.169417.113>  
**Authors’ data page:** <https://noble.gs.washington.edu/proj/plasmo3d/>

## Data

The page provides three deposited coordinate tables for *Plasmodium falciparum* strain 3D7 (PlasmoDB v9.0): ring (`RINGS`), cross-linked trophozoite (`TROPHOZOITES-XL`), and schizont (`SCHIZONTS`). Each is one genome-wide model inferred from tethered conformation capture/Hi-C data at nominal 10-kb resolution, with 2,337 beads across 14 chromosomes. The paper describes optimizing populations of 100 structures per stage; the project page exposes one coordinate table per stage, so these three tables are the structures converted here.

The notebook downloads the tab-delimited `3D_coord.txt` files into `data/` (82,473, 82,708, and 82,724 bytes; 247,905 bytes total). Existing complete files are reused. It does not need the larger PDB visualizations, whose `NOD`/`EDG` pseudoatoms lack explicit genomic positions.

## Output

`out/RINGS.arrow`, `out/TROPHOZOITES-XL.arrow`, and `out/SCHIZONTS.arrow` are Arrow IPC files, one per developmental stage, written with `pyarrow.ipc.new_file`. Every file has 2,337 rows and these non-nullable columns:

- `x`, `y`, `z` (`float64`): published spatial coordinates, unchanged;
- `chr` (`string`): `chr1`–`chr14`;
- `coord` (`int64`): zero-based genomic start of the 10-kb bin in bp, derived as `floor(midOf10kb / 10000) * 10000`.

This start calculation also handles the published midpoints of shorter terminal bins. The source does not document spatial units, so no physical-unit conversion is applied. Genomic `coord` identifies a window, not an individual base; the original terminal-bin midpoints are not retained as an extra column.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run end to end:
uv run notebook.py
```

Dependencies are declared in the notebook’s PEP 723 header. `MAX_STRUCTURES = None` converts all three stages; set it to a small integer for a test run. Downloads and outputs stay beside the notebook in the git-ignored `data/` and `out/` directories. The final notebook cell reopens the Arrow files and checks their schemas and contents.
