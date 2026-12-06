# Beckwith et al. (2025) mitotic DNA traces

- **Paper:** Kai Sandvold Beckwith et al., “Nanoscale DNA tracing reveals the self-organization mechanism of mitotic chromosomes,” *Cell* (2025). DOI: [10.1016/j.cell.2025.02.028](https://doi.org/10.1016/j.cell.2025.02.028).
- **Dataset:** [10.6084/m9.figshare.27003022](https://doi.org/10.6084/m9.figshare.27003022).

## Data

Experimental multiplexed DNA-FISH/LoopTrace measurements in human HeLa Kyoto cells: **28,379 single-cell 3D traces** and **3,302,562 locus rows**, across cell cycle phases and wild-type, SMC4-depleted, and TSA-treated cells. Whole chromosomes 2 and 14 were traced at 1 Mb resolution; six regional libraries were traced at approximately 200 kb or 12 kb resolution. Coordinates are global fit positions in nanometres.

The CSV libraries are `Chr2_full`, `Chr14_full`, `Chr2_12Mb`, `Chr14_11Mb`, `Chr18_13Mb`, `Chr5_1MB`, `Chr2_1MB`, and `Chr14_1MB`. The archive README calls the intermediate-resolution chromosome 18 and 14 libraries `Chr18_11Mb` and `Chr14_10Mb`; conversion follows the actual CSV values instead.

## Download and output

The notebook downloads `mitofold1_data_code.zip` (**164.8 MB**, MD5 checked) into `data/`, then extracts only `exp_data/mitofold_traces.csv.gz` (**162.1 MB**) and its README. The optional movie and analysis code are not downloaded or extracted separately. Existing complete files are reused.

Each numeric `trace_id` produces `out/trace_<id>.arrow`, written with `pyarrow.ipc.new_file`. A full run produces **28,379 files, 277.6 MB** uncompressed, with:

- `x`, `y`, `z`: float64, unchanged source coordinates in nm;
- `chr`: string (`chr2`, `chr5`, `chr14`, or `chr18`), parsed from `region`;
- `coord`: nullable int64, the source `g_pos` in bp;
- `frame`: nullable int64, retained as source provenance;
- `QC`: int64, retained without filtering.

`trace_id`, `exp`, `position`, `cell_type`, `nuc_label`, `phase`, and `region` are stored in Arrow schema metadata.

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute the complete conversion:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts everything. Set it to a small integer for a test; previous output files are not deleted.

## Caveats

- The genome assembly is not identified in the deposit; positions are copied, not lifted over or otherwise interpreted.
- All **1,680,912 QC=1** and **1,621,650 QC=0** rows are retained. This includes coordinate outliers; for example, one QC=0 row has z = −1,194,431.6 nm. Review and filter `QC` downstream if appropriate.
- **18,879 rows have null `coord`**, one terminal QC=0 row in each regional trace. Their numeric coordinates remain, and `chr` is still known. Whole-chromosome rows have null `frame` values.
- Rows are ordered by genomic position, not `frame`, because frame numbers repeat in regional traces and are absent from whole-chromosome traces.
