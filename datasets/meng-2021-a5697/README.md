# Meng et al. (2021): NucDynamics models of mouse ES cell 1

**Paper:** Luming Meng, Chenxi Wang, Yi Shi, and Qiong Luo, “Si-C is a method for inferring super-resolution intact genome structure from single-cell Hi-C data,” *Nature Communications* 12, 4369 (2021). DOI: [10.1038/s41467-021-24662-z](https://doi.org/10.1038/s41467-021-24662-z).

**Data:** [TheMengLab/Nuc_3D_structure_Cell1](https://github.com/TheMengLab/Nuc_3D_structure_Cell1), pinned to commit [`6a1fb6f`](https://github.com/TheMengLab/Nuc_3D_structure_Cell1/tree/6a1fb6f556c3641be8e4e19ee2c11d84fafbbc69).

This deposit contains **NucDynamics**, not Si-C, structures: the paper's Data Availability statement puts the two methods' models in separate repositories. It holds 160 intact-genome models of one G1-phase haploid mouse embryonic stem cell (cell 1), with 20 replicas at each resolution of 10, 20, 40, 80, 160, 320, 640, and 1280 kb. Each PDB `HETATM` bead represents a genomic bin; bins can be absent.

## Download and outputs

The notebook downloads one GitHub source ZIP into `data/`: **180,568,091 bytes** (172.2 MiB), containing 160 PDB files totaling **934,078,960 bytes** (890.7 MiB) uncompressed. It reads members directly from the ZIP and skips a complete cached download.

It writes `out/cell1_<resolution>kb_replica<NN>.arrow`, one Apache Arrow IPC file per PDB model, using `pyarrow.ipc.new_file`. Every file has:

- `x`, `y`, `z` (`float64`): coordinates copied unchanged;
- `chr` (`string`): inferred chromosome labels;
- `coord` (`int64`): the published genomic bin start in bp, copied from the trailing PDB integer.

Source, resolution, replica, and interpretation notes are stored in Arrow schema metadata. The notebook reads all results back and checks schemas, row counts, nulls, finite coordinates, and coordinate ranges. `MAX_STRUCTURES = None` near the top converts all 160; set a small integer for a trial (8 selects one replica at every resolution).

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete conversion:
uv run notebook.py
```

Python 3.12 or newer and `uv` are required. Marimo, NumPy, and PyArrow are declared inline. `data/` and `out/` are git-ignored.

## Caveats

- The repository and linked paper do not specify a genome assembly. Chain mapping is inferred from chain order and lengths: `a`–`s` = `chr1`–`chr19`, `t` = `chrX`, and `u` = `chrY`.
- The trailing base-pair integer is authoritative; PDB residue numbers do not consistently encode genomic positions. The parser also handles atom serials above 99,999, which shift later PDB columns by one byte in the 10 and 20 kb files.
- Coordinate units are undocumented. Values are not rescaled or interpreted as physical Angstrom units.
- Each model has one chain-`u` bead at `chrY:0`, apparently a placeholder and often a large spatial outlier. It is retained exactly as published; filter `chr == "chrY" and coord == 0` downstream if it interferes with display.
