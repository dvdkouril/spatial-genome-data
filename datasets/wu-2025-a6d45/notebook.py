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
        # Wu et al. (2025): single-cell 3D genome models to Arrow

        Convert the GM12878 single-cell Micro-C structures in
        [GEO GSE278191](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE278191),
        accompanying **“Single-cell Micro-C profiles 3D genome structures at high
        resolution and characterizes multi-enhancer hubs”**
        ([DOI: 10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)).
        Each source model becomes one Apache Arrow IPC file for uchimata.

        Coordinates are copied **without scaling**. GEO does not assign a physical unit;
        the original files' format-specific `#unit` token is preserved as file metadata.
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

    # Set to a small integer for a trial; None converts all 2,802 source models.
    # The ordering puts replicate 1 at all three resolutions first.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download GEO's manifest and selected models

        The small series `filelist.txt` avoids the 55.6 GiB combined TAR and lists every
        individual supplementary file with its expected byte size. Only `.3dg.txt.gz`
        files are selected, not contact maps, valid pairs, or bigWigs. Each selected model
        is downloaded directly from its GSM supplementary directory into `data/`, with an
        atomic temporary file and a size check. Complete cached downloads are reused.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size=None):
        """Reuse a valid cached file or download atomically and check its size."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if expected_size is not None and actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete the incomplete/stale file and rerun."
                )
            return "cached"

        temporary = destination.with_name(destination.name + ".part")
        temporary.unlink(missing_ok=True)
        request = Request(url, headers={"User-Agent": "wu-2025-arrow-converter/1.0"})
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            actual_size = temporary.stat().st_size
            if expected_size is not None and actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size:,} bytes; "
                    f"expected {expected_size:,}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(DATA_DIR, download_file):
    MANIFEST_URL = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE278nnn/"
        "GSE278191/suppl/filelist.txt"
    )
    MANIFEST_PATH = DATA_DIR / "GSE278191_filelist.txt"
    manifest_status = download_file(MANIFEST_URL, MANIFEST_PATH, expected_size=258_059)
    return MANIFEST_PATH, manifest_status


@app.cell
def _(MANIFEST_PATH, MAX_STRUCTURES):
    import csv
    import re as _re
    from urllib.parse import quote

    filename_pattern = _re.compile(
        r"(?P<gsm>GSM\d+)_GM-1000U_(?P<cell>\d{3})_"
        r"(?P<resolution>5|10|20)kb_(?P<replicate>[1-5])"
        r"(?P<clean>\.clean)?\.3dg\.txt\.gz"
    )
    structures = []
    with MANIFEST_PATH.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            filename = row["Name"]
            match = filename_pattern.fullmatch(filename)
            if match is None:
                continue
            gsm = match["gsm"]
            variant = "clean" if match["clean"] else "original"
            output_name = filename.removesuffix(".3dg.txt.gz") + ".arrow"
            structures.append(
                {
                    "filename": filename,
                    "output_name": output_name,
                    "size_bytes": int(row["Size"]),
                    "gsm": gsm,
                    "cell": match["cell"],
                    "resolution_bp": int(match["resolution"]) * 1_000,
                    "replicate": int(match["replicate"]),
                    "variant": variant,
                    "url": (
                        f"https://ftp.ncbi.nlm.nih.gov/geo/samples/{gsm[:-3]}nnn/"
                        f"{gsm}/suppl/{quote(filename)}"
                    ),
                }
            )

    structures.sort(
        key=lambda item: (
            item["gsm"],
            item["replicate"],
            item["resolution_bp"],
            item["variant"] == "clean",
        )
    )
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected = structures if MAX_STRUCTURES is None else structures[:MAX_STRUCTURES]
    if len({item["output_name"] for item in structures}) != len(structures):
        raise ValueError("Output filenames are not unique")
    return filename_pattern, selected, structures


@app.cell
def _(MAX_STRUCTURES, manifest_status, mo, selected, structures):
    from collections import Counter

    variant_counts = Counter(item["variant"] for item in structures)
    total_bytes = sum(item["size_bytes"] for item in structures)
    cells = {item["gsm"] for item in structures}
    inventory_rows = [
        {
            "resolution_kb": resolution // 1_000,
            "variant": variant,
            "models": sum(
                item["resolution_bp"] == resolution and item["variant"] == variant
                for item in structures
            ),
        }
        for resolution in (5_000, 10_000, 20_000)
        for variant in ("original", "clean")
    ]
    mo.vstack(
        [
            mo.md(
                f"""
                The manifest contains **{len(structures):,} models from {len(cells)} cells**
                ({variant_counts['original']:,} original and {variant_counts['clean']:,}
                cleaned), totaling **{total_bytes / 2**30:.2f} GiB** of gzip files.
                Manifest: **{manifest_status}**. This run selected
                **{len(selected):,}** models (`MAX_STRUCTURES={MAX_STRUCTURES!r}`).
                """
            ),
            mo.ui.table(inventory_rows),
        ]
    )
    return cells, inventory_rows, total_bytes, variant_counts


@app.cell
def _(DATA_DIR, download_file, selected):
    download_status = []
    for _index, _structure in enumerate(selected, start=1):
        status = download_file(
            _structure["url"], DATA_DIR / _structure["filename"], _structure["size_bytes"]
        )
        download_status.append(
            {
                "file": _structure["filename"],
                "MiB": round(_structure["size_bytes"] / 2**20, 2),
                "status": status,
            }
        )
        print(
            f"[{_index}/{len(selected)}] {status}: {_structure['filename']}",
            flush=True,
        )
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Interpret the 3DG text and write Arrow IPC

        Data rows are `chromosome/haplotype`, zero-based bin start (bp), then `x y z`.
        Original labels such as `chr1a`/`chr1b` and cleaned labels such as
        `chr1(mat)`/`chr1(pat)` become `chr = chr1` plus a separate `haplotype` column.
        `coord` is the published bin start; no end coordinate is needed by the target
        schema. Coordinates and genomic starts are checked, but never rescaled or shifted.

        Each source file is one diploid model. Rows are written in contiguous haplotype
        batches to limit memory use. Cleaned derivatives remain separate files and their
        missing bins are **not** imputed. Original `#chromosome` lengths and `#unit` are
        retained in Arrow schema metadata along with sample, resolution, replicate,
        variant, assembly (hg38), and source URL.
        """
    )
    return


