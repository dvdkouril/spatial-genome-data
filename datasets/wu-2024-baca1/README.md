# Wu et al. (2024) LiMCA 3D genome structures

**Paper:** Honggui Wu et al., “Simultaneous single-cell three-dimensional genome and gene expression profiling uncovers dynamic enhancer connectivity underlying olfactory receptor choice,” *Nature Methods* 21, 974–982 (2024). DOI: [10.1038/s41592-024-02239-0](https://doi.org/10.1038/s41592-024-02239-0).

**Data:** [BioProject PRJNA1002315](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1002315) → [GEO GSE240128](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240128).

## Data

GSE240128 is a SuperSeries; 673 of its samples have 3D structures made with LiMCA, hickit, and Dip-C at **20-kb resolution**:

- 410 mouse olfactory-epithelium samples (mm10/GRCm38).
- 263 human samples (hg38/GRCh38): 221 GM12878 and 42 haploid eHAP samples.
- Three independently reconstructed models per sample, using random seeds 1–3: **2,019 models**.
- An original hickit file and a `clean` Dip-C file for every model: **4,038 structure files**. These are two processing variants of the same models, not additional cells or replicates. `dip-c clean3` removed repetitive regions from the transformed originals.

Original files have `#chromosome` and `#unit` headers and genomic labels such as `chr1a`/`chr1b`. Clean files are headerless, have rescaled coordinates and labels such as `chr1(pat)`/`chr1(mat)`, and omit more genomic bins.

## Download and output

The notebook downloads the approximately 111-KB GEO family SOFT file, discovers structure URLs and sample metadata, then downloads selected gzip files individually into `data/`. The full set is approximately **15.6 GB compressed**; the roughly 48-GiB `GSE240128_RAW.tar` and non-structure contact-map/pairs files are not downloaded. Existing downloads are reused.

It writes one uncompressed Arrow IPC file per selected source file to `out/<source-name>.arrow` using `pyarrow.ipc.new_file`. Each file contains:

- `x`, `y`, `z` (`float64`): coordinates copied unchanged.
- `chr` (`string`): the source genomic label verbatim, including any phase suffix/tag.
- `coord` (`int64`): genomic start of the 20-kb bin in bp; gaps in the source are retained.
- `allele` (`string`, nullable): `pat`/`mat` parsed from clean labels or original `a`/`b` suffixes; null when the source label is unphased.

Arrow schema metadata records organism, assembly, GSM accession, sample title, model/random seed, processing variant, source URL, and the original hickit `#unit` when present. A full conversion will also need roughly **40–50 GB** for Arrow output.

## Run

Python 3.12+ and `uv` are required; dependencies are declared inline.

```sh
uvx marimo edit --sandbox notebook.py
# or execute all cells:
uv run notebook.py
```

`MAX_STRUCTURES = None` near the top converts all 4,038 files. Set it to a small integer for a trial. `SAMPLE_ACCESSIONS` can optionally restrict conversion to a set of GSM accessions, for example `{"GSM7678878", "GSM7682272"}`. Downloads and outputs stay beside the notebook in the git-ignored `data/` and `out/` directories.

## Caveats

Coordinates are not rescaled by the notebook, and physical coordinate units are not specified in the source files. Consequently, original and clean coordinate ranges differ; do not concatenate the two variants into one structure. Assembly names come from GEO rather than the individual text files. The paper used a customized hg38 reference for eHAP's t(9;22) Philadelphia chromosome, so standard-hg38 interpretation needs care for that cell line.
