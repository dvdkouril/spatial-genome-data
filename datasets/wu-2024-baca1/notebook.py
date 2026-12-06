# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    return (mo,)


@app.cell
def _(mo):
    mo.md(
        r"""
        # Wu et al. (2024): LiMCA 3D genomes to Arrow

        Convert the 20-kb structures in [GEO GSE240128](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240128),
        linked from [BioProject PRJNA1002315](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1002315),
        for **“Simultaneous single-cell three-dimensional genome and gene expression
        profiling uncovers dynamic enhancer connectivity underlying olfactory receptor
        choice”** ([DOI](https://doi.org/10.1038/s41592-024-02239-0)).

        Each Arrow IPC file is one replicate in one processing variant, with coordinates
        copied unchanged. Three replicates per cell were reconstructed with random seeds
        1–3. Original and clean files are variants of the **same** reconstruction: the paper
        says `dip-c clean3` removed repetitive regions from the transformed original.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Use a small integer for a trial; None converts all 4,038 structure files.
    MAX_STRUCTURES = None
    # Optionally restrict discovery, e.g. {"GSM7678878", "GSM7682272"}.
    SAMPLE_ACCESSIONS = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR, SAMPLE_ACCESSIONS


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download GEO metadata and discover structures

        The small GEO family SOFT file lists each sample's supplementary-file URLs,
        organism, and assembly. Only selected `.3dg.txt.gz` files are downloaded—not the
        roughly 48-GiB series tar archive, contact maps, or pairs files. Existing files in
        `data/` are reused; new downloads are atomic and checked against `Content-Length`.
        The complete source set is about 15.6 GB compressed; allow roughly another 40–50 GB
        for uncompressed Arrow output, or use `MAX_STRUCTURES` for a bounded trial.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def download_file(url, destination):
        """Reuse a cached file or download it atomically, with three attempts."""
        if destination.exists():
            return {"status": "cached", "bytes": destination.stat().st_size}

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".part")
        last_error = None
        for attempt in range(3):
            try:
                request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                    expected_size = response.headers.get("Content-Length")
                    shutil.copyfileobj(response, output, length=1024 * 1024)
                actual_size = temporary.stat().st_size
                if expected_size is not None and actual_size != int(expected_size):
                    raise IOError(
                        f"Partial download of {destination.name}: {actual_size} of "
                        f"{expected_size} bytes"
                    )
                os.replace(temporary, destination)
                return {"status": "downloaded", "bytes": actual_size}
            except Exception as error:
                last_error = error
                temporary.unlink(missing_ok=True)
                if attempt < 2:
                    time.sleep(2**attempt)
        raise RuntimeError(f"Could not download {url}") from last_error

    SOFT_URL = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE240nnn/"
        "GSE240128/soft/GSE240128_family.soft.gz"
    )
    return SOFT_URL, download_file


@app.cell
def _(DATA_DIR, SOFT_URL, download_file):
    soft_download = download_file(SOFT_URL, DATA_DIR / "GSE240128_family.soft.gz")
    soft_path = DATA_DIR / "GSE240128_family.soft.gz"
    print(f"GEO SOFT: {soft_download['status']} ({soft_download['bytes']:,} bytes)")
    return soft_download, soft_path


@app.cell
def _():
    import gzip as _gzip
    import re as _re
    from collections import Counter, defaultdict

    STRUCTURE_NAME = _re.compile(
        r"_20kb_(?P<model>[123])(?P<clean>\.clean)?\.3dg\.txt\.gz$",
        _re.IGNORECASE,
    )
    FTP_PREFIX = "ftp://ftp.ncbi.nlm.nih.gov/"
    HTTPS_PREFIX = "https://ftp.ncbi.nlm.nih.gov/"

    def read_soft_samples(path):
        samples = {}
        current = None
        with _gzip.open(path, mode="rt", encoding="utf-8") as stream:
            for raw_line in stream:
                line = raw_line.rstrip("\r\n")
                if line.startswith("^SAMPLE = "):
                    current = line.split(" = ", 1)[1]
                    samples[current] = {}
                elif line.startswith("^"):
                    current = None
                elif current is not None and line.startswith("!"):
                    key, separator, value = line[1:].partition(" = ")
                    if separator:
                        samples[current].setdefault(key, []).append(value)
        return samples

    def discover_structures(path):
        samples = read_soft_samples(path)
        structures = []
        for gsm, sample in samples.items():
            supplementary = [
                value
                for key, values in sample.items()
                if key.startswith("Sample_supplementary_file")
                for value in values
            ]
            for ftp_url in supplementary:
                match = STRUCTURE_NAME.search(ftp_url)
                if match is None:
                    continue
                if not ftp_url.startswith(FTP_PREFIX):
                    raise ValueError(f"Unexpected structure URL: {ftp_url}")
                assemblies = [
                    value.split(":", 1)[1].strip()
                    for value in sample.get("Sample_data_processing", [])
                    if value.startswith("Assembly:")
                ]
                if len(assemblies) != 1:
                    raise ValueError(f"{gsm}: expected one genome assembly, got {assemblies}")
                filename = ftp_url.rsplit("/", 1)[-1]
                structures.append(
                    {
                        "gsm": gsm,
                        "sample_title": sample.get("Sample_title", [""])[0],
                        "sample_description": sample.get("Sample_description", [""])[0],
                        "organism": sample.get("Sample_organism_ch1", [""])[0],
                        "assembly": assemblies[0],
                        "model": int(match.group("model")),
                        "variant": "clean" if match.group("clean") else "original",
                        "filename": filename,
                        "output_stem": filename.removesuffix(".3dg.txt.gz"),
                        "url": HTTPS_PREFIX + ftp_url[len(FTP_PREFIX) :],
                    }
                )

        structures.sort(
            key=lambda row: (
                row["gsm"],
                row["model"],
                row["variant"] != "original",
                row["filename"],
            )
        )
        by_sample = defaultdict(set)
        for row in structures:
            by_sample[row["gsm"]].add((row["model"], row["variant"]))
        expected = {(model, variant) for model in (1, 2, 3) for variant in ("original", "clean")}
        incomplete = {gsm: pairs for gsm, pairs in by_sample.items() if pairs != expected}
        if incomplete:
            raise ValueError(f"Incomplete replicate/variant sets: {incomplete}")
        if len({row["output_stem"] for row in structures}) != len(structures):
            raise ValueError("Output filenames are not unique")
        return samples, structures

    return Counter, discover_structures


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, OUT_DIR, SAMPLE_ACCESSIONS, discover_structures, soft_path):
    all_samples, all_structures = discover_structures(soft_path)
    structure_samples = {row["gsm"] for row in all_structures}

    if SAMPLE_ACCESSIONS is not None:
        requested_samples = set(SAMPLE_ACCESSIONS)
        unknown_samples = requested_samples - structure_samples
        if unknown_samples:
            raise ValueError(f"Accessions without structures: {sorted(unknown_samples)}")
        filtered_structures = [
            row for row in all_structures if row["gsm"] in requested_samples
        ]
    else:
        filtered_structures = all_structures

    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    limited_structures = (
        filtered_structures
        if MAX_STRUCTURES is None
        else filtered_structures[:MAX_STRUCTURES]
    )
    selected_structures = [
        {
            **row,
            "input_path": DATA_DIR / row["filename"],
            "output_path": OUT_DIR / f"{row['output_stem']}.arrow",
        }
        for row in limited_structures
    ]
    print(
        f"Discovered {len(all_structures):,} structure files in "
        f"{len(structure_samples):,} samples; selected {len(selected_structures):,}."
    )
    return all_samples, all_structures, filtered_structures, selected_structures, structure_samples


@app.cell
def _(Counter, MAX_STRUCTURES, all_structures, mo, selected_structures):
    counts = Counter(
        (row["organism"], row["assembly"], row["variant"]) for row in all_structures
    )
    manifest_summary = [
        {"organism": organism, "assembly": assembly, "variant": variant, "files": count}
        for (organism, assembly, variant), count in sorted(counts.items())
    ]
    mo.vstack(
        [
            mo.md(
                f"GEO currently lists **{len(all_structures):,}** files. "
                f"**{len(selected_structures):,}** are selected with "
                f"`MAX_STRUCTURES={MAX_STRUCTURES!r}`."
            ),
            mo.ui.table(manifest_summary),
        ]
    )
    return manifest_summary


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert the two source variants

        Data rows are tab-separated `genomic-label, start-bp, x, y, z`.

        * **Original:** hickit 3dg; skip `#chromosome` and `#unit` headers. Labels such as
          `chr1a`/`chr1b` are retained verbatim in `chr`. The publication's conversion
          script defines suffix `a` as paternal (`pat`) and `b` as maternal (`mat`).
        * **Clean:** headerless, rescaled Dip-C 3dg with repetitive bins removed. Labels
          such as `chr1(pat)`/`chr1(mat)` are retained verbatim in `chr`.

        `coord` is the published 20-kb bin start; missing source rows are not filled.
        `allele` contains `pat`, `mat`, or null when the source label has no phase tag.
        Original sex chromosomes may therefore have null alleles. Assembly, sample,
        replicate, variant, source URL, and the original `#unit` value (when present) are
        Arrow schema metadata. No coordinate rescaling or unit conversion is performed.
        """
    )
    return


