# Stevens et al. (2017)

**Paper:** “3D structures of individual mammalian genomes studied by single-cell Hi-C”  
**DOI:** [10.1038/nature21429](https://doi.org/10.1038/nature21429)  
**Data:** [GEO GSE80280](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE80280)

## Data and download

The deposit contains single-cell Hi-C-derived Nuc3D whole-genome models for eight haploid mouse embryonic stem cells (*Mus musculus*, strain 129/Ola). The genome assembly is mm10 and particles represent 100 kb bins. Each cell has one gzipped PDB with ten `MODEL` coordinate sets.

The notebook downloads the eight `GSM2219497`–`GSM2219504` `*_genome_structure_model.pdb.gz` files individually into `data/`: **38,024,157 bytes (36.3 MiB)** total, cached on later runs. It does not download the eight roughly 2.6 GB HDF5 files or the 21.1 GB series tar archive; the PDBs already contain the coordinates and genomic starts needed here.

## Output

A full run writes **80 Apache Arrow IPC files**, one per cell/model, to `out/` as `GSM…_cell_N_model_MM.arrow`. The total output is about 83 MB. Each file has:

- `x`, `y`, `z`: float64 coordinates copied unchanged from the PDB;
- `chr`: string chromosome (`chr1`–`chr19`, `chrX`), decoded from chain `a`–`t`;
- `coord`: int64 genomic bin start in bp, copied from the PDB's extended final field.

All 20 chromosomes are present. Depending on the cell, a model has 25,693–25,724 particles (2,057,060 rows across the full run). Both restrained `N` and unrestrained backbone `C` particles are retained. Cell/model identifiers and source details are also stored in Arrow schema metadata.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete conversion:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts all 80 structures. Set it to a small positive integer for a trial; the small set of eight source files is still downloaded in full. The notebook validates every output it writes by reopening it and checking its schema, values, and ranges.

## Caveats

GEO does not specify the coordinate units, so the notebook does not assign or rescale them. The supplied base-pair positions are used directly rather than inferred from the approximate residue number or a zero-based chromosome origin. The ten models per cell are kept separate, not averaged or flattened into one structure.
