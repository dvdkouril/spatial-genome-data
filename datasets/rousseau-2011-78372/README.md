# Rousseau et al. (2011): differentiated THP-1 HOXA ensemble

- **Paper:** *Three-dimensional modeling of chromatin structure from interaction frequency data using Markov chain Monte Carlo sampling*
- **DOI:** [10.1186/1471-2105-12-414](https://doi.org/10.1186/1471-2105-12-414)
- **Data:** [PMC Additional file 8](https://pmc.ncbi.nlm.nih.gov/articles/PMC3245522/bin/1471-2105-12-414-S8.ZIP)

## Data

The supplement contains MCMC5C models inferred from 5C data for the human HOXA
locus on chromosome 7 in PMA-differentiated THP-1 cells. It has **501 numbered
ensemble models** (`structure_0000.pdb`–`structure_0500.pdb`) and **one
best-structure model**. Each has 41 beads representing modeled BglII fragments.
The supplied map gives one genomic position per bead, from 27,079,118 to
27,220,563 bp; spacing is variable, so this is not a fixed-bp resolution.

The ZIP is **540,735 bytes (528.1 KiB)**, about 1.9 MB uncompressed. The notebook
uses only its PDB files and genomic position map, not the PyMOL session or gene
annotation file. The shorter PMC link above currently returns 404. The notebook
uses PMC's equivalent `/articles/instance/3245522/bin/` route and handles its
normal browser proof-of-work download step. It caches the archive in `data/` and
validates its size and SHA-256.

## Output

One Arrow IPC file per PDB model is written to `out/`, using the PDB stem as its
name (for example, `structure_0000.arrow` and
`best_structure_THP-1_diff.arrow`). A complete run produces **502 files and
20,582 rows**, with 41 rows per file. Columns are:

- `x`, `y`, `z` (`float64`): published coordinates, unchanged;
- `chr` (`string`): `chr7`, from the paper's study metadata;
- `coord` (`int64`): the bead's position from the supplied map.

The tested full run had global coordinate ranges x 1.000–6.682, y 1.000–7.337,
and z 1.000–7.025. Output totals about 3.5 MB.

## Run

```sh
uv run notebook.py
# or, interactively:
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts the complete supplement. Set it to
a small non-negative integer for a quick run. Existing downloads are reused.

## Caveats

- The genome assembly is not declared in the PDB files or map. Do not assume the
  positions are GRCh38; the assembly needs confirmation from the original 5C
  study before comparing with assembly-specific annotations.
- The map supplies single positions, not fragment start/end intervals. They are
  copied to `coord` as the published bead locations.
- Coordinate units are undeclared model-space units; PDB ångström conventions
  should not be assumed. No rescaling is done.
- `LIG`, chain `A`, atom name `C`, occupancy, and B-factor are placeholders.
  `structure_0000` is an initial, near-collapsed model and is retained as part of
  the deposit.
- If PMC changes its download challenge, manually save Additional file 8 as
  `data/1471-2105-12-414-S8.ZIP`; conversion does not otherwise need network
  access.
