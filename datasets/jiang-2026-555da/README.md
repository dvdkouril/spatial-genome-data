# scNucleome: human frontal-cortex 3D genome models

**Paper:** Wen-Jie Jiang et al., “Harmonizing single-cell 3D genome data with STARK and scNucleome,” *Genome Biology* (2026). DOI: [10.1186/s13059-026-03938-x](https://doi.org/10.1186/s13059-026-03938-x).

**Data:** [scNucleome](http://scnucleome.com/), a portal holding uniformly processed single-cell 3D-genome datasets from multiple studies. This notebook converts its **GSE130711 / Human frontal cortex / sn-m3C** example, not the entire portal. The original human prefrontal-cortex study used single-nucleus methyl-3C sequencing; scNucleome used NucDynamics to model cell-type structures at 100-kb genomic resolution.

The API currently supplies 13 PDBs (Astro, Endo, L23, L4_100, L5_100, L6, MG, MP, Ndnf, OPC, Pvalb, Sst, and Vip). Each contains five alternative `MODEL` conformations, giving **65 structures**. A structure has 29,162–29,194 beads on chr1–chr21 and chrX; chr22 and chrY are absent.

## Download and output

The notebook requests paths from `POST https://wulab.bjmu.edu.cn/scnucleome/api/get_pdb_path/`, checks each file size with HEAD, and caches the PDBs under `data/`. The complete example is **203,300,004 bytes (203.3 MB)**; individual PDBs are about 15.6 MB. Existing files with matching sizes are skipped.

Each `MODEL` becomes one `out/GSE130711_Human_frontal_cortex_sn_m3c_<cell-type>_model_<N>.arrow` file, written with `pyarrow.ipc.new_file`:

- `x`, `y`, `z`: float64 coordinates copied unchanged;
- `chr`: string chromosome name;
- `coord`: int64 zero-based genomic start in bp, copied from the PDB's extended final integer field (100,000-bp spacing, with gaps).

The full run produced 65 Arrow files (76.8 MB), totaling 1,896,480 rows. `MAX_STRUCTURES = None` near the top converts all models; set it to a small integer for a shorter trial. The limit applies to models, so only enough leading PDBs are downloaded.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run non-interactively:
uv run notebook.py
```

Python 3.12+ and `uv` are required. Marimo, PyArrow, and NumPy are declared inline. Inputs and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook.

## Caveats

- The PDBs do not state their assembly. Their extents fit **hg38**, consistent with the paper's hg38/mm10 workflow, and the converter validates starts against hg38 lengths. However, scNucleome's separate HiGlass view is hard-coded to hg19 annotations for this entry; verify this conflict before joining external genomic tracks.
- NucDynamics numbers chain letters only for chromosomes present. Here `a`–`u` mean chr1–chr21 and `v` means **chrX**, not chr22. This mapping is specific to the selected example.
- The five models per PDB are alternative conformations of a cell-type model, not five named biological replicate cells.
- Coordinate units and physical calibration are not stated in the PDBs. Values are not rescaled; coordinate ranges differ substantially among cell types.
- Portal content and availability may change. Delete a cached PDB to force a fresh download after an upstream update.
