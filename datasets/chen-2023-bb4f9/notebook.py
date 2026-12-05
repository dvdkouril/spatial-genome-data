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
        # Chen et al. (2023): ORCA single-cell traces to Arrow

        Convert the two FOF-CT v0.1 DNA-spot/trace core tables in
        [4DN experiment set 4DNESEQDL9UR](https://data.4dnucleome.org/experiment-set-replicates/4DNESEQDL9UR)
        accompanying **“Structural elements promote architectural stripe formation and
        facilitate ultra-long-range gene regulation at a human disease locus”**
        ([DOI: 10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009)).

        Each `Trace_ID` is one single-cell 3D chromatin structure and becomes one Arrow IPC
        file. Spots retain their source order and nanometre coordinates. `Chrom` supplies
        `chr`, and `Chrom_Start` supplies `coord`; both use GRCh38.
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

    # Global limit across both replicates. Set to a small integer for a trial run.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    SOURCES = (
        {
            "replicate": 1,
            "accession": "4DNFI6FI9J53",
            "url": "https://4dn-open-data-public.s3.amazonaws.com/fourfront-webprod/wfoutput/215b983e-a032-4936-98d7-0462fbb675fd/4DNFI6FI9J53.csv",
            "bytes": 6_989_951,
            "md5": "a39aeb9a7d28b21f617a8346f5095f2c",
        },
        {
            "replicate": 2,
            "accession": "4DNFIMISJKAP",
            "url": "https://4dn-open-data-public.s3.amazonaws.com/fourfront-webprod/wfoutput/3001c851-2f5f-4ddf-af60-4835fbd36aed/4DNFIMISJKAP.csv",
            "bytes": 6_060_447,
            "md5": "a323de76b856a290d5e9e4fbb9dbf3c2",
        },
    )
    for _source in SOURCES:
        _source["filename"] = f"{_source['accession']}.csv"

    mo.md(
        f"""
        ## Download the coordinate tables

        Download the two public 4DN open-data objects into `{DATA_DIR.name}/`
        (**{sum(_source['bytes'] for _source in SOURCES) / 1_000_000:.2f} MB** total).
        Cached files are reused after checking their size and MD5; partial downloads are not
        accepted. The companion spot-quality CSVs are not needed to reconstruct coordinates
        and are not downloaded.
        """
    )
    return (SOURCES,)


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def check_source_file(path, source):
        actual_size = path.stat().st_size
        if actual_size != source["bytes"]:
            raise ValueError(
                f"{path.name} has {actual_size:,} bytes; expected {source['bytes']:,}."
            )
        actual_md5 = file_md5(path)
        if actual_md5 != source["md5"]:
            raise ValueError(
                f"{path.name} has MD5 {actual_md5}; expected {source['md5']}. "
                "Delete the cached file and run the download again."
            )

    def download_source(data_dir, source):
        destination = data_dir / source["filename"]
        if destination.exists():
            check_source_file(destination, source)
            return destination, "cached"

        request = Request(source["url"], headers={"User-Agent": "chen-2023-arrow-converter/1.0"})
        temporary = destination.with_suffix(".csv.part")
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            check_source_file(temporary, source)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination, "downloaded"

    return check_source_file, download_source, file_md5


