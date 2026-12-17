# Philipp et al. (2026): dinoflagellate chromosome models

**Paper:** Lucas Philipp et al., “3D Reconstruction of Dinoflagellate Chromosomes from Hi-C Data Challenges the Cholesteric Liquid Crystal Hypothesis,” *Nature Communications* 17 (2026). DOI: [10.1038/s41467-026-78064-0](https://doi.org/10.1038/s41467-026-78064-0).

**Data:** [Zenodo record 17913998](https://doi.org/10.5281/zenodo.17913998), CC-BY-4.0. This deposit contains population-based Integrative Genome Modeling (IGM) conformations from Hi-C data for *Fugacium kawagutii*, *Symbiodinium microadriaticum*, and *Breviolum minutum*, plus synthetic cholesteric liquid-crystal (CLC) controls.

## Structures

The notebook converts all **1,100 distinct numbered text models**: 11 groups of 100. The groups have these bead counts, chromosome labels, and genomic bin sizes:

| Output prefix | Beads/model | `chr` | Bin size |
| --- | ---: | --- | ---: |
| `f_kawagutii_chr1_5kb_adaptive` | 3,503 | `chr1_name` | 5 kb |
| `s_microadriaticum_chr1_5kb` | 3,856 | `chr1_pilon` | 5 kb |
| `b_minutum_HIC_SCAFFOLD_2_5kb_final` | 2,315 | `HIC_SCAFFOLD_2` | 5 kb |
| `b_minutum_HIC_SCAFFOLD_2_5kb_old` | 2,315 | `HIC_SCAFFOLD_2` | 5 kb |
| `f_kawagutii_chr1_100kb` | 175 | `chr1_name` | 100 kb |
| `f_kawagutii_chr2_100kb` | 172 | `chr2_name` | 100 kb |
| `f_kawagutii_chr3_100kb` | 163 | `chr3_name` | 100 kb |
| `s_microadriaticum_chr1_100kb` | 193 | `chr1_pilon` | 100 kb |
| `s_microadriaticum_chr2_100kb` | 143 | `chr2_pilon` | 100 kb |
| `s_microadriaticum_chr3_100kb` | 139 | `chr3_pilon` | 100 kb |
| `clc_control` | 3,000 | not supplied | not supplied |

There are 900 current Hi-C-based models, 100 older *B. minutum* models in `coordinates_old`, and 100 CLC controls. Intermediate `.hss` optimization checkpoints, matrices, plots, and scripts are not converted.

## Download and run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete conversion:
uv run notebook.py
```

The first run downloads `data/IGM - zenodo.zip` (1,477,728,935 bytes; 1.38 GiB; about 2.15 GiB uncompressed). Its expected size and MD5 are checked. Later runs reuse it. Models are read directly from the ZIP; the whole archive is not unpacked. No single file over 5 GiB is downloaded.

`MAX_STRUCTURES = None` near the top converts everything. Set it to a small integer for a trial run; this limits conversion, not the shared archive download. Outputs go to `out/` beside the notebook.

## Output

`out/<group>_<000-099>.arrow` contains one model, written with `pyarrow.ipc.new_file`. Biological models have `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64, zero-based genomic bin start in bp). CLC models omit `chr` and `coord`. Source paths and model indices are in Arrow schema metadata.

A complete run writes **1,100 files and 1,597,400 rows** (70,266,520 bytes). Coordinates are preserved as published, without centering, rotation, or scaling. The source does not state their physical units.

## Mapping and caveats

- Final HSS files provide `index/start` and full chromosome names. Legacy names such as `chr1_name` and `chr1_pilon` are deliberately retained.
- The *S. microadriaticum* 5-kb group lacks HSS metadata. Its `.xyz` export exactly duplicates model 0's XYZ text columns and supplies bin ends from 5,000 to 19,280,000 bp; subtracting the 5-kb bin size gives starts from 0 to 19,275,000 bp. The `.xyz` is therefore not emitted as an extra model.
- The source directory `b_minutum_chr1_5000` is internally labeled `b_minutum_chr2` / `HIC_SCAFFOLD_2`. The internal configuration takes precedence over the directory typo. Its short HDF5 `chromstr` value is truncated and is not used.
- `coordinates_final` is the preferred *B. minutum* set. The distinct `coordinates_old` set is retained for completeness.
- The paper describes a 20-Mb, 4,000-monomer CLC generator, but the deposited control coordinates have 3,000 beads and no chromosome/bin mapping. Genomic positions are therefore not guessed.
