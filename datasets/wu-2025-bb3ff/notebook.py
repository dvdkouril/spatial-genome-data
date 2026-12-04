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
        # Wu et al. (2025): single-cell Micro-C structures to Arrow

        Convert the 3D genome models in [GEO GSE279732](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE279732),
        the 200 U MNase subset accompanying **“Single-cell Micro-C profiles 3D genome
        structures at high resolution and characterizes multi-enhancer hubs”**
        ([10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)).

        GSE279732 contains 96 GM12878 cells. Each cell archive has 30 hickit models:
        five models at 20, 10, and 5 kb resolution, each in raw and clean variants.
        Thus a full run converts **2,880 structures**, one Arrow IPC file per source
        `.3dg.gz` member. Coordinates are copied without rescaling.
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

    # Use None for all 2,880 structures, or a non-negative integer for a trial.
    # Structures are visited in cell and archive-member order; two includes raw + clean.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Locate the per-cell archives

        The 96 GEO sample accessions are GSM8579245–GSM8579340, corresponding to cells
        `GM-200U_001`–`GM-200U_096`. Only archives needed for the selected structures
        are downloaded. This avoids the 56,574,535,680-byte combined series tar, which
        contains the same files. Existing archives are reused and new downloads are
        written atomically. The first archive's known size is checked; HTTP lengths
        and the 5 GB per-file safety limit are checked for every new download.
        """
    )
    return


@app.cell
def _():
    SAMPLES = [
        {
            "gsm": f"GSM{8579245 + index}",
            "cell_id": f"GM-200U_{index + 1:03d}",
        }
        for index in range(96)
    ]
    EXPECTED_BYTES = {
        "GSM8579245_GM-200U_001_processed.tar.gz": 510_635_589,
    }
    EXPECTED_STRUCTURES_PER_CELL = 30

    def archive_info(sample):
        gsm = sample["gsm"]
        group = f"GSM{int(gsm[3:]) // 1000}nnn"
        filename = f"{gsm}_{sample['cell_id']}_processed.tar.gz"
        url = f"https://ftp.ncbi.nlm.nih.gov/geo/samples/{group}/{gsm}/suppl/{filename}"
        return filename, url

    return EXPECTED_BYTES, EXPECTED_STRUCTURES_PER_CELL, SAMPLES, archive_info


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    MAX_DOWNLOAD_BYTES = 5_000_000_000

    def download_file(url, destination, expected_size=None):
        """Reuse an archive or download it atomically, returning a short status."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if expected_size is not None and actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination.name} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete the incomplete file and rerun."
                )
            return "cached"

        request = Request(url, headers={"User-Agent": "wu-2025-arrow-converter/1.0"})
        temporary = destination.with_name(destination.name + ".part")
        try:
            with urlopen(request, timeout=60) as response:
                content_length = int(response.headers.get("Content-Length", 0))
                if content_length > MAX_DOWNLOAD_BYTES:
                    raise ValueError(f"Refusing download larger than 5 GB: {url}")
                with temporary.open("wb") as output:
                    shutil.copyfileobj(response, output, length=1024 * 1024)

            actual_size = temporary.stat().st_size
            if content_length and actual_size != content_length:
                raise ValueError(
                    f"Incomplete {destination.name}: {actual_size:,} of "
                    f"{content_length:,} bytes"
                )
            if expected_size is not None and actual_size != expected_size:
                raise ValueError(
                    f"Unexpected size for {destination.name}: {actual_size:,} bytes"
                )
            os.replace(temporary, destination)
            return f"downloaded ({actual_size / 2**20:.1f} MiB)"
        finally:
            temporary.unlink(missing_ok=True)

    return (download_file,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse the `.3dg` models

        Each outer `.tar.gz` is streamed once. The contact matrices, valid pairs, and
        bigWig are ignored; selected gzip-compressed `.3dg.gz` members are decompressed
        in memory and parsed as tab-delimited text with Arrow CSV. No nested files are
        extracted to disk.

        Source columns map directly to `chr` (string), `coord` (int64 genomic bin start),
        and `x`, `y`, `z` (float64). Original haplotype-bearing labels such as `chr1a`
        and `chr1(mat)` are retained. Raw `#chromosome` headers and `#unit` are preserved
        in schema metadata. Cell, sample, resolution, model, variant, and hg38 assembly
        are also metadata, keeping one compact five-column table per structure.
        """
    )
    return


@app.cell
def _():
    import gzip
    import re

    import pyarrow as pa
    import pyarrow.csv as pacsv

    MEMBER_PATTERN = re.compile(
        r"^(?P<cell_id>GM-200U_\d{3})_(?P<resolution_kb>\d+)kb_"
        r"(?P<model>\d+)(?P<clean>\.clean)?\.3dg\.gz$"
    )
    COLUMN_TYPES = {
        "chr": pa.string(),
        "coord": pa.int64(),
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
    }

    def parse_structure_name(member_name):
        match = MEMBER_PATTERN.fullmatch(member_name)
        if match is None:
            raise ValueError(f"Unexpected .3dg.gz member name: {member_name}")
        return match

    def convert_structure(member_stream, destination, sample, member_name, archive_name):
        """Convert one compressed tar member and return its source row count."""
        match = parse_structure_name(member_name)
        payload = gzip.decompress(member_stream.read())

        # Count comments without splitting/copying the full payload.
        offset = 0
        headers = []
        while payload[offset : offset + 1] == b"#":
            newline = payload.find(b"\n", offset)
            if newline < 0:
                raise ValueError(f"Unterminated header in {member_name}")
            headers.append(payload[offset:newline].decode("utf-8"))
            offset = newline + 1

        table = pacsv.read_csv(
            pa.BufferReader(payload),
            read_options=pacsv.ReadOptions(
                column_names=list(COLUMN_TYPES),
                skip_rows=len(headers),
                use_threads=True,
            ),
            parse_options=pacsv.ParseOptions(delimiter="\t"),
            convert_options=pacsv.ConvertOptions(column_types=COLUMN_TYPES),
        ).select(["x", "y", "z", "chr", "coord"])

        variant = "clean" if match.group("clean") else "raw"
        unit = next(
            (line.split(":", 1)[1].strip() for line in headers if line.startswith("#unit:")),
            "",
        )
        metadata = {
            "paper_doi": "10.1038/s41588-025-02247-6",
            "geo_series": "GSE279732",
            "geo_sample": sample["gsm"],
            "cell_id": sample["cell_id"],
            "assembly": "hg38",
            "resolution_bp": int(match.group("resolution_kb")) * 1000,
            "model_index": int(match.group("model")),
            "variant": variant,
            "source_archive": archive_name,
            "source_member": member_name,
            "source_headers": "\n".join(headers),
            "source_unit": unit or "not stated",
            "coordinate_note": "Coordinates unchanged; physical coordinate unit not stated in GEO",
            "genomic_coord": "Zero-based genomic bin start in bp; bin width is resolution_bp",
            "chromosome_labels": "Source labels retained, including haplotype suffixes",
        }
        table = table.replace_schema_metadata(
            {key.encode(): str(value).encode("utf-8") for key, value in metadata.items()}
        )
        if table.num_rows == 0:
            raise ValueError(f"No coordinate rows in {member_name}")

        temporary = destination.with_name(destination.name + ".tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return table.num_rows

    return COLUMN_TYPES, MEMBER_PATTERN, convert_structure, pa, parse_structure_name


@app.cell
def _(
    DATA_DIR,
    EXPECTED_BYTES,
    EXPECTED_STRUCTURES_PER_CELL,
    MAX_STRUCTURES,
    OUT_DIR,
    SAMPLES,
    archive_info,
    convert_structure,
    download_file,
    parse_structure_name,
):
    import tarfile

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int)
        or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    conversions = []
    downloads = []
    selected_count = 0
    stop = MAX_STRUCTURES == 0

    for sample in SAMPLES:
        if stop:
            break
        archive_name, url = archive_info(sample)
        archive_path = DATA_DIR / archive_name
        status = download_file(url, archive_path, EXPECTED_BYTES.get(archive_name))
        downloads.append(
            {
                "archive": archive_name,
                "bytes": archive_path.stat().st_size,
                "status": status,
            }
        )
        found = 0

        # Stream mode avoids a second full pass for a tar index or random access.
        with tarfile.open(archive_path, mode="r|gz") as archive:
            for member in archive:
                if not member.isfile() or not member.name.endswith(".3dg.gz"):
                    continue
                member_name = member.name.rsplit("/", 1)[-1]
                match = parse_structure_name(member_name)
                found += 1
                selected_count += 1
                variant = "clean" if match.group("clean") else "raw"
                output_name = member_name[: -len(".3dg.gz")] + ".arrow"
                destination = OUT_DIR / output_name

                if destination.exists():
                    source_rows = None
                    status = "cached"
                else:
                    extracted = archive.extractfile(member)
                    if extracted is None:
                        raise ValueError(f"Cannot read {member.name} in {archive_name}")
                    source_rows = convert_structure(
                        extracted, destination, sample, member_name, archive_name
                    )
                    status = "written"

                conversions.append(
                    {
                        "arrow_file": str(destination),
                        "cell_id": sample["cell_id"],
                        "geo_sample": sample["gsm"],
                        "resolution_kb": int(match.group("resolution_kb")),
                        "model_index": int(match.group("model")),
                        "variant": variant,
                        "source_rows": source_rows,
                        "status": status,
                    }
                )
                print(
                    f"[{selected_count}] {status}: {output_name}"
                    + (f" ({source_rows:,} rows)" if source_rows is not None else "")
                )
                if MAX_STRUCTURES is not None and selected_count >= MAX_STRUCTURES:
                    stop = True
                    break

        if MAX_STRUCTURES is None and found != EXPECTED_STRUCTURES_PER_CELL:
            raise ValueError(
                f"{archive_name}: found {found} structures; expected "
                f"{EXPECTED_STRUCTURES_PER_CELL}"
            )

    return conversions, downloads, selected_count


@app.cell
def _(MAX_STRUCTURES, conversions, downloads, mo, selected_count):
    mo.vstack(
        [
            mo.md(
                f"Selected and processed **{selected_count}** structures "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`), using "
                f"**{len(downloads)}** cell archive(s)."
            ),
            mo.ui.table(downloads),
            mo.ui.table(
                [
                    {
                        key: ("cached" if key == "source_rows" and value is None else value)
                        for key, value in record.items()
                    }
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
        ## Validate the Arrow IPC results

        Read every selected result back, require the five columns and their types, and
        check nonempty chromosome/genomic coordinates, bin-start alignment, source
        haplotype-label syntax, and schema metadata. Coordinate ranges and any nonfinite
        source values are reported. Clean models may omit bins, so contiguity is not
        required; raw and clean coordinate scales are intentionally not compared.
        """
    )
    return


