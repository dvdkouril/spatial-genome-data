# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "astropy"]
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
        # Devos et al. (2024): pyHiM localizations to Arrow

        Convert the 3D DNA-FISH localization table in the
        [pyHiM small dataset](https://osf.io/6egdc/) accompanying
        **“pyHiM: a new open-source, multi-platform software package for spatial
        genomics based on multiplexed DNA-FISH imaging”**
        ([paper DOI](https://doi.org/10.1186/s13059-024-03178-x)).

        **Important:** the deposit contains unassembled detections, not final chromatin
        traces. There are no `Trace_ID`, chromosome, or genomic-position fields. This
        notebook therefore writes one **ROI-level point cloud** per Arrow file and
        preserves all detections. The single output here is not a fitted genome model
        or a single-cell chromatin trace.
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

    # Limit ROI point clouds for a trial; None converts every ROI. This does not
    # subsample detections within an output.
    MAX_STRUCTURES = None

    ARCHIVE_PATH = DATA_DIR / "test_dataset.zip"
    PARAMETERS_PATH = DATA_DIR / "pyhim-v0.9.1-parameters.json"
    SOURCE_MEMBER = "test_dataset/localizations_3D_barcode_example.dat"
    return (
        ARCHIVE_PATH,
        BASE_DIR,
        DATA_DIR,
        MAX_STRUCTURES,
        OUT_DIR,
        PARAMETERS_PATH,
        SOURCE_MEMBER,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and verify the inputs

        `test_dataset.zip` is 398,880,155 bytes (about 380 MiB). It also contains six
        large TIFF stacks, but they remain inside the ZIP: only the roughly 1 MiB ECSV
        table is read. The second download is the parameter file from the paper's
        pyHiM **v0.9.1** release, pinned by Git commit, which documents acquisition
        pixel sizes. Existing files are reused only after size and SHA-256 checks;
        new downloads are written atomically.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    DOWNLOADS = {
        "test_dataset.zip": (
            "https://osf.io/download/82fdg/",
            398_880_155,
            "f10a99f848beb4e1dfcebfdd69a95df1d468c2fff31292d3f90bfeba569f7f44",
        ),
        "pyhim-v0.9.1-parameters.json": (
            "https://raw.githubusercontent.com/pyHi-M/pyHiM/"
            "0755221cc53ecdca04bf20f803781a7fb8eb1c10/"
            "src/toolbox/parameter_file/parameters.json",
            3_843,
            "b48357fd914b8a87e358fad98e2efe8baf84fb4506e0d0ee732924ae1628517e",
        ),
    }

    def file_sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def check_download(path, expected_size, expected_sha256):
        actual_size = path.stat().st_size
        if actual_size != expected_size:
            raise ValueError(
                f"{path} has {actual_size:,} bytes; expected {expected_size:,}. "
                "Delete the bad cached file and rerun."
            )
        actual_sha256 = file_sha256(path)
        if actual_sha256 != expected_sha256:
            raise ValueError(
                f"{path} has SHA-256 {actual_sha256}; expected {expected_sha256}. "
                "Delete the bad cached file and rerun."
            )

    def download_file(url, destination, expected_size, expected_sha256):
        if destination.exists():
            check_download(destination, expected_size, expected_sha256)
            return "cached"

        temporary = destination.with_suffix(destination.suffix + ".part")
        request = Request(
            url, headers={"User-Agent": "devos-2024-pyhim-arrow-converter/1.0"}
        )
        try:
            with urlopen(request, timeout=90) as response, temporary.open("wb") as out:
                shutil.copyfileobj(response, out, length=8 * 1024 * 1024)
            check_download(temporary, expected_size, expected_sha256)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return DOWNLOADS, check_download, download_file, file_sha256


@app.cell
def _(DATA_DIR, DOWNLOADS, download_file):
    download_status = []
    for filename, (url, expected_size, expected_sha256) in DOWNLOADS.items():
        status = download_file(url, DATA_DIR / filename, expected_size, expected_sha256)
        download_status.append(
            {"file": filename, "bytes": expected_size, "status": status}
        )
    download_status
    return (download_status,)


@app.cell
def _(ARCHIVE_PATH, SOURCE_MEMBER, mo):
    import zipfile

    with zipfile.ZipFile(ARCHIVE_PATH) as inventory_archive:
        inventory_archive.getinfo(SOURCE_MEMBER)  # Fail if the table is absent.
        archive_inventory = [
            {
                "member": member.filename,
                "uncompressed_bytes": member.file_size,
                "compressed_bytes": member.compress_size,
            }
            for member in inventory_archive.infolist()
            if not member.is_dir()
        ]

    mo.vstack(
        [
            mo.md(
                f"The archive contains **{len(archive_inventory)} files**. "
                "The TIFFs are inventory-only and are never extracted."
            ),
            mo.ui.table(archive_inventory),
        ]
    )
    return archive_inventory, zipfile


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the ECSV table

        Astropy reads the ECSV header and typed columns directly from the ZIP member.
        `xcentroid`, `ycentroid`, and `zcentroid` supply the coordinates. `Buid`,
        `Barcode #`, and `id` identify a detection, its barcode label, and its
        within-barcode index. The table has no barcode-to-genome map.
        """
    )
    return


@app.cell
def _(ARCHIVE_PATH, SOURCE_MEMBER, mo, zipfile):
    import io

    import numpy as np
    import pyarrow as pa
    from astropy.table import Table

    with zipfile.ZipFile(ARCHIVE_PATH) as localization_archive:
        with localization_archive.open(SOURCE_MEMBER) as binary_stream:
            with io.TextIOWrapper(binary_stream, encoding="utf-8") as text_stream:
                localizations = Table.read(text_stream.read(), format="ascii.ecsv")

    required_columns = {
        "Buid",
        "ROI #",
        "CellID #",
        "Barcode #",
        "id",
        "xcentroid",
        "ycentroid",
        "zcentroid",
    }
    missing_columns = required_columns.difference(localizations.colnames)
    if missing_columns:
        raise ValueError(f"Missing localization columns: {sorted(missing_columns)}")
    if len(localizations) == 0:
        raise ValueError("The localization table is empty")

    coordinates = {
        axis: np.asarray(localizations[f"{axis}centroid"], dtype=np.float64)
        for axis in ("x", "y", "z")
    }
    for source_axis, source_values in coordinates.items():
        if not np.isfinite(source_values).all():
            raise ValueError(
                f"Non-finite {source_axis} coordinates in the source table"
            )

    buids = [str(value) for value in localizations["Buid"]]
    if len(buids) != len(set(buids)):
        raise ValueError("Buid values are expected to identify detections uniquely")

    roi_values = np.asarray(localizations["ROI #"], dtype=np.int64)
    cell_values = np.asarray(localizations["CellID #"], dtype=np.int64)
    barcode_values = np.asarray(localizations["Barcode #"], dtype=np.int64)
    detection_values = np.asarray(localizations["id"], dtype=np.int64)

    source_summary = {
        "detections": len(localizations),
        "ROIs": sorted(set(roi_values.tolist())),
        "CellID values": sorted(set(cell_values.tolist())),
        "barcodes": sorted(set(barcode_values.tolist())),
        "unique Buid values": len(set(buids)),
    }
    preview_columns = [
        "Buid",
        "ROI #",
        "CellID #",
        "Barcode #",
        "id",
        "xcentroid",
        "ycentroid",
        "zcentroid",
    ]
    source_preview = [
        {name: str(localizations[name][row]) for name in preview_columns}
        for row in range(min(5, len(localizations)))
    ]
    mo.vstack(
        [mo.md(f"Source summary: `{source_summary}`"), mo.ui.table(source_preview)]
    )
    return (
        barcode_values,
        buids,
        cell_values,
        coordinates,
        detection_values,
        localizations,
        np,
        pa,
        roi_values,
        source_preview,
        source_summary,
    )


@app.cell
def _(PARAMETERS_PATH, mo):
    import json

    with PARAMETERS_PATH.open(encoding="utf-8") as stream:
        pyhim_parameters = json.load(stream)
    acquisition = pyhim_parameters["common"]["acquisition"]
    pixel_size_xy_um = float(acquisition["pixelSizeXY"])
    pixel_size_z_um = float(acquisition["pixelSizeZ"])
    z_binning = int(acquisition["zBinning"])
    binned_z_step_um = pixel_size_z_um * z_binning

    mo.md(
        f"""
        ## Interpret groups and coordinates conservatively

        The release parameters give **{pixel_size_xy_um:g} µm/pixel in XY**, a
        **{pixel_size_z_um:g} µm Z step**, and **zBinning = {z_binning}**. pyHiM's
        trace builder consequently uses {binned_z_step_um:g} µm per binned Z unit.
        **No scaling is applied here:** Arrow receives the published centroid values
        unchanged, and these scale factors are recorded as schema metadata.

        A final pyHiM trace table instead has `Trace_ID`, `Chrom`, `Chrom_Start`, and
        `Chrom_End`. Those fields are absent, and `CellID # = 0` denotes unassigned
        background in pyHiM. Running another clustering or masking step would create
        new analysis results, so this notebook does not do that. It groups only by ROI.

        `barcode`, `detection_id`, `roi`, `cell_id`, `buid`, and zero-based `source_row`
        retain identity and grouping information. `chr` and `coord` are omitted rather
        than guessing from barcode numbers. Source row order is preserved; it is not a
        claim that consecutive detections form a polymer path.
        """
    )
    return (
        acquisition,
        binned_z_step_um,
        pixel_size_xy_um,
        pixel_size_z_um,
        pyhim_parameters,
        z_binning,
    )


@app.cell
def _(MAX_STRUCTURES, np, roi_values):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    indices_by_roi = {}
    for index, roi in enumerate(roi_values):
        indices_by_roi.setdefault(int(roi), []).append(index)

    roi_groups = [
        (roi, np.asarray(indices_by_roi[roi], dtype=np.int64))
        for roi in sorted(indices_by_roi)
    ]
    selected_groups = (
        roi_groups if MAX_STRUCTURES is None else roi_groups[:MAX_STRUCTURES]
    )
    return indices_by_roi, roi_groups, selected_groups


@app.cell
def _(
    ARCHIVE_PATH,
    OUT_DIR,
    SOURCE_MEMBER,
    binned_z_step_um,
    barcode_values,
    buids,
    cell_values,
    coordinates,
    detection_values,
    file_sha256,
    np,
    pa,
    pixel_size_xy_um,
    roi_values,
):
    def convert_roi_point_cloud(roi, indices):
        name = f"roi_{roi}_localizations"
        metadata = {
            b"paper_doi": b"10.1186/s13059-024-03178-x",
            b"dataset_url": b"https://osf.io/6egdc/",
            b"source_archive": ARCHIVE_PATH.name.encode(),
            b"source_member": SOURCE_MEMBER.encode(),
            b"source_archive_sha256": file_sha256(ARCHIVE_PATH).encode(),
            b"structure_type": (
                b"unassembled 3D DNA-FISH localization point cloud for one ROI; "
                b"not a chromatin trace"
            ),
            b"roi": str(roi).encode(),
            b"coordinates_transformed": b"no",
            b"coordinate_units": b"unscaled source-table pixel/binned-plane units",
            b"pyhim_v0.9.1_pixel_size_xy_um": str(pixel_size_xy_um).encode(),
            b"pyhim_v0.9.1_binned_z_step_um": str(binned_z_step_um).encode(),
            b"genomic_mapping": b"unavailable; chr and coord deliberately omitted",
            b"source_row": b"zero-based row in the source ECSV table",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("barcode", pa.int64(), nullable=False),
                pa.field("detection_id", pa.int64(), nullable=False),
                pa.field("roi", pa.int64(), nullable=False),
                pa.field("cell_id", pa.int64(), nullable=False),
                pa.field("buid", pa.string(), nullable=False),
                pa.field("source_row", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        arrays = [coordinates[axis][indices] for axis in ("x", "y", "z")]
        arrays.extend(
            [
                barcode_values[indices],
                detection_values[indices],
                roi_values[indices],
                cell_values[indices],
                [buids[int(index)] for index in indices],
                indices,
            ]
        )
        table = pa.Table.from_arrays(arrays, schema=schema)

        destination = OUT_DIR / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

        return {
            "structure": name,
            "roi": roi,
            "detections": table.num_rows,
            "barcodes": len(np.unique(barcode_values[indices])),
            "arrow_file": destination,
        }

    return (convert_roi_point_cloud,)


@app.cell
def _(convert_roi_point_cloud, selected_groups):
    conversions = [
        convert_roi_point_cloud(roi, indices) for roi, indices in selected_groups
    ]
    conversions
    return (conversions,)


@app.cell
def _(MAX_STRUCTURES, conversions, mo, roi_groups):
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(roi_groups)}** ROI point clouds; converted "
                f"**{len(conversions)}** (MAX_STRUCTURES={MAX_STRUCTURES!r})."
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
        ## Validate the Arrow results

        Read each IPC file back, check column types and source-row fidelity, require
        finite coordinates, and report ranges. The checks also ensure that `chr` and
        `coord` remain absent and that all selected source detections occur exactly once.
        """
    )
    return


@app.cell
def _(
    MAX_STRUCTURES,
    barcode_values,
    buids,
    conversions,
    coordinates,
    localizations,
    np,
    pa,
):
    expected_columns = [
        "x",
        "y",
        "z",
        "barcode",
        "detection_id",
        "roi",
        "cell_id",
        "buid",
        "source_row",
    ]
    validation = []
    converted_source_rows = []
    for record in conversions:
        path = record["arrow_file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != expected_columns:
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        for column in ("x", "y", "z"):
            if table.schema.field(column).type != pa.float64():
                raise TypeError(f"{path.name}: {column} is not float64")
        if "chr" in table.column_names or "coord" in table.column_names:
            raise ValueError(f"{path.name}: genomic columns should be absent")
        if table.num_rows != record["detections"]:
            raise ValueError(f"{path.name}: row count mismatch")

        source_rows = table["source_row"].to_numpy(zero_copy_only=False)
        if len(set(source_rows.tolist())) != table.num_rows:
            raise ValueError(f"{path.name}: duplicate source rows")
        converted_source_rows.extend(source_rows.tolist())
        ranges = {}
        for output_axis in ("x", "y", "z"):
            output_values = table[output_axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(output_values).all():
                raise ValueError(f"{path.name}: non-finite {output_axis} coordinates")
            if not np.array_equal(output_values, coordinates[output_axis][source_rows]):
                raise ValueError(f"{path.name}: {output_axis} differs from the source")
            ranges[output_axis] = (
                float(output_values.min()),
                float(output_values.max()),
            )
        if (
            table["barcode"].to_numpy(zero_copy_only=False).tolist()
            != barcode_values[source_rows].tolist()
        ):
            raise ValueError(f"{path.name}: barcode identities differ from source")
        if table["buid"].to_pylist() != [buids[int(row)] for row in source_rows]:
            raise ValueError(f"{path.name}: detection UUIDs differ from source")

        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "columns": ", ".join(table.column_names),
            }
        )

    if len(converted_source_rows) != len(set(converted_source_rows)):
        raise ValueError("A source detection was written to more than one output")
    expected_total = (
        len(localizations)
        if MAX_STRUCTURES is None
        else sum(record["detections"] for record in conversions)
    )
    if len(converted_source_rows) != expected_total:
        raise ValueError("Not all selected source detections were converted")

    output_previews = {}
    for preview_record in conversions:
        with pa.ipc.open_file(preview_record["arrow_file"]) as preview_reader:
            output_previews[preview_record["arrow_file"].name] = (
                preview_reader.read_all().slice(0, 3).to_pylist()
            )
    return converted_source_rows, expected_columns, output_previews, validation


@app.cell
def _(MAX_STRUCTURES, conversions, mo, output_previews, validation):
    total_rows = sum(row["rows"] for row in validation)
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow files with **{total_rows:,}** "
                f"detections in total. `chr` and `coord`: **absent**. "
                f"MAX_STRUCTURES={MAX_STRUCTURES!r}."
            ),
            mo.ui.table(validation),
            mo.md("First three output rows per file:"),
            mo.ui.table(
                [
                    {"file": filename, "rows": str(rows)}
                    for filename, rows in output_previews.items()
                ]
            ),
        ]
    )
    print(
        f"Wrote and validated {len(conversions)} Arrow file(s), "
        f"{total_rows:,} detections total."
    )
    return (total_rows,)


if __name__ == "__main__":
    app.run()
