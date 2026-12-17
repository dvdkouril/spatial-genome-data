# Ay et al. 2014 — Plasmodium 3D genome models

- **Paper:** “Three-dimensional modeling of the *P. falciparum* genome during the erythrocytic cycle reveals a strong connection between genome architecture and gene expression,” *Genome Research* 24:974–988 (2014). DOI: [10.1101/gr.169417.113](https://doi.org/10.1101/gr.169417.113).
- **Data:** <http://noble.gs.washington.edu/proj/plasmo3d/> (GEO series GSE50199).
- **Organism/method:** *Plasmodium falciparum* 3D7 (PlasmoDB v9.0), tethered conformation capture/Hi-C and multidimensional scaling.
- **Structures:** one genome-wide consensus model each for ring, cross-linked trophozoite, and schizont stages. Each has 2,337 beads over 14 chromosomes at approximately 10 kb resolution.

## Download and conversion

The notebook downloads only the three tab-separated 10 kb-window coordinate tables into `data/`: `RINGS.3D_coord.txt` (82,473 bytes), `TROPHOZOITES-XL.3D_coord.txt` (82,708 bytes), and `SCHIZONTS.3D_coord.txt` (82,724 bytes), totaling 247,905 bytes. Existing files are reused.

It writes `out/rings.arrow`, `out/trophozoites_xl.arrow`, and `out/schizonts.arrow` as Arrow IPC files. Each contains 2,337 rows with `x`, `y`, `z` (float64), `chr` (string, `chr1`–`chr14`), and `coord` (int64). `MAX_STRUCTURES` near the top of the notebook can limit conversion for a trial run.

Run interactively or non-interactively from this folder:

```sh
uvx marimo edit --sandbox notebook.py
uv run notebook.py
```

## Caveats

- `coord` preserves the published `midOf10kb` **window midpoint**, not an interval start. Exact starts and terminal-window boundaries are not specified consistently enough to infer safely. This choice is explicit in the notebook and Arrow schema metadata.
- XYZ values are unchanged. The tables do not explicitly state their coordinate units.
- The PDB files use visualization-oriented pseudoatoms without direct genomic positions, and the gene-level tables represent genes rather than the 10 kb beads, so neither is converted.
- The non-cross-linked trophozoite control has no deposited 3D model.
