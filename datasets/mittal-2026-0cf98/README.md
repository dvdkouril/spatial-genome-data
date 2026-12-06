# Mittal et al. (2026): Nanog and HoxB4 conformations

**Paper:** Rahul Mittal, Dieter W. Heermann, and Arnab Bhattacherjee, “An experimentally-informed polymer model reveals high resolution organization of genomic loci,” *Nature Communications* 17, 2338 (2026). DOI: [10.1038/s41467-026-68928-w](https://doi.org/10.1038/s41467-026-68928-w).

**Source:** [PMC supplementary source-data ZIP](https://pmc.ncbi.nlm.nih.gov/articles/PMC12979793/bin/41467_2026_68928_MOESM4_ESM.zip). The notebook downloads the identical file from the [publisher's static asset URL](https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-026-68928-w/MediaObjects/41467_2026_68928_MOESM4_ESM.zip), because PMC can return an interactive CAPTCHA to scripted downloads.

## Data

Human embryonic-stem-cell loci modeled with an experimentally informed polymer simulation. Hi-C constraints at 5 kb establish the global fold; MNase-seq nucleosome positions refine it to a nucleosome–linker (NL) model. The chain includes nucleosome beads and linker-DNA beads of about 8 bp.

The workbook contains **two final conformations**, not the full simulation ensembles:

| Structure | Locus | Beads |
| --- | --- | ---: |
| Nanog | chr12:7,750,000–7,950,000 | 9,577 |
| HoxB4 | chr17:48,500,000–48,700,000 | 8,938 |

Both span 200 kb. The paper studies additional loci and ensembles, but this deposit has no coordinate blocks for Lin28A or HoxA13.

## Download and output

The notebook downloads the **3,464,596-byte (3.30 MiB)** ZIP into `data/`, verifies its size, SHA-256, and ZIP CRCs, and reads `Source_Data/NCOMMS-25-20842C_Source_Data.xlsx` (579,775 bytes) directly from it. Existing valid downloads are skipped. The other ZIP members are contact maps, curves, histograms, radial distributions, and simulation statistics.

`out/Nanog.arrow` and `out/HoxB4.arrow` are Arrow IPC files written with `pyarrow.ipc.new_file`, one per conformation. Each contains `x`, `y`, `z` (float64) and `chr` (string), with one row per bead in the published order. Locus and gene-boundary metadata are stored in the Arrow schema.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete conversion:
uv run notebook.py
```

Set `MAX_STRUCTURES` near the top to `1` for a trial; `None` converts both structures. Inputs and outputs are resolved relative to the notebook, not the current directory.

## Caveats

- Per-bead genomic starts are not supplied. NL beads alternate between nucleosomes and variable linker segments, so the notebook does not assume equal spacing. `chr` is included, while the optional `coord` column is omitted.
- The coordinate headers do not state units. The paper discusses model distances in nm, but values are copied unchanged and the output does not assert a unit.
- The workbook does not identify a genome assembly, so neither does the output.
- The second block's title says `HoxB4Nanog`; its metadata and bead count identify it as HoxB4.
