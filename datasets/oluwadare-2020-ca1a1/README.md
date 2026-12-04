# GSDB chromosome structures

- **Paper:** Oluwadare et al., *GSDB: a database of 3D chromosome and genome structures reconstructed from Hi-C data* (BMC Molecular and Cell Biology, 2020).
- **DOI:** https://doi.org/10.1186/s12860-020-00304-y
- **Dataset link:** http://sysbio.rnet.missouri.edu/3dgenome/GSDB (redirects to https://gsdb.mu.hekademeia.org/)

## Data

GSDB is a multi-study portal, not one experiment. The paper reports over 50,000 chromosome/genome models reconstructed from 32 Hi-C datasets by 12 algorithms. The current browse page links 178 per-dataset structure archives. Most datasets are human, with some mouse; resolutions range from 25 kb to 10 Mb. Coordinates are bead models in each algorithm's native model units.

This notebook demonstrates individual downloads using four models from **human A549 cells treated with 100 nM dexamethasone for 8 hours** (`GSE92825_ENCFF056VLK`, GSDB `AU4505QU`, GEO `GSE92825`, ENCODE/GGR `ENCSR757IVO`). The selected models use hg38, vanilla-coverage normalization, and 2.5 Mb bins:

| Algorithm | Chromosome | Beads |
|---|---:|---:|
| LorDG | chr1 | 94 |
| MOGEN | chr1 | 94 |
| Chromosome3D | chr1 | 93 |
| LorDG | chr2 | 97 |

## Download and output

The four `.g.pdb` downloads total **43,872 bytes** (about 43 KiB) and are cached under `data/`. Files already present are reused. The corresponding full structure archive is 127,384,770 bytes (121.5 MiB), but is not needed. The normalized Hi-C archive for this dataset is over 5 GiB and is not downloaded.

`notebook.py` writes one Apache Arrow IPC file per model under `out/`, with `x`, `y`, `z` (`float64`), `chr` (`string`), and `coord` (`int64`). `coord` is the zero-based genomic bin start in bp. The four outputs have the row counts above and total 378 beads.

The notebook uses GSDB's **G.PDB** files rather than reconstructing genomic positions from row numbers. In this format, each ATOM coordinate record is followed by `REMARK <chromosome> <start> <end>`; these published positions preserve gaps left by filtered/low-coverage bins. The end position is not included in the requested Arrow schema.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or run the conversion non-interactively:
uv run notebook.py
```

`MAX_STRUCTURES` near the top limits the number of examples (`None` means all four). Edit `STRUCTURE_REQUESTS` to request other available models.

## Caveats

- Coordinate scales and orientations are algorithm-specific; no rescaling or alignment is applied.
- Bead counts differ because some algorithms omit additional low-coverage bins. Use the G.PDB REMARK positions, not `bead_index * resolution`.
- This is a portal example, not a bulk export of GSDB. Other requested models must have a published `.g.pdb` file and per-ATOM genomic REMARK records for this parser to apply.