@app.cell
def _(DATA_DIR, SOURCES, download_source):
    downloaded_files = {}
    download_status = []
    for _source in SOURCES:
        _path, status = download_source(DATA_DIR, _source)
        downloaded_files[_source["accession"]] = _path
        download_status.append(
            {"replicate": _source["replicate"], "file": _path.name, "status": status}
        )
    download_status
    return downloaded_files, download_status


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse FOF-CT without assuming complete traces

        FOF-CT stores its column names in `##columns=(...)`, followed immediately by headerless
        CSV rows. Rows are grouped by `Trace_ID` in encounter order. Observed spots have variable
        genomic intervals and traces have variable lengths; no fixed 52-step layout, padding, or
        interpolation is imposed. The deposit description and the row-level intervals disagree,
        so the row-level intervals are authoritative here.
        """
    )
    return


@app.cell
def _():
    import csv
    import math

    REQUIRED_COLUMNS = {
        "Spot_ID",
        "Trace_ID",
        "X",
        "Y",
        "Z",
        "Chrom",
        "Chrom_Start",
        "Chrom_End",
    }

    def read_fofct(path):
        metadata = {}
        columns = None
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            for line in stream:
                stripped = line.strip()
                if stripped.startswith("##") and "=" in stripped:
                    key, value = stripped[2:].split("=", 1)
                    metadata[key] = value
                if stripped.startswith("##columns=(") and stripped.endswith(")"):
                    columns = next(csv.reader([stripped[len("##columns=(") : -1]]))
                    break
            if columns is None:
                raise ValueError(f"{path.name}: no FOF-CT columns declaration")
            missing = REQUIRED_COLUMNS.difference(columns)
            if missing:
                raise ValueError(f"{path.name}: missing columns {sorted(missing)}")
            if metadata.get("XYZ_unit") != "nm":
                raise ValueError(f"{path.name}: expected nanometre XYZ coordinates")
            if metadata.get("genome_assembly") != "GRCh38":
                raise ValueError(f"{path.name}: expected GRCh38 genomic coordinates")

            traces = {}
            closed_traces = set()
            current_trace = None
            for line_number, row in enumerate(csv.DictReader(stream, fieldnames=columns), 1):
                if None in row or any(row[column] is None for column in columns):
                    raise ValueError(f"{path.name}: malformed data row at data line {line_number}")
                trace_id = int(row["Trace_ID"])
                if trace_id != current_trace:
                    if trace_id in closed_traces:
                        raise ValueError(f"{path.name}: Trace_ID {trace_id} is not contiguous")
                    if current_trace is not None:
                        closed_traces.add(current_trace)
                    traces[trace_id] = []
                    current_trace = trace_id

                xyz = tuple(float(row[column]) for column in ("X", "Y", "Z"))
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"{path.name}: non-finite coordinate at data line {line_number}")
                chrom_start = int(row["Chrom_Start"])
                chrom_end = int(row["Chrom_End"])
                if chrom_start < 0 or chrom_end < chrom_start:
                    raise ValueError(f"{path.name}: invalid genomic interval at data line {line_number}")
                traces[trace_id].append(
                    {
                        "x": xyz[0],
                        "y": xyz[1],
                        "z": xyz[2],
                        "chr": row["Chrom"],
                        "coord": chrom_start,
                        "chrom_end": chrom_end,
                        "spot_id": row["Spot_ID"],
                    }
                )
        if not traces or any(not rows for rows in traces.values()):
            raise ValueError(f"{path.name}: no non-empty traces")
        return metadata, traces

    return REQUIRED_COLUMNS, read_fofct


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Write one Arrow IPC file per trace

        Output names combine the 4DN source accession and numeric trace ID. The Arrow columns
        are exactly `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). Coordinates are
        not rescaled or centred. `Chrom_End` and `Spot_ID` remain available in the source CSV but
        are not extra Arrow columns; source, trace, unit, and interval details are schema metadata.
        """
    )
    return


@app.cell
def _():
    import pyarrow as pa

    def arrow_schema(source, trace_id):
        return pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={
                b"paper_doi": b"10.1016/j.molcel.2023.03.009",
                b"dataset_url": b"https://data.4dnucleome.org/experiment-set-replicates/4DNESEQDL9UR/",
                b"source_file": source["filename"].encode(),
                b"biological_replicate": str(source["replicate"]).encode(),
                b"trace_id": str(trace_id).encode(),
                b"genome_assembly": b"GRCh38",
                b"coordinate_units": b"nm",
                b"method": b"ORCA chromatin tracing",
                b"coord_definition": b"GRCh38 Chrom_Start; source spots also have Chrom_End",
            },
        )

    def write_trace(source, trace_id, rows, out_dir):
        schema = arrow_schema(source, trace_id)
        table = pa.Table.from_arrays(
            [
                pa.array([row["x"] for row in rows], type=pa.float64()),
                pa.array([row["y"] for row in rows], type=pa.float64()),
                pa.array([row["z"] for row in rows], type=pa.float64()),
                pa.array([row["chr"] for row in rows], type=pa.string()),
                pa.array([row["coord"] for row in rows], type=pa.int64()),
            ],
            schema=schema,
        )
        destination = out_dir / f"{source['accession']}_trace_{trace_id:06d}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": destination.name,
            "arrow_file": destination,
            "replicate": source["replicate"],
            "trace_id": trace_id,
            "rows": len(rows),
            "interval_bp": rows[0]["chrom_end"] - rows[0]["coord"],
        }

    return arrow_schema, pa, write_trace


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, SOURCES, downloaded_files, read_fofct, write_trace):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    conversions = []
    source_summaries = []
    for _source in SOURCES:
        metadata, traces = read_fofct(downloaded_files[_source["accession"]])
        remaining = (
            len(traces)
            if MAX_STRUCTURES is None
            else max(0, MAX_STRUCTURES - len(conversions))
        )
        selected_ids = list(traces)[:remaining]
        source_summaries.append(
            {
                "replicate": _source["replicate"],
                "source": _source["filename"],
                "discovered_traces": len(traces),
                "selected_traces": len(selected_ids),
                "source_rows": sum(len(rows) for rows in traces.values()),
                "distinct_intervals": len(
                    {(row["chr"], row["coord"], row["chrom_end"]) for rows in traces.values() for row in rows}
                ),
                "chromosomes": ", ".join(
                    sorted({row["chr"] for rows in traces.values() for row in rows})
                ),
            }
        )
        for trace_id in selected_ids:
            conversions.append(write_trace(_source, trace_id, traces[trace_id], OUT_DIR))

    if len({_record["file"] for _record in conversions}) != len(conversions):
        raise ValueError("Arrow output filenames are not unique")
    return conversions, source_summaries