@app.cell
def _():
    import gzip
    import json
    import math
    import re as re_convert
    from itertools import chain

    import pyarrow as pa

    original_label = re_convert.compile(r"(chr(?:[1-9]|1[0-9]|2[0-2]|X))([ab])")
    clean_label = re_convert.compile(r"(chr(?:[1-9]|1[0-9]|2[0-2]|X))\((mat|pat)\)")
    chromosome_header = re_convert.compile(r"#chromosome:\s+(\S+)\s+(\d+)\s*")
    unit_header = re_convert.compile(r"#unit:\s+(\S+)\s*")

    def convert_structure(structure, data_dir, out_dir):
        source = data_dir / structure["filename"]
        destination = out_dir / structure["output_name"]
        temporary = destination.with_suffix(".arrow.tmp")
        temporary.unlink(missing_ok=True)
        chromosome_lengths = {}
        source_unit = None
        row_count = 0
        chain_count = 0

        try:
            with gzip.open(source, mode="rt", encoding="utf-8", newline="") as stream:
                first_data_row = None
                for line in stream:
                    if not line.strip():
                        continue
                    if not line.startswith("#"):
                        first_data_row = line
                        break
                    if match := chromosome_header.fullmatch(line.strip()):
                        chromosome_lengths[match[1]] = int(match[2])
                    elif match := unit_header.fullmatch(line.strip()):
                        source_unit = match[1]
                    else:
                        raise ValueError(f"Unknown header in {source.name}: {line!r}")
                if first_data_row is None:
                    raise ValueError(f"No coordinate rows in {source.name}")
                if structure["variant"] == "original":
                    if not chromosome_lengths or source_unit is None:
                        raise ValueError(f"Original file lacks expected headers: {source.name}")
                elif chromosome_lengths or source_unit is not None:
                    raise ValueError(f"Unexpected original-style headers in {source.name}")

                metadata = {
                    b"paper_doi": b"10.1038/s41588-025-02247-6",
                    b"geo_series": b"GSE278191",
                    b"sample_accession": structure["gsm"].encode(),
                    b"cell": structure["cell"].encode(),
                    b"resolution_bp": str(structure["resolution_bp"]).encode(),
                    b"replicate": str(structure["replicate"]).encode(),
                    b"variant": structure["variant"].encode(),
                    b"assembly": b"hg38",
                    b"source_filename": structure["filename"].encode(),
                    b"source_url": structure["url"].encode(),
                    b"source_size_bytes": str(structure["size_bytes"]).encode(),
                    b"source_unit": (
                        source_unit.encode()
                        if source_unit is not None
                        else b"not present in cleaned source"
                    ),
                    b"source_chromosome_lengths": json.dumps(
                        chromosome_lengths, sort_keys=True
                    ).encode(),
                    b"coordinate_units": b"unspecified; values copied without scaling",
                    b"coord_definition": b"zero-based genomic bin start in bp",
                }
                schema = pa.schema(
                    [
                        pa.field("x", pa.float64(), nullable=False),
                        pa.field("y", pa.float64(), nullable=False),
                        pa.field("z", pa.float64(), nullable=False),
                        pa.field("chr", pa.string(), nullable=False),
                        pa.field("coord", pa.int64(), nullable=False),
                        pa.field("haplotype", pa.string(), nullable=False),
                    ],
                    metadata=metadata,
                )

                current_key = None
                current_rows = []
                previous_start = None
                seen_chains = set()

                def flush(writer):
                    nonlocal current_rows, row_count, chain_count
                    if not current_rows:
                        return
                    arrays = [
                        pa.array([row[3] for row in current_rows], type=pa.float64()),
                        pa.array([row[4] for row in current_rows], type=pa.float64()),
                        pa.array([row[5] for row in current_rows], type=pa.float64()),
                        pa.array([row[0] for row in current_rows], type=pa.string()),
                        pa.array([row[1] for row in current_rows], type=pa.int64()),
                        pa.array([row[2] for row in current_rows], type=pa.string()),
                    ]
                    writer.write_batch(pa.RecordBatch.from_arrays(arrays, schema=schema))
                    row_count += len(current_rows)
                    chain_count += 1
                    current_rows = []

                with pa.ipc.new_file(temporary, schema) as writer:
                    for line_number, line in enumerate(
                        chain([first_data_row], stream), start=1
                    ):
                        if not line.strip():
                            continue
                        if line.startswith("#"):
                            raise ValueError(
                                f"Header after coordinate data in {source.name}: {line!r}"
                            )
                        fields = line.rstrip("\r\n").split("\t")
                        if len(fields) != 5:
                            raise ValueError(
                                f"Expected five tab-delimited fields in {source.name}, "
                                f"data row {line_number}: {line!r}"
                            )
                        label = fields[0]
                        label_pattern = (
                            original_label
                            if structure["variant"] == "original"
                            else clean_label
                        )
                        match = label_pattern.fullmatch(label)
                        if match is None:
                            raise ValueError(f"Unexpected chromosome label {label!r}")
                        chromosome, haplotype = match.groups()
                        start = int(fields[1])
                        xyz = tuple(float(value) for value in fields[2:])
                        if start < 0 or start % structure["resolution_bp"] != 0:
                            raise ValueError(f"Unaligned/negative bin start {start} in {label}")
                        if not all(math.isfinite(value) for value in xyz):
                            raise ValueError(f"Non-finite coordinate in {source.name}")
                        if structure["variant"] == "original":
                            if label not in chromosome_lengths:
                                raise ValueError(f"Undeclared chromosome {label!r}")
                            if start >= chromosome_lengths[label]:
                                raise ValueError(f"Bin starts beyond chromosome length: {line!r}")

                        key = (chromosome, haplotype)
                        if key != current_key:
                            flush(writer)
                            if key in seen_chains:
                                raise ValueError(f"Non-contiguous haplotype chain {key}")
                            seen_chains.add(key)
                            current_key = key
                            previous_start = None
                        if previous_start is not None and start <= previous_start:
                            raise ValueError(f"Non-increasing bin starts in {key}")
                        current_rows.append((chromosome, start, haplotype, *xyz))
                        previous_start = start
                    flush(writer)

                if structure["variant"] == "original":
                    missing = set(chromosome_lengths) - {
                        f"{chromosome}{haplotype}"
                        for chromosome, haplotype in seen_chains
                    }
                    if missing:
                        raise ValueError(f"Declared chains without data: {sorted(missing)}")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

        return {
            "file": destination.name,
            "path": destination,
            "source": structure["filename"],
            "variant": structure["variant"],
            "resolution_bp": structure["resolution_bp"],
            "rows": row_count,
            "haplotype_chains": chain_count,
            "source_unit": source_unit,
        }

    return (convert_structure, pa)


