# enhancer3D structures to Arrow

Paper: Wlasnowolski et al., **“enhancer3D: 3D chromatin structures and enhancer-promoter distance profiles for archaic and modern human genomes”**, *Nucleic Acids Research*. DOI: [10.1093/nar/gkaf1256](https://doi.org/10.1093/nar/gkaf1256).

Data: <https://3dgnome.mini.pw.edu.pl/download_enhancer3D/>

## Data and downloads

The deposit contains predicted human chromatin structures (hg38), generated with the cudaMMC simulated-annealing Monte Carlo polymer engine from CTCF ChIA-PET constraints. The regional models cover GM12878, H1-ESC and HFFc6 cells. For each cell type there are Reference, Denisovan and Neanderthal ensembles, normally with 100 candidate structures per genomic region. Regions are approximately 2 Mb and beads have 1-kb genomic spacing. Coordinates are in arbitrary model units.

The notebook supports all **323,200 CIF structures in 3,232 regional ensembles**:

| Archive family | Structures | Compressed download |
| --- | ---: | ---: |
| GM12878 Reference / Denisovan / Neanderthal | 109,600 | 5.27 GB |
| H1ESC Reference / Denisovan / Neanderthal | 109,000 | 5.22 GB |
| HFFC6 Reference / Denisovan / Neanderthal | 104,600 | 4.65 GB |

The nine ZIPs total **15.14 GB** (individual files are 1.51–1.81 GB). Small position text files are additional. A complete conversion also needs substantial space for Arrow outputs, so use `ARCHIVE_KEYS` to work in batches. Archives are downloaded lazily: a small `MAX_STRUCTURES` smoke test only downloads the first selected archive. Existing complete downloads are reused; partial downloads use `.part` files.

The three full-chromosome downloads are **not converted**. Each is 15.64–15.88 GB, above the 5 GB single-file limit. They are also gzip-compressed tar streams despite their `.zip` names, so individual members cannot be obtained by ZIP range requests. BED, BEDPE, BigBed and TSV files on the page are annotations or derived distance data, not additional 3D coordinate models.

## Output

Each input CIF becomes one Apache Arrow IPC file, `out/<cell>_<lineage>_<interval>_model<N>.arrow`, written with `pyarrow.ipc.new_file`. Columns are:

- `x`, `y`, `z` — `float64`, coordinates exactly as published, without rescaling;
- `chr` — `string`, chromosome;
- `coord` — `int64`, hg38 genomic start of the bead in bp.

CIF files do not retain genomic positions, and their filename intervals are not exact bead starts. The notebook therefore retrieves one original `.hcm.smooth.txt` position file per ensemble from the same server. It validates the representative model's XYZ values against CIF, requires equal bead counts across models, and requires exact 1,000-bp position steps. The original XYZ is written, not XYZ regenerated from the position file. Schema metadata records the exact archive member and position URL.

The `Reference` label follows the external download page. Internally those archives use a `Deni` directory/root; this packaging detail does **not** make them Denisovan models.

## Run

```sh
uv run notebook.py
# or, interactively:
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` converts every CIF in the selected regional archives. Set it to `3` for a quick test; small CIFs are selected first. `ARCHIVE_KEYS = None` selects all nine archives; for smaller runs set, for example, `ARCHIVE_KEYS = ("HFFC6_Reference",)`. Existing Arrow files are reused unless `OVERWRITE_OUTPUTS = True`.

## Verification and caveats

The development smoke test used `MAX_STRUCTURES = 3` on HFFC6 Reference models 50, 3 and 1 from chr13:64291806–66300766. It produced three 19-row Arrow files (each 3,242 bytes), all with both `chr` and `coord`. Their starts are chr13:65,638,124 and their ends are chr13:65,656,124, in exact 1,000-bp steps. Across the three structures the observed min/max ranges were x = 1.702505–9.664640, y = 0.081256–8.467466 and z = 2.334686–7.251406. Each file was reopened with `pyarrow.ipc.open_file` and its schema and rows checked.

The complete 323,200-structure conversion was not run during development. A reviewer should test at least one Denisovan and one Neanderthal ensemble as well, since those downloads use `_mod` member roots, before starting a multi-archive run. Full-chromosome conversion needs a separate streaming implementation and verified genomic-position mapping.
