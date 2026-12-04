# Pulido-Barrera et al. chromosome V traces

**Paper:** Dania Camila Pulido-Barrera et al., “Single-molecule chromatin tracing reveals a diversity of megabase heterochromatin domains,” *Nature Structural & Molecular Biology* (2026). [DOI: 10.1038/s41594-026-01895-4](https://doi.org/10.1038/s41594-026-01895-4)  
**Data:** <https://github.com/dcpb0/Chromosome-domains.git>

The deposit contains single-molecule chromatin-tracing structures from *C. elegans* embryos. Traces cover 30 ordered locus slots on the distal right arm of chromosome V at approximately 100-kb probe resolution. Each record is one embryonic chromosome trace with 3D coordinates in micrometres and a detection mask. Genotypes are wild type (N2), `dpy-28` condensin-I mutant, and `met-2; set-25` H3K9-methylation mutant. The MVN directory contains simulation code and interaction matrices, not saved sampled structures.

## Download and output

The notebook downloads three MAT files (6,117,701 bytes, 5.84 MiB total) into `data/Data/` and reuses verified cached files:

- `WT_AllAges.mat`: 7,780 records. The current default-branch file is a two-byte placeholder, so the notebook retrieves the valid file from earlier commit `f4a7369` in the same repository.
- `dpy28_Allages.mat`: 7,811 records.
- `met2set25_Allages.mat`: 5,877 records.

There are 21,468 source records. The 830 records with no detected loci are skipped; the full conversion writes **20,638 structures** and **204,800 locus rows** (about 77 MB of Arrow file content). Each nonempty record becomes `out/<genotype>_<zero-based-model-index>.arrow`, written with `pyarrow.ipc.new_file`.

Arrow columns are:

- `x`, `y`, `z`: float64, unchanged from the MAT files (already converted to micrometres by the authors' MATLAB pipeline);
- `chr`: string, `chrV`;
- `locus_index`: int64, zero-based position in the original 30-locus arrays.

Only loci with `r == 1` are retained. Age, genotype, model index, source trace, checksum, and coordinate units are stored in Arrow schema metadata.

`coord` is omitted because exact probe starts are not in the deposit. The analysis scripts refer to the absent `30reg_Probes_startends2829_40_Ce10.txt`; their 40-value axis is subset and filtered and cannot safely be zipped to the 30-locus arrays. Approximate paper-level positions are not substituted for exact bead starts.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts everything. Set it to a small non-negative integer to convert only that many nonempty structures, in WT, dpy-28, then met-2/set-25 order. Existing downloads are reused; output files are overwritten atomically, while unrelated older outputs are not deleted.

The reviewer should especially check the historical WT provenance and the decision to omit `coord`. The broad global coordinate ranges reflect absolute microscope-image coordinates, not the extent of any single chromosome trace.
