# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "openpyxl"]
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
        # Mittal et al. (2026): final NL-bead conformations to Arrow

        Convert the two final chromatin conformations in the source-data workbook for
        **“An experimentally-informed polymer model reveals high resolution organization
        of genomic loci”** ([DOI](https://doi.org/10.1038/s41467-026-68928-w)).
        Each output is one structure in Apache Arrow IPC format, readable by uchimata.

        The models cover 200 kb human loci at nucleosome–linker (NL) bead resolution:
        Nanog on chromosome 12 and HoxB4 on chromosome 17. Coordinates are copied
        unchanged from the workbook; its coordinate headers do not state their units.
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

    # Set to 1 for a quick trial; None converts both available conformations.
    MAX_STRUCTURES = None

    ARCHIVE_NAME = "41467_2026_68928_MOESM4_ESM.zip"
    # The publisher's static asset is the same supplementary file linked from PMC.
    # The PMC URL is a fallback but can present an interactive CAPTCHA to scripts.
    ARCHIVE_URLS = (
        "https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-026-68928-w/MediaObjects/41467_2026_68928_MOESM4_ESM.zip",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC12979793/bin/41467_2026_68928_MOESM4_ESM.zip",
    )
    EXPECTED_BYTES = 3_464_596
    EXPECTED_SHA256 = "991b4548b866a7926f3b17f5793a3532897bcae85e22c05f5eb39483878993f7"
    WORKBOOK_MEMBER = "Source_Data/NCOMMS-25-20842C_Source_Data.xlsx"
    return (
        ARCHIVE_NAME,
        ARCHIVE_URLS,
        DATA_DIR,
        EXPECTED_BYTES,
        EXPECTED_SHA256,
        MAX_STRUCTURES,
        OUT_DIR,
        WORKBOOK_MEMBER,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and check the supplementary archive

        The ZIP is **3,464,596 bytes (3.30 MiB)** and is stored in `data/` next to this
        notebook. A valid cached file is reused. Downloads are atomic and checked against
        the observed size and SHA-256, which also rejects HTML CAPTCHA responses.
        Only the 579,775-byte source-data workbook is read; the contact maps, histograms,
        and simulation statistics in the other members are not separate conformations.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen
    from zipfile import ZipFile, is_zipfile

    def check_archive(path, expected_bytes, expected_sha256):
        actual_bytes = path.stat().st_size
        if actual_bytes != expected_bytes:
            raise ValueError(
                f"{path.name} has {actual_bytes:,} bytes; expected {expected_bytes:,}"
            )
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expected_sha256:
            raise ValueError(f"{path.name} has unexpected SHA-256 {digest}")
        if not is_zipfile(path):
            raise ValueError(f"{path.name} is not a ZIP file")

    def download_archive(urls, destination, expected_bytes, expected_sha256):
        if destination.exists():
            try:
                check_archive(destination, expected_bytes, expected_sha256)
            except ValueError as error:
                raise ValueError(
                    f"Invalid cached download: {error}. Delete {destination} and rerun."
                ) from error
            return {"file": destination.name, "status": "cached", "bytes": expected_bytes}

        destination.parent.mkdir(exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".part")
        errors = []
        for url in urls:
            try:
                request = Request(
                    url, headers={"User-Agent": "mittal-2026-arrow-converter/1.0"}
                )
                with urlopen(request, timeout=60) as response:
                    content_length = response.headers.get("Content-Length")
                    if content_length is not None and int(content_length) != expected_bytes:
                        raise ValueError(
                            f"Content-Length {content_length} does not match {expected_bytes}"
                        )
                    with temporary.open("wb") as sink:
                        shutil.copyfileobj(response, sink)
                check_archive(temporary, expected_bytes, expected_sha256)
                os.replace(temporary, destination)
                return {
                    "file": destination.name,
                    "status": "downloaded",
                    "bytes": expected_bytes,
                    "url": url,
                }
            except Exception as error:
                errors.append(f"{url}: {error}")
                temporary.unlink(missing_ok=True)
        raise RuntimeError("Could not download the archive:\n" + "\n".join(errors))

    return check_archive, download_archive, hashlib, os, shutil, urlopen, ZipFile


@app.cell
def _(
    ARCHIVE_NAME,
    ARCHIVE_URLS,
    DATA_DIR,
    EXPECTED_BYTES,
    EXPECTED_SHA256,
    WORKBOOK_MEMBER,
    ZipFile,
    download_archive,
):
    archive_path = DATA_DIR / ARCHIVE_NAME
    download_status = download_archive(
        ARCHIVE_URLS, archive_path, EXPECTED_BYTES, EXPECTED_SHA256
    )
    with ZipFile(archive_path) as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f"CRC check failed for archive member {bad_member}")
        if WORKBOOK_MEMBER not in archive.namelist():
            raise FileNotFoundError(f"Archive does not contain {WORKBOOK_MEMBER}")
        workbook_bytes = archive.read(WORKBOOK_MEMBER)
    print(download_status)
    print(f"Read {WORKBOOK_MEMBER}: {len(workbook_bytes):,} bytes")
    return archive_path, download_status, workbook_bytes


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Locate the two coordinate blocks

        `Sheet1` has locus-level metadata in rows 1–47 and coordinate headers in row 52.
        Rows 53 onward contain two independent blocks: columns A–C for Nanog and F–H
        for HoxB4. Each block ends at its first empty row. The reader checks the `x/y/z
        position` headers, requires three finite numbers per row, and checks each bead
        count against the workbook's `NL beads` metadata.

        The second title says `Last conformation of HoxB4Nanog gene loci`. Its separate
        metadata column says HoxB4 and its 8,938 rows match HoxB4's NL-bead count, so the
        duplicate “Nanog” in that title is treated as a labeling error.
        """
    )
    return


@app.cell
def _(workbook_bytes):
    from io import BytesIO

    import numpy as np
    import pyarrow as pa
    from openpyxl import load_workbook

    workbook = load_workbook(BytesIO(workbook_bytes), read_only=True, data_only=True)
    if workbook.sheetnames != ["Sheet1"]:
        raise ValueError(f"Unexpected sheets: {workbook.sheetnames}")
    sheet = workbook["Sheet1"]

    STRUCTURE_SPECS = (
        {"name": "Nanog", "metadata_column": 4, "coordinate_columns": (1, 2, 3)},
        {"name": "HoxB4", "metadata_column": 5, "coordinate_columns": (6, 7, 8)},
    )
    METADATA_ROWS = {
        "chromosome": 1,
        "gene": 2,
        "system_start_bp": 5,
        "gene_start_bp": 6,
        "gene_end_bp": 8,
        "system_end_bp": 10,
        "nl_beads": 14,
        "gene_start_bead_id": 15,
        "gene_end_bead_id": 20,
    }
    HEADER_ROW = 52
    FIRST_DATA_ROW = 53
    return (
        FIRST_DATA_ROW,
        HEADER_ROW,
        METADATA_ROWS,
        STRUCTURE_SPECS,
        BytesIO,
        load_workbook,
        np,
        pa,
        sheet,
        workbook,
    )


@app.cell
def _(
    ARCHIVE_NAME,
    FIRST_DATA_ROW,
    HEADER_ROW,
    METADATA_ROWS,
    WORKBOOK_MEMBER,
    np,
    pa,
    sheet,
):
    def read_structure(spec):
        metadata_column = spec["metadata_column"]
        columns = spec["coordinate_columns"]
        metadata = {
            key: sheet.cell(row=row, column=metadata_column).value
            for key, row in METADATA_ROWS.items()
        }
        if str(metadata["gene"]).lower() != spec["name"].lower():
            raise ValueError(f"Unexpected gene metadata for {spec['name']}: {metadata['gene']}")

        headers = tuple(sheet.cell(row=HEADER_ROW, column=column).value for column in columns)
        if headers != ("x position", "y position", "z position"):
            raise ValueError(f"Unexpected coordinate headers for {spec['name']}: {headers}")

        coordinates = []
        for row_number, values in enumerate(
            sheet.iter_rows(
                min_row=FIRST_DATA_ROW,
                min_col=min(columns),
                max_col=max(columns),
                values_only=True,
            ),
            start=FIRST_DATA_ROW,
        ):
            if all(value is None for value in values):
                break
            try:
                xyz = tuple(float(value) for value in values)
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Non-numeric coordinate at {spec['name']} row {row_number}: {values}"
                ) from error
            if not np.isfinite(xyz).all():
                raise ValueError(f"Non-finite coordinate at {spec['name']} row {row_number}")
            coordinates.append(xyz)

        expected_count = int(metadata["nl_beads"])
        if len(coordinates) != expected_count:
            raise ValueError(
                f"{spec['name']} has {len(coordinates):,} rows; expected {expected_count:,}"
            )
        xyz = np.asarray(coordinates, dtype=np.float64)
        chromosome = f"chr{metadata['chromosome']}"
        return spec["name"], chromosome, metadata, xyz

    def write_structure(spec, out_dir):
        name, chromosome, metadata, xyz = read_structure(spec)
        schema_metadata = {
            b"paper_doi": b"10.1038/s41467-026-68928-w",
            b"source_archive": ARCHIVE_NAME.encode(),
            b"source_member": WORKBOOK_MEMBER.encode(),
            b"structure": name.encode(),
            b"conformation": b"last conformation in source workbook",
            b"locus": (
                f"{chromosome}:{metadata['system_start_bp']}-{metadata['system_end_bp']}"
            ).encode(),
            b"gene": name.encode(),
            b"gene_start_bp": str(metadata["gene_start_bp"]).encode(),
            b"gene_end_bp": str(metadata["gene_end_bp"]).encode(),
            b"gene_start_bead_id": str(metadata["gene_start_bead_id"]).encode(),
            b"gene_end_bead_id": str(metadata["gene_end_bead_id"]).encode(),
            b"coordinate_units": b"not specified in workbook; values copied unchanged",
            b"coord_omitted": b"per-bead genomic starts are unavailable",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
            ],
            metadata=schema_metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, 0], type=pa.float64()),
                pa.array(xyz[:, 1], type=pa.float64()),
                pa.array(xyz[:, 2], type=pa.float64()),
                pa.array([chromosome] * len(xyz), type=pa.string()),
            ],
            schema=schema,
        )
        destination = out_dir / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with temporary.open("wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Wrote {destination}: {table.num_rows:,} rows")
        return {"name": name, "path": destination, "rows": table.num_rows}

    return read_structure, write_structure


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Why `coord` is omitted

        The workbook gives each 200 kb system's start/end and the gene-boundary bead IDs,
        but not a nucleosome/linker position for every bead. The paper describes an
        irregular NL chain: nucleosome beads (about 147 bp of wrapped DNA) alternate with
        linker-DNA beads of about 8 bp. Bead order alone therefore cannot establish exact
        genomic starts. The notebook does **not** divide each locus into equal intervals.
        `chr` is known and is included as `chr12` or `chr17`; the optional `coord` column
        is omitted. Locus boundaries and gene-boundary anchors remain in schema metadata.
        """
    )
    return


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, STRUCTURE_SPECS, write_structure):
    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_specs = (
        STRUCTURE_SPECS if MAX_STRUCTURES is None else STRUCTURE_SPECS[:MAX_STRUCTURES]
    )
    conversions = [write_structure(spec, OUT_DIR) for spec in selected_specs]
    print(f"Converted {len(conversions)} of {len(STRUCTURE_SPECS)} available structures")
    return conversions, selected_specs


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read back and inspect the Arrow files

        The checks below reopen each IPC file, verify its schema and row count, calculate
        coordinate ranges, and print the first three rows. Successful output contains
        exactly `x`, `y`, `z` (float64) and `chr` (string), with one row per source bead.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    validation = []
    for conversion in conversions:
        path = conversion["path"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z", "chr"]:
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        if table.num_rows != conversion["rows"]:
            raise ValueError(f"Row-count mismatch in {path.name}")
        for axis in ("x", "y", "z"):
            if table.schema.field(axis).type != pa.float64():
                raise TypeError(f"{path.name}: {axis} is not float64")
            if not np.isfinite(table[axis].to_numpy(zero_copy_only=False)).all():
                raise ValueError(f"{path.name}: non-finite {axis} coordinates")
        if table.schema.field("chr").type != pa.string():
            raise TypeError(f"{path.name}: chr is not string")

        record = {
            "file": path.name,
            "rows": table.num_rows,
            "chr": ", ".join(sorted(set(table["chr"].to_pylist()))),
            "bytes": path.stat().st_size,
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            record[f"{axis}_range"] = f"{values.min():.6f} … {values.max():.6f}"
        validation.append(record)
        print(f"\n{path.name}: {table.num_rows:,} rows, {path.stat().st_size:,} bytes")
        print(f"First three rows: {table.slice(0, 3).to_pylist()}")

    if not validation:
        print("No structures selected; set MAX_STRUCTURES to None or a positive integer.")
    return validation


@app.cell
def _(conversions, mo, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow files containing "
                f"**{sum(row['rows'] for row in validation):,}** beads "
                f"(selected {len(conversions)} structures)."
            ),
            mo.ui.table(validation),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