@app.cell
def _(COLUMN_TYPES, conversions, pa):
    import re as _re
    from pathlib import Path as _Path

    import numpy as np
    import pyarrow.compute as pc

    EXPECTED_COLUMNS = ["x", "y", "z", "chr", "coord"]
    RAW_LABEL = _re.compile(r"chr(?:[1-9]|1[0-9]|2[0-2]|X)[ab]")
    CLEAN_LABEL = _re.compile(r"chr(?:[1-9]|1[0-9]|2[0-2]|X)\((?:mat|pat)\)")
    validation = []

    for record in conversions:
        path = _Path(record["arrow_file"])
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != EXPECTED_COLUMNS:
            raise ValueError(f"{path.name}: wrong columns {table.column_names}")
        for column, expected_type in COLUMN_TYPES.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")
            if table[column].null_count:
                raise ValueError(f"{path.name}: null values in {column}")
        if record["source_rows"] is not None and table.num_rows != record["source_rows"]:
            raise ValueError(f"{path.name}: row count changed after writing")

        metadata = table.schema.metadata
        if metadata[b"assembly"] != b"hg38":
            raise ValueError(f"{path.name}: missing hg38 metadata")
        if metadata[b"geo_sample"].decode() != record["geo_sample"]:
            raise ValueError(f"{path.name}: wrong GEO sample metadata")
        if int(metadata[b"resolution_bp"]) != record["resolution_kb"] * 1000:
            raise ValueError(f"{path.name}: wrong resolution metadata")

        coords = table["coord"].to_numpy(zero_copy_only=False)
        if (coords < 0).any() or (coords % (record["resolution_kb"] * 1000) != 0).any():
            raise ValueError(f"{path.name}: invalid or unaligned genomic bin start")
        labels = pc.unique(table["chr"]).to_pylist()
        label_pattern = CLEAN_LABEL if record["variant"] == "clean" else RAW_LABEL
        bad_labels = [label for label in labels if label_pattern.fullmatch(label) is None]
        if bad_labels:
            raise ValueError(f"{path.name}: unexpected chromosome labels {bad_labels[:5]}")

        ranges = {}
        nonfinite = 0
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            finite_values = values[np.isfinite(values)]
            nonfinite += values.size - finite_values.size
            ranges[column] = (
                (float(finite_values.min()), float(finite_values.max()))
                if finite_values.size
                else None
            )
        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "variant": record["variant"],
                "resolution_kb": record["resolution_kb"],
                "model": record["model_index"],
                "chromosome_haplotypes": len(labels),
                "nonfinite_xyz": nonfinite,
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "bytes": path.stat().st_size,
            }
        )

    return validation


@app.cell
def _(MAX_STRUCTURES, conversions, mo, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow files containing "
                f"**{sum(row['rows'] for row in validation):,}** beads. "
                + (
                    "Set `MAX_STRUCTURES = None` to convert all 96 cells (2,880 models); "
                    "this requires tens of GB of downloads and substantially more output space."
                    if MAX_STRUCTURES is not None
                    else "All selected structures have been validated."
                )
            ),
            mo.ui.table(validation),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
