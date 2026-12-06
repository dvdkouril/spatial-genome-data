# Philipp et al. 2026 — dinoflagellate chromosome structures

**Paper:** Lucas Philipp, Georgi K. Marinov, Stephen Todd, and Stephanie C. Weber, “3D Reconstruction of Dinoflagellate Chromosomes from Hi-C Data Challenges the Cholesteric Liquid Crystal Hypothesis.” *Nature Communications* 17, 11259 (2026).  
**Paper DOI:** [10.1038/s41467-026-78064-0](https://doi.org/10.1038/s41467-026-78064-0)  
**Data:** [10.5281/zenodo.14285613](https://doi.org/10.5281/zenodo.14285613), CC BY 4.0.

## Data and output

`notebook.py` converts all **8,165 deposited 3D structures**:

| Group | Structures | Beads / positions |
|---|---:|---|
| *Fugacium kawagutii* CSynth, 5 kb | 95 | Full assembly scaffold names and published bp starts |
| *F. kawagutii* CSynth, 100 kb | 50 | The 50 longest scaffolds |
| *Symbiodinium microadriaticum* CSynth, 5 kb | 94 | Full assembly chromosome names and published bp starts |
| *S. microadriaticum* CSynth, 100 kb | 50 | The 50 longest chromosomes |
| Simulated cholesteric liquid-crystal chromosomes | 225 | 75 each for 16, 27, and 54 discs; 5 kb model monomers |
| Human IMR90 chr21 CSynth parameter controls | 60 | hg38 positions on the 50 kb imaging-probe grid |
| Human IMR90 chr21 sequential DNA-FISH controls | 7,591 | One structure per chromosomal copy; up to 651 measured loci |

Each structure becomes `out/<unique-name>.arrow`, an Apache Arrow IPC file written with `pyarrow.ipc.new_file`. Columns are `x`, `y`, `z` (`float64`), followed by `chr` (`string`) and `coord` (`int64`) where available. `coord` is the published genomic start in bp. Resolution, source member, method, organism, and coordinate units are stored as schema metadata. Filenames include resolution, so same-named 5 kb and 100 kb models do not overwrite one another.

The simulated CLC files contain only XYZ. Their MATLAB source specifies 5,000 bp per monomer and a micrometre spatial grid, so the notebook supplies `coord = row_number * 5000` as a **synthetic model-sequence coordinate**, not an assembly alignment; it leaves `chr` out. CSynth coordinates remain in arbitrary CSynth units. FISH coordinates are nanometres and are not rescaled. Undetected FISH probes (non-finite XYZ) are omitted rather than interpolated; copies therefore have 3–651 valid rows in the complete table.

The positive-control archive was not in the initial structure inventory but does contain structures. Its FISH data come from Su et al., *Cell* (2020), [10.1016/j.cell.2020.07.032](https://doi.org/10.1016/j.cell.2020.07.032), and are redistributed in this Zenodo deposit.

## Downloads

The notebook downloads four ZIPs into `data/` (about **2.60 GB total**, each below 5 GB), verifies published MD5 checksums, and skips verified existing files:

- `CSynth 3D skawagutii.zip` — 1,187,343,711 bytes
- `CSynth 3D smicroadriaticum.zip` — 1,322,535,116 bytes
- `Simulated CLC Chromosomes.zip` — 13,976,358 bytes
- `Positive_Control_Su_Cell_2020.zip` — 76,754,438 bytes

Coordinate files are streamed directly from the ZIPs; the archives are not unpacked. Most of the large CSynth downloads consists of contact-probability files. The record's 5.35 GB Hi-C archive, assemblies, RNA-seq, TADs, spreadsheets, contact matrices, and images are not needed or downloaded.

## Run

```bash
uv run notebook.py
# or, to edit interactively:
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts everything. Set it to a non-negative integer for a test run; selection is balanced across the seven groups above (for example, `7` converts one of each). Outputs go to `out/` beside the notebook. Runs do not delete stale outputs that are outside the current selection; remove `out/` yourself when switching from a full run to a limited run if a clean directory is needed.