@app.cell
def _():
    import gzip as _gzip
    import math
    import re as _re

    import pyarrow as pa

    PHASED_LABEL = _re.compile(r"^[^()]+\((?P<allele>[^()]+)\)$")

    def allele_from_label(label):
        match = PHASED_LABEL.fullmatch(label)
        if match is not None:
            return match.group("allele")
        if label.startswith("chr") and label.endswith(("a", "b")):
            return {"a": "pat", "b": "mat"}[label[-1]]
        return None

    def convert_structure(record):
        x_values, y_values, z_values = [], [], []
        chr_values, coord_values, allele_values = [], [], []
        genomic_labels = set()
        comment_count = 0
        source_unit = None

        with _gzip.open(record["input_path"], mode="rt", encoding="utf-8") as stream:
            for line_number, raw_line in enumerate(stream, start=1):
                line = raw_line.rstrip("\r\n")
                if line.startswith("#"):
                    comment_count += 1
                    if line.startswith("#unit:"):
                        source_unit = line.split(None, 1)[1] if len(line.split(None, 1)) == 2 else ""
                    continue
                if not line:
                    continue
                fields = line.split("\t")
                if len(fields) != 5:
                    raise ValueError(
                        f"{record['filename']} line {line_number}: expected five tab-separated "
                        f"fields, got {len(fields)}"
                    )
                label, start, *coordinates = fields
                xyz = tuple(float(value) for value in coordinates)
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(
                        f"{record['filename']} line {line_number}: non-finite coordinate"
                    )
                position = int(start)
                if position < 0:
                    raise ValueError(
                        f"{record['filename']} line {line_number}: negative genomic start"
                    )
                x_values.append(xyz[0])
                y_values.append(xyz[1])
                z_values.append(xyz[2])
                chr_values.append(label)
                coord_values.append(position)
                allele_values.append(allele_from_label(label))
                genomic_labels.add(label)

        if not x_values:
            raise ValueError(f"{record['filename']}: no structure rows")
        metadata = {
            "paper_doi": "10.1038/s41592-024-02239-0",
            "bioproject": "PRJNA1002315",
            "geo_series": "GSE240128",
            "geo_sample": record["gsm"],
            "sample_title": record["sample_title"],
            "sample_description": record["sample_description"],
            "organism": record["organism"],
            "genome_assembly": record["assembly"],
            "resolution_bp": "20000",
            "model_replicate": str(record["model"]),
            "random_seed": str(record["model"]),
            "processing_variant": record["variant"],
            "source_filename": record["filename"],
            "source_url": record["url"],
            "chr_column": "verbatim genomic label from source column 1",
            "allele_mapping": "parentheses retained; original suffix a=pat and b=mat",
            "coordinates": "copied unchanged from source columns 3-5",
            "coordinate_units": "not specified as physical units in the source files",
        }
        if source_unit is not None:
            metadata["hickit_unit_header"] = source_unit
        if record["variant"] == "clean":
            metadata["processing_note"] = "dip-c clean3 removed repetitive regions"

        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("allele", pa.string(), nullable=True),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )
        table = pa.Table.from_arrays(
            [
                pa.array(x_values, type=pa.float64()),
                pa.array(y_values, type=pa.float64()),
                pa.array(z_values, type=pa.float64()),
                pa.array(chr_values, type=pa.string()),
                pa.array(coord_values, type=pa.int64()),
                pa.array(allele_values, type=pa.string()),
            ],
            schema=schema,
        )
        destination = record["output_path"]
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table, max_chunksize=65536)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "arrow_file": destination,
            "file": destination.name,
            "gsm": record["gsm"],
            "organism": record["organism"],
            "assembly": record["assembly"],
            "model": record["model"],
            "variant": record["variant"],
            "rows": table.num_rows,
            "genomic_labels": len(genomic_labels),
            "source_comments": comment_count,
            "hickit_unit": source_unit,
        }

    return convert_structure, pa


