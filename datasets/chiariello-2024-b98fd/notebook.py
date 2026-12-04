# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "marimo",
#     "numpy",
#     "pyarrow",
#     "pyxlsb",
# ]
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
        # DDX58 polymer structures to Arrow

        Convert Supplementary Data 1 from Chiariello et al., **“Multiscale
        modelling of chromatin 4D organization in SARS-CoV-2 infected cells”**
        ([Nature Communications, 2024](https://doi.org/10.1038/s41467-024-48370-6)).

        The supplement contains Mock and SARS-CoV-2 Excel Binary Workbooks. Each holds
        1,200 molecular-dynamics polymer configurations with 800 beads per configuration.
        This notebook writes one Apache Arrow IPC file per configuration, with the original
        `x`, `y`, `z` values and genomic coordinates for the hg19 DDX58 locus.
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

    # Total number of models across both conditions; None converts all 2,400.
    # Models are visited in Mock then SARS-CoV-2 order, by ascending source index.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and verify Supplementary Data 1

        The 43,204,950-byte ZIP (41.2 MiB) is downloaded atomically into `data/`.
        The publisher's immutable media URL serves the same
        `41467_2024_48370_MOESM4_ESM.zip` file as the article's PMC supplementary link.
        Expected byte count and SHA-256 digest make cached-file reuse and interrupted
        downloads safe. Only this small structure archive is needed; movies and source-data
        plotting files are not downloaded.
        """
    )
    return


@app.cell
def _():
    ARCHIVE_NAME = "41467_2024_48370_MOESM4_ESM.zip"
    ARCHIVE_URL = (
        "https://static-content.springer.com/esm/"
        "art%3A10.1038%2Fs41467-024-48370-6/MediaObjects/"
        + ARCHIVE_NAME
    )
    ARCHIVE_SIZE = 43_204_950
    ARCHIVE_SHA256 = "8f1c0847b78610c3a1d3ac994915f4763e4f7f9833af21f9dc9b3959198611a8"

    # The paper's PMC record lists these same two workbook members.
    WORKBOOK_SPECS = (
        {
            "member": "3Dstructures_DDX58/3Dstructures_DDX58_Mock.xlsb",
            "condition": "Mock",
            "size": 21_778_736,
            "sha256": "246f4de60dc9abb1142cd14c4d4449d965b029665a0e1b4e33f22a5ffc48382b",
        },
        {
            "member": "3Dstructures_DDX58/3Dstructures_DDX58_SARS-CoV-2.xlsb",
            "condition": "SARS-CoV-2",
            "size": 21_804_166,
            "sha256": "da45423cd7e7ac48aa5d45c01112641a73045ea3acee716de11ab7c202bc6585",
        },
    )
    return ARCHIVE_NAME, ARCHIVE_SHA256, ARCHIVE_SIZE, ARCHIVE_URL, WORKBOOK_SPECS


@app.cell
def _():
    import hashlib
    import os as _os
    from urllib.request import Request, urlopen

    def file_sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()

    def check_file(path, expected_size, expected_sha256):
        if path.stat().st_size != expected_size:
            raise ValueError(f"Unexpected size for {path}; delete the cached file and retry")
        if file_sha256(path) != expected_sha256:
            raise ValueError(f"Unexpected SHA-256 for {path}; delete the cached file and retry")

    def download_file(url, destination, expected_size, expected_sha256):
        if destination.exists():
            check_file(destination, expected_size, expected_sha256)
            return "cached"

        # This known 41 MiB supplement is well below the 5 GiB single-file limit.
        if expected_size > 5 * 1024**3:
            raise ValueError("Refusing a source file larger than 5 GiB")
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            request = Request(url, headers={"User-Agent": "uchimata-dataset-converter/1.0"})
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                content_length = response.headers.get("Content-Length")
                if content_length is not None and int(content_length) != expected_size:
                    raise ValueError(f"Server reported {content_length} bytes, expected {expected_size}")
                downloaded = 0
                while chunk := response.read(1024 * 1024):
                    downloaded += len(chunk)
                    if downloaded > expected_size:
                        raise ValueError("Download exceeded the expected file size")
                    output.write(chunk)
            check_file(temporary, expected_size, expected_sha256)
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return check_file, download_file, file_sha256


@app.cell
def _(ARCHIVE_NAME, ARCHIVE_SHA256, ARCHIVE_SIZE, ARCHIVE_URL, DATA_DIR, download_file):
    archive_path = DATA_DIR / ARCHIVE_NAME
    archive_status = download_file(ARCHIVE_URL, archive_path, ARCHIVE_SIZE, ARCHIVE_SHA256)
    print(f"{archive_path.name}: {archive_status} ({archive_path.stat().st_size:,} bytes)")
    return archive_path, archive_status


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Extract the two workbooks and interpret their rows

        macOS metadata and other non-workbook members are ignored. In each workbook the
        first row is `Structure Index, x, y, z`. A numeric structure index starts a model;
        its following rows have a blank index. The parser checks consecutive zero-based
        model indices, four populated fields per coordinate row, exactly 800 finite XYZ
        values per model, and 1,200 models per complete workbook.

        **Genomic mapping.** The paper specifies DDX58 as hg19
        `chr9:32,300,000-32,700,000`, 500 bp per bead, and a 900-bead simulation obtained
        by adding 50 inert beads on each side. The 400 kb core is exactly 800 beads, matching
        every deposited model. We therefore interpret the workbooks as containing the core
        without those flanking tails: bead *i* has `chr = "chr9"` and
        `coord = 32,300,000 + 500 * i` for *i* = 0…799. This is an inference from the paper
        and bead count, not an explicit table in the workbooks, and is called out for review.

        The XYZ values are copied unchanged. Their numerical unit is not labelled in the
        workbooks, so no conversion to nanometres is attempted.
        """
    )
    return


@app.cell
def _():
    import os as _os
    import shutil
    from zipfile import ZipFile

    def extract_workbooks(archive_path, data_dir, specs, check_file):
        extracted = []
        with ZipFile(archive_path) as archive:
            for spec in specs:
                member = archive.getinfo(spec["member"])
                if member.file_size != spec["size"]:
                    raise ValueError(f"Unexpected uncompressed size for {spec['member']}")
                destination = data_dir / spec["member"]
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists():
                    check_file(destination, spec["size"], spec["sha256"])
                    status = "cached"
                else:
                    temporary = destination.with_suffix(destination.suffix + ".part")
                    try:
                        with archive.open(member) as source, temporary.open("wb") as output:
                            shutil.copyfileobj(source, output, length=1024 * 1024)
                        check_file(temporary, spec["size"], spec["sha256"])
                        _os.replace(temporary, destination)
                    finally:
                        temporary.unlink(missing_ok=True)
                    status = "extracted"
                extracted.append({**spec, "path": destination, "status": status})
                print(f"{spec['condition']}: {status} ({spec['size']:,} bytes)")
        return extracted

    return (extract_workbooks,)


@app.cell
def _(DATA_DIR, WORKBOOK_SPECS, archive_path, check_file, extract_workbooks):
    workbooks = extract_workbooks(archive_path, DATA_DIR, WORKBOOK_SPECS, check_file)
    return (workbooks,)


@app.cell
def _():
    import numpy as np
    import pyarrow as pa
    from pyxlsb import open_workbook

    BEADS_PER_MODEL = 800
    MODELS_PER_WORKBOOK = 1200
    GENOMIC_START = 32_300_000
    BEAD_SIZE_BP = 500

    def iter_workbook_models(path, expected_sheet):
        """Yield (source model index, 800x3 float64 array), preserving source order."""
        with open_workbook(str(path)) as workbook:
            if workbook.sheets != [expected_sheet]:
                raise ValueError(f"Expected one sheet named {expected_sheet!r}, got {workbook.sheets}")
            with workbook.get_sheet(expected_sheet) as sheet:
                rows = iter(sheet.rows())
                try:
                    header = [cell.v for cell in next(rows)]
                except StopIteration as error:
                    raise ValueError(f"Empty workbook: {path}") from error
                if header != ["Structure Index", "x", "y", "z"]:
                    raise ValueError(f"Unexpected header in {path}: {header}")

                model_index = None
                coordinates = []
                expected_index = 0
                for excel_row, row in enumerate(rows, start=2):
                    if len(row) != 4:
                        raise ValueError(f"Expected four cells at {path}, row {excel_row}")
                    marker, x, y, z = (cell.v for cell in row)
                    if marker is not None:
                        if not isinstance(marker, (int, float)) or int(marker) != marker:
                            raise ValueError(f"Invalid structure index at {path}, row {excel_row}: {marker!r}")
                        if int(marker) != expected_index:
                            raise ValueError(
                                f"Non-consecutive structure index at {path}, row {excel_row}: "
                                f"expected {expected_index}, got {marker}"
                            )
                        if coordinates:
                            if len(coordinates) != BEADS_PER_MODEL:
                                raise ValueError(f"Model {model_index} in {path} has {len(coordinates)} beads")
                            yield model_index, np.asarray(coordinates, dtype=np.float64)
                        model_index = int(marker)
                        coordinates = []
                        expected_index += 1
                    elif model_index is None:
                        raise ValueError(f"XYZ row before first model index in {path}, row {excel_row}")

                    try:
                        xyz = (float(x), float(y), float(z))
                    except (TypeError, ValueError) as error:
                        raise ValueError(f"Invalid XYZ at {path}, row {excel_row}") from error
                    if not np.isfinite(xyz).all():
                        raise ValueError(f"Non-finite XYZ at {path}, row {excel_row}")
                    coordinates.append(xyz)
                    if len(coordinates) > BEADS_PER_MODEL:
                        raise ValueError(f"Model {model_index} in {path} has more than 800 beads")

                if coordinates:
                    if len(coordinates) != BEADS_PER_MODEL:
                        raise ValueError(f"Model {model_index} in {path} has {len(coordinates)} beads")
                    yield model_index, np.asarray(coordinates, dtype=np.float64)
                if expected_index != MODELS_PER_WORKBOOK:
                    raise ValueError(f"Expected 1,200 models in {path}, found {expected_index}")

    def make_arrow_table(coordinates, condition, model_index, source_member):
        if coordinates.shape != (BEADS_PER_MODEL, 3):
            raise ValueError(f"Unexpected coordinate array shape: {coordinates.shape}")
        bead_index = np.arange(BEADS_PER_MODEL, dtype=np.int64)
        metadata = {
            "paper_doi": "10.1038/s41467-024-48370-6",
            "source_archive": "41467_2024_48370_MOESM4_ESM.zip",
            "source_workbook": source_member,
            "condition": condition,
            "source_structure_index": str(model_index),
            "genome_assembly": "hg19",
            "locus": "chr9:32300000-32700000",
            "bead_resolution_bp": str(BEAD_SIZE_BP),
            "genomic_mapping": "coord = 32300000 + 500 * zero-based bead index; 800 core beads, 50-bead tails omitted",
            "coordinate_values": "unmodified workbook values; numerical units not specified in workbook",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )
        return pa.Table.from_arrays(
            [
                pa.array(coordinates[:, axis], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array(["chr9"] * BEADS_PER_MODEL, type=pa.string()),
                pa.array(GENOMIC_START + BEAD_SIZE_BP * bead_index, type=pa.int64()),
            ],
            schema=schema,
        )

    def write_arrow(table, destination):
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with pa.OSFile(str(temporary), "wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

    return (
        BEAD_SIZE_BP,
        BEADS_PER_MODEL,
        GENOMIC_START,
        MODELS_PER_WORKBOOK,
        iter_workbook_models,
        make_arrow_table,
        np,
        pa,
        write_arrow,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert and validate

        Each source model becomes `out/DDX58_<condition>_<index>.arrow`. The output schema
        has non-null `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). The source
        index and condition are retained in both the filename and Arrow schema metadata.
        Writes are atomic. A final pass reads back every newly written IPC file and checks
        the schema, row count, finite coordinates, chromosome, and full 500 bp coordinate
        sequence. Existing files for the same models are replaced; a limited run does not
        delete outputs from earlier runs.
        """
    )
    return


@app.cell
def _(
    MAX_STRUCTURES,
    OUT_DIR,
    iter_workbook_models,
    make_arrow_table,
    workbooks,
    write_arrow,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be a positive integer or None")

    conversion_records = []
    stop = False
    for workbook in workbooks:
        _condition = workbook["condition"]
        condition_count = 0
        for model_index, coordinates in iter_workbook_models(
            workbook["path"], _condition
        ):
            if MAX_STRUCTURES is not None and len(conversion_records) >= MAX_STRUCTURES:
                stop = True
                break

            output_path = OUT_DIR / f"DDX58_{_condition}_{model_index:04d}.arrow"
            _table = make_arrow_table(
                coordinates, _condition, model_index, workbook["member"]
            )
            write_arrow(_table, output_path)
            conversion_records.append(
                {
                    "condition": _condition,
                    "model_index": model_index,
                    "path": output_path,
                    "rows": _table.num_rows,
                    "bytes": output_path.stat().st_size,
                    "minimum": coordinates.min(axis=0),
                    "maximum": coordinates.max(axis=0),
                }
            )
            condition_count += 1
        print(f"{_condition}: wrote {condition_count} structures")
        if stop:
            break

    return (conversion_records,)


@app.cell
def _(BEAD_SIZE_BP, BEADS_PER_MODEL, GENOMIC_START, conversion_records, np, pa):
    expected_names = ["x", "y", "z", "chr", "coord"]
    expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
    expected_coords = GENOMIC_START + BEAD_SIZE_BP * np.arange(
        BEADS_PER_MODEL, dtype=np.int64
    )

    for record in conversion_records:
        with pa.ipc.open_file(str(record["path"])) as _reader:
            _table = _reader.read_all()
        if _table.column_names != expected_names or _table.schema.types != expected_types:
            raise ValueError(f"Unexpected output schema in {record['path']}")
        if _table.num_rows != BEADS_PER_MODEL or any(field.nullable for field in _table.schema):
            raise ValueError(f"Invalid row count or nullable field in {record['path']}")
        xyz = np.column_stack([_table[name].to_numpy() for name in ("x", "y", "z")])
        if not np.isfinite(xyz).all():
            raise ValueError(f"Non-finite output coordinate in {record['path']}")
        if set(_table["chr"].to_pylist()) != {"chr9"}:
            raise ValueError(f"Unexpected chromosome in {record['path']}")
        if not np.array_equal(_table["coord"].to_numpy(), expected_coords):
            raise ValueError(f"Unexpected genomic coordinate mapping in {record['path']}")
        if not np.array_equal(xyz.min(axis=0), record["minimum"]) or not np.array_equal(
            xyz.max(axis=0), record["maximum"]
        ):
            raise ValueError(f"Coordinate values changed during conversion in {record['path']}")

    print(f"Read back and validated {len(conversion_records)} Arrow IPC files")
    return expected_names, expected_types


@app.cell
def _(conversion_records, mo, np):
    import json

    summaries = []
    for _condition in ("Mock", "SARS-CoV-2"):
        records = [record for record in conversion_records if record["condition"] == _condition]
        if not records:
            continue
        minima = np.stack([record["minimum"] for record in records])
        maxima = np.stack([record["maximum"] for record in records])
        summaries.append(
            {
                "condition": _condition,
                "structures": len(records),
                "model_indices": [records[0]["model_index"], records[-1]["model_index"]],
                "rows_per_structure": sorted({record["rows"] for record in records}),
                "x_range": [float(minima[:, 0].min()), float(maxima[:, 0].max())],
                "y_range": [float(minima[:, 1].min()), float(maxima[:, 1].max())],
                "z_range": [float(minima[:, 2].min()), float(maxima[:, 2].max())],
                "chr_and_coord_filled": True,
                "output_bytes": sum(record["bytes"] for record in records),
            }
        )
    conversion_summary = {
        "arrow_files_written_and_validated": len(conversion_records),
        "by_condition": summaries,
        "columns": "x/y/z float64; chr string; coord int64",
    }
    print(json.dumps(conversion_summary, indent=2))
    mo.md("### Conversion summary\n\n```json\n" + json.dumps(conversion_summary, indent=2) + "\n```")
    return (conversion_summary,)


@app.cell
def _(conversion_records, pa):
    # Display a few published rows from the first new output as a final spot check.
    first_output_preview = []
    if conversion_records:
        with pa.ipc.open_file(str(conversion_records[0]["path"])) as _reader:
            first_output_preview = _reader.read_all().slice(0, 5).to_pylist()
    print(first_output_preview)
    first_output_preview
    return (first_output_preview,)


if __name__ == "__main__":
    app.run()
