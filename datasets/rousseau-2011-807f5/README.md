# Rousseau et al. (2011), HB-1119 HoxA ensemble

**Paper:** Marc Rousseau et al., “MCMC5C: a Bayesian framework for the analysis of 3D chromatin structure.” *BMC Bioinformatics* 12, 414 (2011). DOI: [10.1186/1471-2105-12-414](https://doi.org/10.1186/1471-2105-12-414).

**Dataset:** [PMC supplementary archive 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC3245522/bin/1471-2105-12-414-S4.ZIP). That old URL now returns 404; the notebook uses the [publisher's equivalent ZIP](https://static-content.springer.com/esm/art%3A10.1186%2F1471-2105-12-414/MediaObjects/12859_2011_4879_MOESM4_ESM.ZIP).

## Data

The archive contains MCMC5C models of the human HoxA locus on chromosome 7 in the HB-1119 MLL-ENL fusion cell line, derived from BglII 5C data. There are **501 numbered PDBs** (`structure_0000`–`structure_0500`) and a separate best-structure PDB. Each has 41 beads representing 5C fragments over approximately 142 kb; the supplied positions span 27,079,118–27,220,563 bp. The paper describes 500 posterior samples, so the archive's extra `structure_0000` is intentionally retained too.

The download is **526,250 bytes (about 514 KiB)**. The notebook reads the ZIP directly without extracting its PDBs. A PyMOL session and gene-position annotations are also included. The session's `gold_standard` object matches the best PDB at the published three-decimal precision, so it is checked but not written as a duplicate structure.

## Output

`out/` contains one Arrow IPC file per PDB: **502 files** with names such as `best_structure_HB1119.arrow` and `structure_0000.arrow`. Every file has 41 rows and these columns:

- `x`, `y`, `z`: float64, exactly the published PDB values;
- `chr`: string, `chr7` for every bead;
- `coord`: int64, the fragment's position from `genomicPositionMap_HB1119.txt` (27,079,118–27,220,563 bp).

Source provenance, PDB model index and log probability are stored as Arrow schema metadata. Set `MAX_STRUCTURES` near the top of `notebook.py` to a small integer for a partial run; `None` converts everything.

## Run

```sh
uv run notebook.py
uvx marimo edit --sandbox notebook.py
```

The archive is downloaded into `data/`; existing downloads are reused after size and SHA-256 checks. No separate extraction or PyMOL installation is needed.

## Caveats

- The paper/deposit does not state the genome assembly. **hg18 was inferred independently**: all 41 supplied positions match BglII sites in the UCSC hg18 sequence with the same three-base offset from motif starts, and every motif in the mapped interval is represented. The published positions are copied unchanged, not shifted or converted to another assembly.
- `coord` is the archive's single genomic position for each fragment, not a fragment start/end interval.
- The physical Cartesian coordinate units are not documented. Values are not rescaled or interpreted as angstroms.
