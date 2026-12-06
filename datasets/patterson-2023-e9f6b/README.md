# Patterson et al. (2023) hPSC chromatin traces

**Paper:** Benjamin G. Patterson et al., “Female naïve human pluripotent stem cells carry X chromosomes with Xa-like and Xi-like folding conformations,” *Science Advances* 9, eadf2245 (2023). DOI: [10.1126/sciadv.adf2245](https://doi.org/10.1126/sciadv.adf2245).

**Data:** [Wang Lab hPSC resources](https://campuspress.yale.edu/wanglab/hpsc), which link to the [trace archive](http://192.99.37.111/downloads/hPSC/hPSC_trace_data_4DN_updated.zip).

The deposit contains human chrX folding conformations measured by sequential DNA-FISH chromatin tracing in naïve and primed H7, H9, and HES3 embryonic stem cells and IMR90 induced pluripotent stem cells. Conditions include 5iLA, 5iLAF, and 4iLAF+tMEKi culture, with XIST- and ATRX-labelled subsets. The experiment targeted the central 100 kb of 40 TADs across chrX at roughly 4 Mb genomic resolution. There are **10,835 individual chromosome traces and 360,634 observed loci** in 21 FOF-CT v0.1 CSVs; traces have 10–40 detected loci. The assembly is **hg18** and XYZ units are **microns**.

## Download and conversion

The notebook downloads only `hPSC_trace_data_4DN_updated.zip` into `data/`: **8,485,759 bytes (8.1 MiB)**, expanding to 25,157,829 bytes of CSV data. Existing files are reused after size and SHA-256 checks. The separate 313,961,271-byte MATLAB analysis-code archive is not needed.

Each `Trace_ID` is treated as one structure. The notebook writes **one Arrow IPC file per trace**, named like `out/H7_D6_XISTplus_trace_0001.arrow`, using `pyarrow.ipc.new_file`:

- `x`, `y`, `z`: float64, source coordinates unchanged in microns;
- `chr`: string chromosome (`chrX` in this deposit);
- `coord`: int64 source `Chrom_Start` in bp;
- `coord_end`: int64 source `Chrom_End`, retained because the intervals are irregular.

Source condition, unedited description, trace ID, hg18 assembly, units, and file provenance are stored in Arrow schema metadata. Source row order is preserved. Every selected output is read back and validated. The full validation run produced 10,835 files totaling 58,662,182 bytes (55.9 MiB).

## Run

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells without opening the editor:
uv run notebook.py
```

Python 3.12+ and `uv` are required; Marimo, NumPy, and PyArrow are declared inline. `MAX_STRUCTURES = None` near the top converts all 10,835 traces. Set it to a small integer for a trial. Downloads and outputs stay in the git-ignored `data/` and `out/` directories beside the notebook. A limited rerun does not remove Arrow files from earlier runs.

## Caveats

- Only detected loci are present. There is no interpolation to 40 points, no fixed-width genomic binning, and no reordering or unit conversion.
- `coord`/`coord_end` remain hg18 as published. The CSVs do not document whether intervals are zero- or one-based or their end inclusivity, so the convention is not inferred.
- The pooled `H9 all naive` CSVs and every other source file are converted as published; potentially redundant traces across files are not deduplicated.
- H7 samples include the derivative/X-deleted chromosomes described in the paper. They are retained rather than biologically filtered.
- The raw source server supports HTTP rather than HTTPS. The notebook pins the archive's byte size and SHA-256 digest to detect incomplete or altered downloads.