@app.cell
def _(DATA_DIR, OUT_DIR, convert_structure, selected):
    conversions = []
    for _index, _structure in enumerate(selected, start=1):
        print(f"Converting [{_index}/{len(selected)}] {_structure['filename']}", flush=True)
        conversions.append(convert_structure(_structure, DATA_DIR, OUT_DIR))
    conversions
    return (conversions,)


@app.cell
def _(MAX_STRUCTURES, conversions, mo, structures):
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(structures):,}** models and converted "
                f"**{len(conversions):,}** in this run "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
            ),
            mo.ui.table(
                [
                    {key: str(value) for key, value in record.items()}
                    for record in conversions
                ]
            ),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read back and validate the results

        Check the Arrow schema, row counts, finite coordinates, aligned genomic starts,
        and source-unit metadata. The ranges below describe the published (unscaled)
        coordinate systems. Original and cleaned models have different coordinates and
        must not be compared as if `#unit` were a documented physical conversion factor.
        """
    )
    return


@app.cell
def _(conversions, pa):
    import numpy as np

    validation = []
    preview = None
    for record in conversions:
        path = record["path"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        expected_columns = ["x", "y", "z", "chr", "coord", "haplotype"]
        if table.column_names != expected_columns:
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        for column in ("x", "y", "z"):
            if table.schema.field(column).type != pa.float64():
                raise TypeError(f"{path.name}: {column} is not float64")
        if table.schema.field("chr").type != pa.string():
            raise TypeError(f"{path.name}: chr is not string")
        if table.schema.field("coord").type != pa.int64():
            raise TypeError(f"{path.name}: coord is not int64")
        if table.num_rows != record["rows"] or table.num_rows == 0:
            raise ValueError(f"{path.name}: row count mismatch or empty output")
        if table.schema.metadata[b"variant"].decode() != record["variant"]:
            raise ValueError(f"{path.name}: variant metadata mismatch")
        expected_unit = record["source_unit"] or "not present in cleaned source"
        if table.schema.metadata[b"source_unit"].decode() != expected_unit:
            raise ValueError(f"{path.name}: source-unit metadata mismatch")

        coordinates = table["coord"].to_numpy(zero_copy_only=False)
        if (coordinates < 0).any() or (coordinates % record["resolution_bp"] != 0).any():
            raise ValueError(f"{path.name}: invalid genomic starts")
        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} coordinates")
            ranges[column] = (float(values.min()), float(values.max()))
        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "haplotype_chains": record["haplotype_chains"],
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "chromosomes": len(table["chr"].unique()),
                "source_unit": record["source_unit"],
                "MiB": round(path.stat().st_size / 2**20, 2),
            }
        )
        if preview is None:
            preview = table.slice(0, 5).to_pylist()
    return np, preview, validation


@app.cell
def _(mo, preview, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation):,}** Arrow files containing "
                f"**{sum(row['rows'] for row in validation):,} beads**. "
                "The preview is from the first converted model."
            ),
            mo.ui.table(validation),
            mo.md("### First five rows"),
            mo.ui.table(preview or []),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
