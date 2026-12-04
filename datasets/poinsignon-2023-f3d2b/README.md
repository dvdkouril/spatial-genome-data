# Poinsignon et al. 2023 — fungal 3D genome models

**Paper:** “3D models of fungal chromosomes to enhance visual integration of omics data,” *NAR Genomics and Bioinformatics* 5(4), lqad104. DOI: [10.1093/nargab/lqad104](https://doi.org/10.1093/nargab/lqad104).

**Data:** [10.5281/zenodo.7740302](https://doi.org/10.5281/zenodo.7740302), resolving to Zenodo version [7778554](https://doi.org/10.5281/zenodo.7778554) (CC BY 4.0). The deposit holds 13 single-model, whole-genome PDB structures produced with the 3D Genome Builder / PASTIS-NB workflow:

- *Neurospora crassa* (nc14): three WT/HP1-deficient models; one at 10 kb and two at 50 kb resolution. Two PDBs carry H3K27 annotation in their B-factor fields.
- *Saccharomyces cerevisiae* (R64/S288C): WT and Mcd1p-depleted models at 5 kb resolution, with cohesin-anchor annotation in B-factors.
- *Schizosaccharomyces pombe* (ASM294v2.19): eight cell-cycle time points (20, 30, 40, 50, 60, 70, 80, and 120 min) at 10 kb resolution.

## Downloads and outputs

The notebook downloads the 13 PDBs and their 13 YAML configuration files (about **1.62 MB**) plus the three matching chromosome-only reference FASTAs from the authors' pinned 3DGB workflow revision (about **65.99 MB**). Files are cached in `data/`; the animations and analysis spreadsheet are not downloaded.

It writes 13 files to `out/<PDB stem>.arrow`, one per structure, using Arrow IPC. The complete conversion contains 19,931 beads and is about 0.81 MB. Every file has:

- `x`, `y`, `z` (`float64`): published PDB coordinates, unchanged;
- `chr` (`string`): `chr1` through `chrN`, decoded from the PDB chain/residue;
- `coord` (`int64`): zero-based genomic bin start in bp, at the resolution in the matching YAML file.

The [3DGB mapping](https://github.com/data-fun/3d-genome-builder/blob/4f8bc87ab4619dae52a116da04914bc5ce15ea74/scripts/convert_to_g3d.py) uses the **original atom serial**, not compressed bead order: `atom_serial - 1` indexes all chromosome bins before cleanup. The notebook subtracts each chromosome's cumulative full-bin offset from the reference FASTA. Thus serial gaps caused by removed or outlier beads remain genomic gaps; chromosome starts are not incorrectly reset to zero. Some source structures also contain interpolated beads, and these are preserved.

`MAX_STRUCTURES` near the top of the notebook can limit a trial run; its default `None` converts all 13.

## Run

```sh
uv run notebook.py
# or, interactively:
uvx marimo edit --sandbox notebook.py
```

The conversion prints a per-file summary, reads every Arrow file back, and checks its schema, values, chromosome mapping, and bin bounds.

## Caveats

The PDB coordinates have no calibrated biological distance scale and are not rescaled (despite PDB's nominal ångström convention). B-factors are visualization annotations or constants, so they are not exported. Not all genomic bins survive the authors' cleanup, and first/last bins may be absent. The filename `NCRAS_hp0...` is retained as published, although the paper calls the mutant **hpo**.
