# Rousseau et al. (2011) THP-1 HOXA ensemble

- **Paper:** Mathieu Rousseau et al., “Three-dimensional modeling of chromatin structure from interaction frequency data using Markov chain Monte Carlo sampling.” *BMC Bioinformatics* 12, 414 (2011). [DOI 10.1186/1471-2105-12-414](https://doi.org/10.1186/1471-2105-12-414)
- **Dataset:** [PMC supplementary file 7](https://pmc.ncbi.nlm.nih.gov/articles/PMC3245522/bin/1471-2105-12-414-S7.ZIP), `1471-2105-12-414-S7.ZIP`.
- **Data:** Human undifferentiated THP-1 myelomonocytes; 5C interaction data modeled with MCMC5C. The ~142 kb HOXA locus is on chromosome 7 and has 41 modeled beads at variable BglII-fragment spacing. There are 501 numbered MCMC structures plus one separate maximum-likelihood (“best”) structure: **502 structures total**.

## Download and output

The notebook downloads only the ZIP into `data/` (544,177 bytes, about 532 KiB), reusing a valid existing file. It uses the [publisher's static mirror](https://static-content.springer.com/esm/art%3A10.1186%2F1471-2105-12-414/MediaObjects/12859_2011_4879_MOESM7_ESM.ZIP) because PMC may return a CAPTCHA. The archive also contains a PyMOL session and HOXA gene annotations; these are not extra structures.

Each PDB becomes one Arrow IPC file in `out/`: `structure_0000.arrow` through `structure_0500.arrow`, plus `best_structure_THP-1_undiff.arrow`. Every file has 41 rows and exactly these columns:

- `x`, `y`, `z`: float64, copied unchanged from the PDB;
- `chr`: string, `chr7`;
- `coord`: int64, the bead's published genomic position (27,079,118–27,220,563 bp).

The model index and source provenance are stored as Arrow schema metadata.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run all cells non-interactively:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts everything. Set it to a small integer for a test; the best structure is converted first. `data/` and `out/` are git-ignored.

## Caveats

- The supplement gives one position per bead, not restriction-fragment intervals, and does not explicitly state a genome assembly. The positions and supplied HOXA transcription sites are consistent with hg18/GRCh36, whereas hg19/GRCh37 is shifted by about 33.5 kb here. Confirm the assembly before combining with other annotations.
- Coordinate units are undeclared; values are deliberately not rescaled or interpreted as angstroms.
- All published numbered samples are retained, including early/poorly mixed ones such as `structure_0000`. Use the best model or inspect sampling convergence rather than treating every sample as equally converged.
