# enhancer3D archaic and modern human chromatin models

**Paper:** Michal Wlasnowolski et al., “enhancer3D: 3D chromatin structures and enhancer-promoter distance profiles for archaic and modern human genomes,” *Nucleic Acids Research* 54(D1), D1046–D1052. [DOI: 10.1093/nar/gkaf1256](https://doi.org/10.1093/nar/gkaf1256)  
**Data:** [enhancer3D download page](https://3dgnome.mini.pw.edu.pl/old/download_enhancer3D/) (the [link in the paper](https://3dgnome.mini.pw.edu.pl/enhancer3D/) redirects to the old site).

The structures are human **hg38** bead-polymer models predicted with cudaMMC/3D-GNOME from high-confidence CTCF ChIA-PET interactions. They cover GM12878 lymphoblastoid cells, H1-ESC embryonic stem cells, and HFFC6 foreskin fibroblasts. Regional ensembles (up to 100 models per region) compare modern reference chromatin with chromatin modified in silico by Denisovan or Neanderthal structural variants. Full-chromosome ensembles are also provided for the three modern cell lines. Coordinates use **arbitrary model units**.

## Downloads and scope

The nine regional ZIPs total **15.14 GB** and contain **323,200 mmCIF structures** (about 56.2 GB uncompressed). The notebook streams individual members rather than extracting whole archives.

| Cell line | Reference | Denisovan | Neanderthal |
|---|---:|---:|---:|
| GM12878 | 37,100 models / 1.74 GB | 37,300 / 1.81 GB | 35,200 / 1.72 GB |
| H1ESC | 36,700 / 1.71 GB | 37,200 / 1.80 GB | 35,100 / 1.71 GB |
| HFFC6 | 35,100 / 1.51 GB | 35,500 / 1.60 GB | 34,000 / 1.54 GB |

The three full-chromosome downloads are **15.64–15.88 GB each**. Despite their `.zip` suffix, they are gzip-compressed **tar** streams. The notebook converts one early mmCIF member per cell line by streaming only that part; it never downloads or saves the containers. These are examples, not a full conversion or representative sample of the full-chromosome ensembles.

## Output and genomic coordinates

Each selected structure becomes one `out/<cell>_<variant>__<model>.arrow`, written with `pyarrow.ipc.new_file`, with:

- `x`, `y`, `z`: float64 coordinates, unchanged from `_atom_site.Cartn_x/y/z`;
- `chr`: string chromosome parsed from the filename.

`coord` is **omitted**: the files provide sequential bead IDs but no per-bead base-pair starts. Regional bead counts show that a fixed-width or interpolated binning would be unsafe. Regional filename intervals, ensemble member numbers, provenance, and bead-order semantics are retained in Arrow schema metadata. `CA` and `ALA` are placeholders, not protein annotations. Output names use the external archive identity because internal directories use potentially confusing names (`Deni` in Reference archives and `Deni_mod` in Denisovan archives).

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

For a small trial, set `MAX_STRUCTURES = 1` near the top. This uses HTTP range requests to cache one small mmCIF from each regional ZIP in `data/samples/`, without downloading the ZIPs, and also converts the three full-chromosome examples. With `MAX_STRUCTURES = None` (the checked-in default), the notebook downloads all nine regional ZIPs into `data/archives/` and converts every regional model; allow substantial time and additional output storage. `FULL_CHROMOSOME_EXAMPLES` controls the streamed examples separately. Existing complete downloads and valid Arrow outputs are reused.

A validation run with one regional model per archive produced **12 Arrow files** (nine regional and three full-chromosome), totaling **415,714 rows** and 13.7 MB. Regional files had 1,796–3,100 rows; full-chromosome examples had 132,419–132,487. Global x/y/z minima were `[-184.107, -125.931, -146.206]` and maxima `[176.746, 176.583, 189.517]`. All have `chr`; none has `coord`. See the notebook's final verification cell for per-file ranges, schemas, and preview rows.
