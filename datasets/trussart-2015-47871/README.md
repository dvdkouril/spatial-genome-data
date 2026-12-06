# Trussart et al. (2015) toy-genome structures

**Paper:** Marie Trussart et al., “Assessing the limits of restraint-based 3D modeling of genomes and genomic domains,” *Nucleic Acids Research* 43, 3465–3477 (2015). DOI: [10.1093/nar/gkv221](https://doi.org/10.1093/nar/gkv221).

**Dataset:** [3DGenomes datasets](http://www.3DGenomes.org/datasets) (now 404), recovered from the [Internet Archive ZIP capture](https://web.archive.org/web/20170422031122id_/http://sgt.cnag.cat/3dg/datasets/files/20150115_Trussart_Dataset.zip).

The structures are a synthetic, approximately 1 Mb circular chromosome, not models mapped to a real organism or assembly. Worm-like-chain simulations have densities of 40, 75, or 150 bp/nm, with and without TAD-like regions; reconstructed models were made from simulated Hi-C with TADbit. The ZIP contains **4,200 toy XYZ models** (six architectures × seven variability sets × 100 models) and **168 reconstructed XYZ models** (six architectures × seven sets × four alpha values). Models have 626, 402, or 202 beads, corresponding to bin sizes of 1,600, 2,475, and 4,950 bp. The 168 CMM files duplicate the reconstructed XYZ models.

## What the notebook does

- Downloads `20150115_Trussart_Dataset.zip` (67,132,324 bytes, 64.0 MiB) into `data/`, unless already present. It reads the ZIP directly without extracting its approximately 367 MB of contents.
- Converts every XYZ structure to one `out/<unique-model-name>.arrow` IPC file using `pyarrow.ipc.new_file`. Names preserve model kind, density/architecture, set, and alpha or model number.
- Writes `x`, `y`, `z` (float64, unchanged), `chr` (string), `coord` (int64 genomic start), and `particle_id` (int64). Original XYZ headers, source paths, and model identifiers are retained as Arrow schema metadata.
- Reads every output back and checks schemas, row counts, finite coordinates, and non-null genomic fields.

`MAX_STRUCTURES` near the top defaults to `None` for all 4,368 structures; set it to a small integer for a trial. Old unselected outputs are not deleted.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute without opening the editor:
uv run notebook.py
```

Python 3.12+, `uv`, and the inline-declared marimo, NumPy, and PyArrow dependencies are required. Both `data/` and `out/` are git-ignored.

## Caveats

- Reconstructed XYZ rows explicitly provide `crm:start-end`; their starts become `coord`. Toy XYZ rows have no genomic annotation. The paper says they use the same equal-length-bin grids, so the notebook infers toy `chr` and `coord` by copying the grid from a reconstructed model in the matching density/architecture folder. Arrow metadata marks this inference and names the grid source. `crm` is a synthetic chromosome label, not a reference assembly.
- The reconstructed `START`/`END` headers do not exactly bracket all row intervals. The per-row locus labels are preserved as authoritative.
- Coordinates are never rescaled. The toy simulation is described in nm; units for the reconstructed TADbit coordinates are not stated in the deposit. Arrow files thus retain published numeric values rather than imposing a common unit.
- Real/simulated Hi-C matrices, PDFs, and the analysis script in the ZIP are not additional 3D structures and are ignored. CMM visualization radius/RGB metadata is not transferred because the XYZ coordinates are the primary source.