@app.cell
def _(download_file, selected_structures):
    downloads = []
    for _record in selected_structures:
        _result = download_file(_record["url"], _record["input_path"])
        downloads.append({"file": _record["filename"], **_result})
        print(f"{_result['status']:10s} {_record['filename']} ({_result['bytes']:,} bytes)")
    print(f"Selected source download size: {sum(row['bytes'] for row in downloads):,} bytes")
    return (downloads,)


@app.cell
def _(convert_structure, selected_structures):
    conversions = []
    for _record in selected_structures:
        _result = convert_structure(_record)
        conversions.append(_result)
        print(f"Converted {_result['file']} ({_result['rows']:,} rows)")
    return (conversions,)


@app.cell
def _(conversions, mo):
    display_columns = (
        "file", "gsm", "organism", "assembly", "model", "variant", "rows",
        "genomic_labels", "source_comments", "hickit_unit",
    )
    mo.vstack(
        [
            mo.md(f"Wrote **{len(conversions):,}** Arrow IPC files."),
            mo.ui.table(
                [
                    {key: ("" if row[key] is None else str(row[key])) for key in display_columns}
                    for row in conversions[:100]
                ]
            ),
            mo.md("*The table is limited to 100 rows when converting the full dataset.*"),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate outputs

        Read each file back with Arrow IPC, check the schema and row count, and calculate
        finite coordinate ranges. The preview retains source genomic labels and shows why
        original and clean files should not be concatenated into one model.
        """
    )
    return


@app.cell
def _(conversions, pa):
    import numpy as np

    expected_schema = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
        "allele": pa.string(),
    }
    validation = []
    preview_rows = []
    for _record in conversions:
        _path = _record["arrow_file"]
        with pa.ipc.open_file(_path) as _reader:
            _table = _reader.read_all()
        if _table.column_names != list(expected_schema):
            raise ValueError(f"{_path.name}: unexpected columns {_table.column_names}")
        for _column, _expected_type in expected_schema.items():
            if _table.schema.field(_column).type != _expected_type:
                raise TypeError(f"{_path.name}: {_column} is not {_expected_type}")
        if _table.num_rows != _record["rows"]:
            raise ValueError(f"{_path.name}: row count changed after writing")
        for _column in ("x", "y", "z", "chr", "coord"):
            if _table[_column].null_count:
                raise ValueError(f"{_path.name}: unexpected nulls in {_column}")
        if not set(_table.schema.metadata) >= {b"geo_sample", b"genome_assembly", b"source_url"}:
            raise ValueError(f"{_path.name}: provenance metadata is incomplete")

        _row = {
            "file": _path.name,
            "rows": _table.num_rows,
            "chr": "filled",
            "coord": "filled",
            "allele_values": str(
                sorted({value for value in _table["allele"].to_pylist() if value is not None})
            ),
        }
        for _column in ("x", "y", "z"):
            _values = _table[_column].combine_chunks().to_numpy(zero_copy_only=False)
            if not np.isfinite(_values).all():
                raise ValueError(f"{_path.name}: non-finite {_column} coordinates")
            _row[f"{_column}_min"] = float(_values.min())
            _row[f"{_column}_max"] = float(_values.max())
        validation.append(_row)

        if len(preview_rows) < 6:
            for _source_row in _table.slice(0, min(3, _table.num_rows)).to_pylist():
                preview_rows.append({"file": _path.name, **_source_row})
    return np, preview_rows, validation


@app.cell
def _(MAX_STRUCTURES, all_structures, mo, preview_rows, validation):
    total_rows = sum(row["rows"] for row in validation)
    summary = (
        f"Validated **{len(validation):,}** of {len(all_structures):,} available files "
        f"({total_rows:,} beads; `MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
    )
    print(summary.replace("**", "").replace("`", ""))
    mo.vstack(
        [
            mo.md(summary),
            mo.md("First source rows in the selected outputs:"),
            mo.ui.table(preview_rows),
            mo.md("Coordinate ranges and row counts (first 100 outputs):"),
            mo.ui.table(validation[:100]),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
