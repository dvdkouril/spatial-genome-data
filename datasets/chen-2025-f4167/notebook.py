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
        # ChromPolymerDB example models to Arrow

        Convert one example locus from [ChromPolymerDB](https://chrompolymerdb.bme.uic.edu/),
        the portal accompanying Chen et al., **“ChromPolymerDB: a high-resolution database
        of single-cell 3D chromatin structures for functional genomics”**
        ([10.1093/nar/gkaf1233](https://doi.org/10.1093/nar/gkaf1233)).

        ChromPolymerDB holds about 100 million human chromatin conformations; this notebook
        deliberately converts only the portal's **GM12878 chr8:127,200,000–127,750,000**
        example, not the whole database. That download is an ensemble of 5,000 sBIF models
        at 5 kb resolution. Each model becomes one Arrow IPC file readable by uchimata.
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

    # Set to a small integer for a trial; None converts all 5,000 models in the download.
    MAX_STRUCTURES = None

    # These values reproduce one of the five examples listed by the web interface.
    # When editing them, also update/remove expected_bytes and set is_example appropriately.
    EXAMPLE = {
        "cell_line": "GM12878",
        "chromosome_name": "chr8",
        "sequences": {"start": 127_200_000, "end": 127_750_000},
        "is_example": True,
        "expected_bytes": 54_392_971,
    }
    API_URL = (
        "https://chrompolymerdb.bme.uic.edu/api/"
        "downloadFullChromosome3DPositionData"
    )
    RESOLUTION_BP = 5_000
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    return (
        API_URL,
        BASE_DIR,
        DATA_DIR,
        EXAMPLE,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        RESOLUTION_BP,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download the position CSV

        The web application sends a JSON `POST` request to
        `/api/downloadFullChromosome3DPositionData`. The request below uses the same body;
        `is_example=True` selects a cached portal example. The 54,392,971-byte (51.9 MiB)
        response is saved under `data/` and reused on later runs. A `.part` file prevents an
        interrupted transfer from being mistaken for a complete download.

        To request another locus, edit `EXAMPLE` above. Set `is_example=False` unless it is
        one of the five examples shown by the site. Every response contains all 5,000 models
        for the selected locus, so large loci can produce very large CSVs. This notebook
        refuses any response whose declared size exceeds 5 GiB.
        """
    )
    return


@app.cell
def _():
    import json
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_positions(api_url, example, data_dir, max_bytes):
        payload = {key: value for key, value in example.items() if key != "expected_bytes"}
        start = example["sequences"]["start"]
        end = example["sequences"]["end"]
        filename = (
            f"{example['cell_line']}_{example['chromosome_name']}_{start}_{end}"
            "_position_data.csv"
        )
        destination = data_dir / filename
        expected_bytes = example.get("expected_bytes")
        if destination.exists():
            actual_bytes = destination.stat().st_size
            if expected_bytes is not None and actual_bytes != expected_bytes:
                raise ValueError(
                    f"Cached {destination} has {actual_bytes:,} bytes; expected "
                    f"{expected_bytes:,}. Delete it before downloading again."
                )
            return destination, {
                "file": destination.name,
                "bytes": actual_bytes,
                "status": "cached",
            }

        request = Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": "chen-2025-chrompolymerdb-arrow/1.0",
            },
            method="POST",
        )
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response:
                content_length = response.headers.get("Content-Length")
                if content_length is not None and int(content_length) > max_bytes:
                    raise ValueError(
                        f"Refusing {int(content_length) / 1024**3:.2f} GiB download; "
                        "request a shorter locus."
                    )
                with temporary.open("wb") as output:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                        if output.tell() > max_bytes:
                            raise ValueError("Download exceeded the 5 GiB safety limit")
            actual_bytes = temporary.stat().st_size
            if content_length is not None and actual_bytes != int(content_length):
                raise ValueError(
                    f"Incomplete download: {actual_bytes:,} of {int(content_length):,} bytes"
                )
            if expected_bytes is not None and actual_bytes != expected_bytes:
                raise ValueError(
                    f"Downloaded {actual_bytes:,} bytes; expected {expected_bytes:,}. "
                    "If the portal example changed, update expected_bytes in EXAMPLE."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination, {
            "file": destination.name,
            "bytes": actual_bytes,
            "status": "downloaded",
        }

    return (download_positions,)


@app.cell
def _(API_URL, DATA_DIR, EXAMPLE, MAX_DOWNLOAD_BYTES, download_positions, mo):
    csv_path, download_status = download_positions(
        API_URL, EXAMPLE, DATA_DIR, MAX_DOWNLOAD_BYTES
    )
    mo.md(
        f"**{download_status['status'].capitalize()}:** `{csv_path.name}` "
        f"({download_status['bytes']:,} bytes)."
    )
    return csv_path, download_status


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read and order the models

        The CSV has one row per bead and repeats `sampleid`, `pid`, chromosome, and locus
        metadata. `sampleid` identifies a conformation. Within each conformation, **sorting
        by `pid` gives bead order**, exactly as in the portal's viewer; `pid` itself is only
        a database identifier. `start_value` and `end_value` describe the whole locus, not
        individual beads.

        We read only the needed columns, sort by `(sampleid, pid)`, and find contiguous model
        slices. This avoids assuming that the server returns rows in a convenient order.
        """
    )
    return


@app.cell
def _(EXAMPLE, csv_path, mo):
    import numpy as np
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.csv as csv

    column_types = {
        "pid": pa.int64(),
        "cell_line": pa.string(),
        "chrid": pa.string(),
        "sampleid": pa.int64(),
        "start_value": pa.int64(),
        "end_value": pa.int64(),
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
    }
    source_table = csv.read_csv(
        csv_path,
        convert_options=csv.ConvertOptions(
            include_columns=list(column_types), column_types=column_types
        ),
    )
    if source_table.num_rows == 0:
        raise ValueError("The position CSV contains no bead rows")
    order = pc.sort_indices(
        source_table, sort_keys=[("sampleid", "ascending"), ("pid", "ascending")]
    )
    source_table = source_table.take(order)

    for _column in ("cell_line", "chrid", "start_value", "end_value"):
        _values = pc.unique(source_table[_column])
        if len(_values) != 1:
            raise ValueError(f"Expected one {_column} per download, found {len(_values)}")
    locus = {
        "cell_line": source_table["cell_line"][0].as_py(),
        "chrid": source_table["chrid"][0].as_py(),
        "start": source_table["start_value"][0].as_py(),
        "end": source_table["end_value"][0].as_py(),
    }
    expected_locus = {
        "cell_line": EXAMPLE["cell_line"],
        "chrid": EXAMPLE["chromosome_name"],
        "start": EXAMPLE["sequences"]["start"],
        "end": EXAMPLE["sequences"]["end"],
    }
    if locus != expected_locus:
        raise ValueError(f"CSV locus {locus} does not match request {expected_locus}")

    sample_ids = source_table["sampleid"].to_numpy(zero_copy_only=False)
    model_ids, group_starts = np.unique(sample_ids, return_index=True)
    group_ends = np.append(group_starts[1:], len(sample_ids))
    model_groups = [
        (int(model_id), int(start), int(end))
        for model_id, start, end in zip(model_ids, group_starts, group_ends)
    ]
    mo.md(
        f"Read **{source_table.num_rows:,} rows** in **{len(model_groups):,} models**. "
        f"Beads per model: **{min(e-s for _, s, e in model_groups):,}–"
        f"{max(e-s for _, s, e in model_groups):,}**."
    )
    return csv, locus, model_groups, np, pa, pc, source_table


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert one model per Arrow file

        The web viewer assigns each PID-sorted bead a zero-based index and calculates its
        5 kb interval as:

        ```text
        bead_start = ceil(start_value / 5000) * 5000 + bead_index * 5000
        bead_end   = bead_start + 5000
        ```

        `coord` is `bead_start`; `chr` comes from `chrid`. For this example, bead starts run
        from 127,200,000 through 127,745,000 bp. Coordinates are copied as float64 without
        centering or rescaling. The CSV has no unit column, but the paper applies an 80 nm
        distance threshold and the viewer labels these distances `nm`; that convention is
        recorded in schema metadata. The paper states that input Hi-C data are on **hg38**.

        Only the uchimata columns `x`, `y`, `z`, `chr`, and `coord` are written. The model ID
        is retained in the filename and Arrow schema metadata rather than repeated as a
        column. `MAX_STRUCTURES` limits models after sorting by `sampleid`.
        """
    )
    return


@app.cell
def _(EXAMPLE, MAX_STRUCTURES, OUT_DIR, RESOLUTION_BP, csv_path, locus, model_groups, np, pa):
    import math
    import re

    def write_model(source_table, group, resolution_bp):
        model_id, start, end = group
        model = source_table.slice(start, end - start)
        pids = model["pid"].to_numpy(zero_copy_only=False)
        if len(np.unique(pids)) != len(pids):
            raise ValueError(f"Model {model_id} has duplicate pid values")
        coordinates = model.select(["x", "y", "z"])
        for column in ("x", "y", "z"):
            values = coordinates[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"Model {model_id} has non-finite {column} values")

        bead_count = model.num_rows
        first_bead = math.ceil(locus["start"] / resolution_bp) * resolution_bp
        bead_starts = first_bead + np.arange(bead_count, dtype=np.int64) * resolution_bp
        metadata = {
            b"paper_doi": b"10.1093/nar/gkaf1233",
            b"source": b"https://chrompolymerdb.bme.uic.edu/",
            b"source_csv": csv_path.name.encode(),
            b"sample_id": str(model_id).encode(),
            b"cell_line": locus["cell_line"].encode(),
            b"genome_assembly": b"hg38",
            b"locus": (
                f"{locus['chrid']}:{locus['start']}-{locus['end']}"
            ).encode(),
            b"resolution_bp": str(resolution_bp).encode(),
            b"coordinate_units": b"nm (portal convention; no unit column in CSV)",
            b"bead_order": b"ascending pid within sampleid",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                coordinates["x"],
                coordinates["y"],
                coordinates["z"],
                pa.array([locus["chrid"]] * bead_count, type=pa.string()),
                pa.array(bead_starts, type=pa.int64()),
            ],
            schema=schema,
        )
        locus_name = re.sub(
            r"[^A-Za-z0-9_.-]+",
            "_",
            f"{locus['cell_line']}_{locus['chrid']}_{locus['start']}_{locus['end']}",
        )
        destination = OUT_DIR / f"{locus_name}_sample_{model_id:05d}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": destination.name,
            "path": destination,
            "sample_id": model_id,
            "rows": bead_count,
            "first_coord": int(bead_starts[0]),
            "last_coord": int(bead_starts[-1]),
        }

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_groups = (
        model_groups if MAX_STRUCTURES is None else model_groups[:MAX_STRUCTURES]
    )
    conversions = [write_model(source_table, group, RESOLUTION_BP) for group in selected_groups]
    return conversions, selected_groups, write_model


@app.cell
def _(MAX_STRUCTURES, conversions, mo, model_groups):
    preview = conversions[:3] + conversions[-2:] if len(conversions) > 5 else conversions
    mo.vstack(
        [
            mo.md(
                f"Converted **{len(conversions):,} of {len(model_groups):,} models** "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`). "
                f"Total beads written: **{sum(row['rows'] for row in conversions):,}**."
            ),
            mo.ui.table(
                [{key: str(value) for key, value in row.items() if key != "path"} for row in preview],
                label="First/last outputs (preview)",
            ),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow outputs

        Read every converted file back with `pyarrow.ipc.open_file`. Check its five columns
        and types, model metadata, finite coordinates, chromosome values, and genomic start
        positions. The final summary reports aggregate coordinate ranges and a few example
        files rather than printing thousands of rows.
        """
    )
    return


@app.cell
def _(conversions, locus, np, pa):
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
    }
    global_ranges = {axis: [float("inf"), float("-inf")] for axis in ("x", "y", "z")}
    validation_preview = []
    row_counts = []
    total_bytes = 0

    for index, record in enumerate(conversions):
        path = record["path"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        for _column, _expected_type in expected_types.items():
            if table.schema.field(_column).type != _expected_type:
                raise TypeError(f"{path.name}: {_column} is not {_expected_type}")
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count changed after writing")
        if table.schema.metadata[b"sample_id"] != str(record["sample_id"]).encode():
            raise ValueError(f"{path.name}: sample ID metadata mismatch")
        if set(table["chr"].to_pylist()) != {locus["chrid"]}:
            raise ValueError(f"{path.name}: chromosome mismatch")
        expected_coord = record["first_coord"] + np.arange(table.num_rows, dtype=np.int64) * 5000
        actual_coord = table["coord"].to_numpy(zero_copy_only=False)
        if not np.array_equal(actual_coord, expected_coord):
            raise ValueError(f"{path.name}: incorrect genomic coordinates")

        file_ranges = {}
        for axis in ("x", "y", "z"):
            _values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(_values).all():
                raise ValueError(f"{path.name}: non-finite {axis} coordinate")
            axis_min, axis_max = float(_values.min()), float(_values.max())
            file_ranges[axis] = (axis_min, axis_max)
            global_ranges[axis][0] = min(global_ranges[axis][0], axis_min)
            global_ranges[axis][1] = max(global_ranges[axis][1], axis_max)
        row_counts.append(table.num_rows)
        total_bytes += path.stat().st_size
        if index < 3 or index >= len(conversions) - 2:
            validation_preview.append(
                {
                    "file": path.name,
                    "rows": table.num_rows,
                    "x_range": file_ranges["x"],
                    "y_range": file_ranges["y"],
                    "z_range": file_ranges["z"],
                    "first_rows": table.slice(0, 2).to_pylist(),
                }
            )
    validation_summary = {
        "files": len(conversions),
        "rows_total": sum(row_counts),
        "rows_per_file": (
            f"{min(row_counts)}–{max(row_counts)}" if row_counts else "none"
        ),
        "arrow_bytes_total": total_bytes,
        "coordinate_ranges": (
            {axis: tuple(bounds) for axis, bounds in global_ranges.items()}
            if conversions
            else None
        ),
        "chr": locus["chrid"],
        "coord_filled": True,
    }
    return validation_preview, validation_summary


@app.cell
def _(mo, validation_preview, validation_summary):
    ranges = validation_summary["coordinate_ranges"]
    range_text = (
        "; ".join(f"**{axis}** {bounds[0]:,.6f} to {bounds[1]:,.6f}" for axis, bounds in ranges.items())
        if ranges is not None
        else "no files selected"
    )
    mo.vstack(
        [
            mo.md(
                f"Validated **{validation_summary['files']:,} Arrow files** containing "
                f"**{validation_summary['rows_total']:,} beads**. Rows per file: "
                f"**{validation_summary['rows_per_file']}**.<br/>Coordinate ranges: {range_text}."
                f"<br/>Output size: **{validation_summary['arrow_bytes_total']:,} bytes**."
            ),
            mo.ui.table(
                [{key: str(value) for key, value in row.items()} for row in validation_preview],
                label="Validated examples and their first two beads",
            ),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
