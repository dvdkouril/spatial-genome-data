# Chiang et al. (2024): 3DGene

**Paper:** “Genome-wide chromosome architecture prediction reveals biophysical principles underlying gene structure.” Chiang et al., *Cell Genomics* (2024). [DOI: 10.1016/j.xgen.2024.100698](https://doi.org/10.1016/j.xgen.2024.100698)  
**Structures:** <https://3dgene.igc.ed.ac.uk/>  
**Companion data/code:** [Edinburgh DataShare, DOI: 10.7488/ds/7821](https://doi.org/10.7488/ds/7821)

## Data

3DGene contains predicted 3D chromosome architecture for human GM12878 lymphoblastoid cells (hg19), generated with the HiP-HoP polymer model. The portal reports 10,742 active genes and three representative topologies per gene. Each gene was simulated 600 times; the online topologies summarize common promoter–partner interaction networks. A bead represents 1 kbp.

Because this is a queryable portal, the notebook demonstrates representative downloads rather than mirroring the database. It selects **GAPDH, CD40, ZBTB5, TERF1 and PTPN22**, on five chromosomes, and converts all three public CIF topologies for each: **15 structures**.

It downloads:

- 15 small CIF files directly from the portal (243,756 bytes total);
- `fig4.tar.gz` from DataShare (125,527 bytes), for topos sizes and independent partner-coordinate checks;
- portal gene metadata and Ensembl GRCh37 strand records for the five genes.

All downloads together are about **389 kB** and are cached in `data/`. Raw downloads of all 600 simulations or arbitrary portal loci require the portal's email request form and are not automated.

## Output

`out/<Ensembl>_<gene>_topo_<1-3>.arrow` contains one Arrow IPC file per CIF, written with `pyarrow.ipc.new_file`. The selected genes produce:

| Gene | Chromosome | Rows per topology | `coord` span (first–last bead, hg19 bp) |
|---|---|---:|---:|
| GAPDH | chr12 | 503 | 6,339,000–6,841,000 |
| CD40 | chr20 | 273 | 44,589,000–44,861,000 |
| ZBTB5 | chr9 | 393 | 37,302,000–37,694,000 |
| TERF1 | chr8 | 410 | 73,777,000–74,186,000 |
| PTPN22 | chr1 | 388 | 114,196,000–114,583,000 |

Columns are float64 `x`, `y`, `z`; string `chr`; int64 `coord`; plus original int64 `bead_id` and string `bead_type`. `coord` is the 0-based start of each consecutive 1 kbp bin. Arrow schema metadata records source URLs, locus bounds, assembly and coordinate conventions.

The CIF does not explicitly store locus origins. The notebook reconstructs them from the hg19 gene position, strand, bead colors and the companion topos/partner tables. The online CIF includes 100 kbp on both sides of the topos. Every selected structure must have a unique valid solution; exact supplementary partner tables independently verify ZBTB5, TERF1 and PTPN22, while GAPDH and CD40 use the same gene/topology invariants.

## Run

```sh
uv run notebook.py
# or edit interactively:
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts all 15; set it to a small integer for a quick run. Existing downloads are skipped. The notebook reads each Arrow file back and checks its schema, finite coordinates and genomic bins.

## Caveats

- These are model predictions, not experimentally measured coordinates.
- Cartesian values are copied unchanged in simulation units σ. The paper does not fix σ before simulation; it estimates a locally varying physical bead size, typically about 20–30 nm. The CIF values must not silently be interpreted as ångström.
- `type_symbol` is a CPK display-color code, not a chemical atom type (for example, O means coding region and S means promoter/interaction partner).
- Coordinate reconstruction is evidence-backed inference. Review the origin checks before extending `EXAMPLES` to other genes.