@app.cell
def _(MAX_STRUCTURES, conversions, mo, source_summaries):
    mo.vstack(
        [
            mo.md(
                f"Converted **{len(conversions):,}** traces containing "
                f"**{sum(_record['rows'] for _record in conversions):,}** spots "
                f"(MAX_STRUCTURES={MAX_STRUCTURES!r})."
            ),
            mo.ui.table(source_summaries),
            mo.ui.table(
                [
                    {_key: str(_value) for _key, _value in _record.items() if _key != "arrow_file"}
                    for _record in conversions
                ],
                label="Converted traces",
            ),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read back and validate every selected Arrow file

        Check the exact schema, row counts, finite coordinates, and populated genomic columns,
        then show aggregate ranges and the first few rows. A one- or two-spot trace is valid and
        is retained rather than discarded. Existing outputs outside the current selection are not
        deleted by a limited trial run.
        """
    )
    return


@app.cell
def _(conversions, pa):
    import numpy as np

    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
    }
    validation = []
    example_table = None
    for _record in conversions:
        _path = _record["arrow_file"]
        with pa.ipc.open_file(_path) as reader:
            table = reader.read_all()
        if example_table is None:
            example_table = table.slice(0, 5)
        if table.column_names != list(expected_types):
            raise ValueError(f"{_path.name}: unexpected columns {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{_path.name}: {column} is not {expected_type}")
        if table.num_rows != _record["rows"] or table.num_rows == 0:
            raise ValueError(f"{_path.name}: wrong or empty row count")
        if sum(_column.null_count for _column in table.columns) != 0:
            raise ValueError(f"{_path.name}: unexpected null values")
        if any(value is None or value == "" for value in table["chr"].to_pylist()):
            raise ValueError(f"{_path.name}: empty chromosome")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{_path.name}: non-finite {column} coordinates")
            ranges[column] = (float(values.min()), float(values.max()))
        validation.append({**_record, "ranges": ranges})

    aggregate_validation = []
    for replicate in sorted({_record["replicate"] for _record in validation}):
        selected = [_record for _record in validation if _record["replicate"] == replicate]
        aggregate_validation.append(
            {
                "replicate": replicate,
                "structures": len(selected),
                "rows": sum(_record["rows"] for _record in selected),
                "rows_per_trace_min": min(_record["rows"] for _record in selected),
                "rows_per_trace_max": max(_record["rows"] for _record in selected),
                "x_range": (
                    min(_record["ranges"]["x"][0] for _record in selected),
                    max(_record["ranges"]["x"][1] for _record in selected),
                ),
                "y_range": (
                    min(_record["ranges"]["y"][0] for _record in selected),
                    max(_record["ranges"]["y"][1] for _record in selected),
                ),
                "z_range": (
                    min(_record["ranges"]["z"][0] for _record in selected),
                    max(_record["ranges"]["z"][1] for _record in selected),
                ),
            }
        )
    return aggregate_validation, example_table, np, validation


@app.cell
def _(aggregate_validation, conversions, example_table, mo):
    if conversions:
        mo.vstack(
            [
                mo.md(f"Read back and validated **{len(conversions):,}** Arrow files."),
                mo.ui.table(aggregate_validation, label="Coordinate ranges (nm)"),
                mo.md("First five rows of the first converted trace:"),
                example_table,
            ]
        )
    else:
        mo.md("No structures selected; set `MAX_STRUCTURES` to a positive integer or `None`.")
    return


if __name__ == "__main__":
    app.run()
