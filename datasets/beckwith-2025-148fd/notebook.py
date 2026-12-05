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
        # Beckwith et al. (2025): single-cell mitotic DNA traces to Arrow

        Convert the experimental 3D DNA-FISH traces in
        [figshare 27003022](https://doi.org/10.6084/m9.figshare.27003022), accompanying
        **“Nanoscale DNA tracing reveals the self-organization mechanism of mitotic
        chromosomes”** ([paper DOI](https://doi.org/10.1016/j.cell.2025.02.028)).
        Each `trace_id` becomes one Arrow IPC file that uchimata can read.

        The source contains human HeLa Kyoto traces from whole chromosomes 2 and 14 at
        1 Mb resolution and six regional libraries at 200 kb or 12 kb resolution.
        Coordinates are copied unchanged in nanometres. The deposit does not identify
        the genome assembly, so genomic positions are not remapped to an assembly.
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

    # Set to a small integer to convert only the first N numeric trace IDs;
    # None converts every trace. Files from earlier runs are not deleted.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    ARCHIVE_URL = "https://ndownloader.figshare.com/files/49146478"
    ARCHIVE_NAME = "mitofold1_data_code.zip"
    ARCHIVE_SIZE = 164_750_169
    ARCHIVE_MD5 = "db43decb193533bb7bd65cb6bad3cc4d"
    TRACE_MEMBER = "exp_data/mitofold_traces.csv.gz"
    README_MEMBER = "exp_data/README.txt"
    TRACE_SIZE = 162_140_697

    mo.md(
        f"""
        ## Download and extract the source

        Download only the **164.8 MB** data/code archive, not the optional movie. Reuse
        `{DATA_DIR.name}/{ARCHIVE_NAME}` if its size and MD5 match the figshare record.
        Then extract just the **162.1 MB** gzip CSV and its README into
        `{DATA_DIR.name}/exp_data/`; analysis code, notebooks, and summary tables are not
        needed for conversion.
        """
    )
    return (
        ARCHIVE_MD5,
        ARCHIVE_NAME,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        README_MEMBER,
        TRACE_MEMBER,
        TRACE_SIZE,
    )


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_archive(url, destination, expected_size, expected_md5):
        """Download atomically, or validate and reuse a cached archive."""
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has the wrong size; delete it and rerun."
                )
        else:
            request = Request(
                url, headers={"User-Agent": "beckwith-2025-arrow-converter/1.0"}
            )
            temporary = destination.with_suffix(destination.suffix + ".part")
            try:
                with urlopen(request, timeout=120) as response, temporary.open("wb") as out:
                    shutil.copyfileobj(response, out, length=1024 * 1024)
                if temporary.stat().st_size != expected_size:
                    raise ValueError(f"Incomplete download: {temporary}")
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)

        digest = hashlib.md5()
        with destination.open("rb") as source:
            while block := source.read(1024 * 1024):
                digest.update(block)
        if digest.hexdigest() != expected_md5:
            raise ValueError(f"MD5 mismatch for {destination}; delete it and rerun.")
        return {"file": destination.name, "bytes": expected_size, "md5": expected_md5}

    return download_archive, os


@app.cell
def _(ARCHIVE_MD5, ARCHIVE_NAME, ARCHIVE_SIZE, ARCHIVE_URL, DATA_DIR, download_archive):
    archive_path = DATA_DIR / ARCHIVE_NAME
    download_status = download_archive(
        ARCHIVE_URL, archive_path, ARCHIVE_SIZE, ARCHIVE_MD5
    )
    download_status
    return (archive_path,)


@app.cell
def _(os):
    import zipfile

    def extract_member(archive_path, member_name, destination, expected_size=None):
        """Extract one member atomically and reuse a size-checked cached copy."""
        if destination.exists():
            if expected_size is not None and destination.stat().st_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has the wrong size; delete it and rerun."
                )
            return {"file": str(destination), "status": "cached"}

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with zipfile.ZipFile(archive_path) as archive:
                with archive.open(member_name) as source, temporary.open("wb") as out:
                    while block := source.read(1024 * 1024):
                        out.write(block)
            if expected_size is not None and temporary.stat().st_size != expected_size:
                raise ValueError(f"Extracted {member_name} has the wrong size")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {"file": str(destination), "status": "extracted"}

    return (extract_member,)


@app.cell
def _(
    DATA_DIR,
    README_MEMBER,
    TRACE_MEMBER,
    TRACE_SIZE,
    archive_path,
    extract_member,
):
    trace_csv = DATA_DIR / TRACE_MEMBER
    source_readme = DATA_DIR / README_MEMBER
    extraction_status = [
        extract_member(archive_path, TRACE_MEMBER, trace_csv, TRACE_SIZE),
        extract_member(archive_path, README_MEMBER, source_readme),
    ]
    extraction_status
    return source_readme, trace_csv


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the traces without discarding QC rows

        Read columns by name: the CSV stores coordinates in `z,y,x` order and begins
        with an unnamed pandas index. `trace_id` identifies a structure. `g_pos` is the
        genomic position in bp and becomes nullable integer `coord`; `ChrN` in `region`
        becomes `chrN`. Experiment, field of view, cell type, nuclear label, phase, and
        region are trace-level Arrow schema metadata.

        **No rows are filtered.** The per-locus `QC` flag is copied as an integer column.
        The analysis code defines it using signal/background, fit widths, and position
        limits, while the data README itself does not define it. Every regional trace has
        one terminal QC=0 row with blank `g_pos`; its `coord` stays null but its numeric
        coordinates are retained as published.
        """
    )
    return


@app.cell
def _():
    import numpy as np
    import pyarrow as pa
    import pyarrow.csv

    def read_trace_csv(path):
        column_types = {
            "trace_id": pa.int64(),
            "frame": pa.float64(),  # decimal source values, with nulls in whole-chromosome data
            "region": pa.string(),
            "g_pos": pa.float64(),  # decimal source values; checked before integer conversion
            "x": pa.float64(),
            "y": pa.float64(),
            "z": pa.float64(),
            "QC": pa.int64(),
            "exp": pa.string(),
            "position": pa.string(),
            "cell_type": pa.string(),
            "nuc_label": pa.int64(),
            "phase": pa.string(),
        }
        options = pa.csv.ConvertOptions(
            include_columns=list(column_types),
            column_types=column_types,
            strings_can_be_null=True,
            null_values=[""],
        )
        return pa.csv.read_csv(path, convert_options=options)

    return np, pa, read_trace_csv


@app.cell
def _(read_trace_csv, trace_csv):
    source_table = read_trace_csv(trace_csv)
    if source_table.num_rows == 0:
        raise ValueError("The source CSV has no trace rows")
    return (source_table,)


@app.cell
def _(np, source_table):
    def find_trace_spans(table):
        """Locate contiguous trace IDs and prove that no ID occurs in two runs."""
        ids = table["trace_id"].combine_chunks().to_numpy(zero_copy_only=False)
        starts = np.concatenate(([0], np.flatnonzero(ids[1:] != ids[:-1]) + 1))
        ends = np.concatenate((starts[1:], [len(ids)]))
        ids_at_starts = ids[starts]
        if len(np.unique(ids_at_starts)) != len(starts):
            raise ValueError("A trace_id occurs in non-contiguous CSV rows")
        spans = {
            int(trace_id): (int(start), int(end))
            for trace_id, start, end in zip(ids_at_starts, starts, ends, strict=True)
        }
        return spans

    trace_spans = find_trace_spans(source_table)
    return (trace_spans,)


@app.cell
def _(mo, source_table, trace_spans):
    mo.md(
        f"""
        Read **{source_table.num_rows:,} locus rows** forming **{len(trace_spans):,}
        experimental single-cell traces**. Trace IDs are unique even across experiments.
        The next cell selects numeric trace IDs in ascending order.
        """
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert one Arrow IPC file per trace

        Loci are stably sorted by `g_pos` with null positions last. This reproduces the
        source's genomic order and avoids sorting by `frame`: whole-chromosome `frame`
        values are null, and regional frame numbers repeat across imaging cycles. Both
        `frame` and `g_pos` are checked to contain only finite integer-valued non-null
        numbers before conversion to Arrow `int64`.

        Output columns are `x`, `y`, `z` (non-null float64), `chr` (string), `coord`
        (nullable int64), `frame` (nullable int64), and `QC` (int64). Files are written
        atomically with `pyarrow.ipc.new_file`; selected existing outputs are replaced.
        """
    )
    return


@app.cell
def _(np, pa):
    import pyarrow.compute as pc
    import re

    def nullable_integer(array, name):
        """Validate decimal CSV values, then make a nullable int64 Arrow array."""
        array = array.combine_chunks() if hasattr(array, "combine_chunks") else array
        values = array.to_numpy(zero_copy_only=False)
        present = ~array.is_null().to_numpy(zero_copy_only=False)
        if not np.isfinite(values[present]).all():
            raise ValueError(f"Non-finite non-null values in {name}")
        if not (values[present] == np.floor(values[present])).all():
            raise ValueError(f"Non-integer values in {name}")
        return pc.cast(array, pa.int64(), safe=True)

    def convert_traces(table, spans, out_dir, max_structures):
        if max_structures is not None and (
            not isinstance(max_structures, int) or max_structures < 0
        ):
            raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

        selected_ids = sorted(spans)
        if max_structures is not None:
            selected_ids = selected_ids[:max_structures]

        records = []
        metadata_columns = ("exp", "position", "cell_type", "nuc_label", "phase", "region")
        for index, trace_id in enumerate(selected_ids, start=1):
            start, end = spans[trace_id]
            trace = table.slice(start, end - start).combine_chunks()
            metadata_values = {}
            for name in metadata_columns:
                unique = pc.unique(trace[name]).to_pylist()
                if len(unique) != 1 or unique[0] is None:
                    raise ValueError(f"trace {trace_id}: {name} is not one non-null value")
                metadata_values[name] = unique[0]

            match = re.fullmatch(r"Chr([A-Za-z0-9]+)_.+", metadata_values["region"])
            if match is None:
                raise ValueError(f"trace {trace_id}: cannot parse region {metadata_values['region']}")
            chromosome = "chr" + match.group(1)

            # Stable genomic ordering; blank g_pos rows remain at the end.
            positions = trace["g_pos"].chunk(0)
            position_values = positions.to_numpy(zero_copy_only=False)
            position_present = ~positions.is_null().to_numpy(zero_copy_only=False)
            if not np.isfinite(position_values[position_present]).all():
                raise ValueError(f"trace {trace_id}: non-finite genomic position")
            sortable_positions = np.where(position_present, position_values, np.inf)
            order = np.argsort(sortable_positions, kind="stable")
            trace = trace.take(pa.array(order, type=pa.int64())).combine_chunks()

            coord = nullable_integer(trace["g_pos"], "g_pos")
            frame = nullable_integer(trace["frame"], "frame")
            qc = trace["QC"].chunk(0)
            if qc.null_count or not set(pc.unique(qc).to_pylist()).issubset({0, 1}):
                raise ValueError(f"trace {trace_id}: QC must be non-null 0/1")

            arrays = []
            for name in ("x", "y", "z"):
                coordinate = trace[name].chunk(0)
                if coordinate.null_count or not np.isfinite(
                    coordinate.to_numpy(zero_copy_only=False)
                ).all():
                    raise ValueError(f"trace {trace_id}: invalid {name} coordinates")
                arrays.append(coordinate)

            schema_metadata = {
                "paper_doi": "10.1016/j.cell.2025.02.028",
                "dataset_doi": "10.6084/m9.figshare.27003022",
                "source": "mitofold1_data_code.zip!exp_data/mitofold_traces.csv.gz",
                "trace_id": str(trace_id),
                **{key: str(value) for key, value in metadata_values.items()},
                "coordinate_units": "nanometres",
                "genomic_position_units": "base pairs (source g_pos)",
                "genome_assembly": "not specified in source deposit",
                "row_order": "ascending coord, null coord last, stable source order for ties",
                "quality_filtering": "none; source QC column preserved",
            }
            schema = pa.schema(
                [
                    pa.field("x", pa.float64(), nullable=False),
                    pa.field("y", pa.float64(), nullable=False),
                    pa.field("z", pa.float64(), nullable=False),
                    pa.field("chr", pa.string(), nullable=False),
                    pa.field("coord", pa.int64()),
                    pa.field("frame", pa.int64()),
                    pa.field("QC", pa.int64(), nullable=False),
                ],
                metadata={key.encode(): value.encode() for key, value in schema_metadata.items()},
            )
            arrays.extend(
                [
                    pa.array([chromosome] * trace.num_rows, type=pa.string()),
                    coord,
                    frame,
                    qc,
                ]
            )
            output = pa.Table.from_arrays(arrays, schema=schema)
            destination = out_dir / f"trace_{trace_id:05d}.arrow"
            temporary = destination.with_suffix(".arrow.tmp")
            try:
                with pa.ipc.new_file(temporary, output.schema) as writer:
                    writer.write_table(output)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)

            records.append(
                {
                    "trace_id": trace_id,
                    "file": destination.name,
                    "region": metadata_values["region"],
                    "rows": output.num_rows,
                    "coord_nulls": coord.null_count,
                    "qc1_rows": int(pc.sum(qc).as_py()),
                }
            )
            if index % 5000 == 0 or index == len(selected_ids):
                print(f"Wrote {index:,}/{len(selected_ids):,} traces")
        return records

    return convert_traces, nullable_integer, pc


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, convert_traces, source_table, trace_spans):
    conversion_records = convert_traces(
        source_table, trace_spans, OUT_DIR, MAX_STRUCTURES
    )
    return (conversion_records,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read back and validate every selected output

        Check IPC readability, required names and types, row counts, trace metadata,
        chromosome labels, genomic ordering, QC values, null counts, and finite
        coordinates. The aggregate report shows rows per trace and coordinate ranges;
        sample loci are shown for the first trace in each library.
        """
    )
    return


@app.cell
def _(OUT_DIR, conversion_records, mo, np, pa, pc):
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
        "frame": pa.int64(),
        "QC": pa.int64(),
    }
    region_stats = {}
    sample_rows = []

    for record in conversion_records:
        path = OUT_DIR / record["file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count changed during IPC round trip")
        for name, expected_type in expected_types.items():
            if name not in table.column_names or table.schema.field(name).type != expected_type:
                raise TypeError(f"{path.name}: wrong schema for {name}")
        if table.schema.metadata[b"trace_id"] != str(record["trace_id"]).encode():
            raise ValueError(f"{path.name}: trace metadata mismatch")

        region = table.schema.metadata[b"region"].decode()
        if region != record["region"]:
            raise ValueError(f"{path.name}: region metadata mismatch")
        expected_chr = "chr" + region.split("_", 1)[0].removeprefix("Chr")
        if table["chr"].null_count or set(pc.unique(table["chr"]).to_pylist()) != {expected_chr}:
            raise ValueError(f"{path.name}: wrong chromosome labels")
        if table["coord"].null_count != record["coord_nulls"]:
            raise ValueError(f"{path.name}: coord null count mismatch")
        if table["QC"].null_count or not set(pc.unique(table["QC"]).to_pylist()).issubset({0, 1}):
            raise ValueError(f"{path.name}: invalid QC values")

        coord_array = table["coord"].combine_chunks()
        coords = coord_array.to_numpy(zero_copy_only=False)
        present = ~coord_array.is_null().to_numpy(zero_copy_only=False)
        if np.any(np.diff(coords[present]) < 0):
            raise ValueError(f"{path.name}: genomic positions are not ordered")
        present_indices = np.flatnonzero(present)
        if len(present_indices) and not np.array_equal(
            present_indices, np.arange(len(present_indices))
        ):
            raise ValueError(f"{path.name}: null genomic positions are not last")

        stats = region_stats.setdefault(
            region,
            {
                "structures": 0,
                "rows": 0,
                "min_rows": None,
                "max_rows": 0,
                "coord_nulls": 0,
                "qc1_rows": 0,
                **{
                    f"{axis}_{bound}": (np.inf if bound == "min" else -np.inf)
                    for axis in ("x", "y", "z")
                    for bound in ("min", "max")
                },
            },
        )
        stats["structures"] += 1
        stats["rows"] += table.num_rows
        stats["min_rows"] = (
            table.num_rows
            if stats["min_rows"] is None
            else min(stats["min_rows"], table.num_rows)
        )
        stats["max_rows"] = max(stats["max_rows"], table.num_rows)
        stats["coord_nulls"] += table["coord"].null_count
        stats["qc1_rows"] += int(pc.sum(table["QC"]).as_py())

        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {axis} coordinates")
            stats[f"{axis}_min"] = min(stats[f"{axis}_min"], float(values.min()))
            stats[f"{axis}_max"] = max(stats[f"{axis}_max"], float(values.max()))

        if region not in {row["region"] for row in sample_rows}:
            for row in table.slice(0, min(3, table.num_rows)).to_pylist():
                sample_rows.append(
                    {"file": path.name, "region": region, "trace_id": record["trace_id"], **row}
                )

    if not conversion_records:
        raise ValueError("MAX_STRUCTURES selected no structures; there is nothing to validate")

    validation_by_region = [
        {"region": region, **stats}
        for region, stats in sorted(region_stats.items())
    ]
    validation_totals = {
        "structures": sum(row["structures"] for row in validation_by_region),
        "rows": sum(row["rows"] for row in validation_by_region),
        "min_rows": min(row["min_rows"] for row in validation_by_region),
        "max_rows": max(row["max_rows"] for row in validation_by_region),
        "coord_nulls": sum(row["coord_nulls"] for row in validation_by_region),
        "qc1_rows": sum(row["qc1_rows"] for row in validation_by_region),
        **{
            f"{axis}_{bound}": (
                min(row[f"{axis}_min"] for row in validation_by_region)
                if bound == "min"
                else max(row[f"{axis}_max"] for row in validation_by_region)
            )
            for axis in ("x", "y", "z")
            for bound in ("min", "max")
        },
    }

    print(
        f"Validated {validation_totals['structures']:,} files, "
        f"{validation_totals['rows']:,} rows; rows/trace "
        f"{validation_totals['min_rows']}–{validation_totals['max_rows']}"
    )
    mo.vstack(
        [
            mo.md(
                f"""
                Validated **{validation_totals['structures']:,} Arrow files** with
                **{validation_totals['rows']:,} rows** ({validation_totals['min_rows']}–
                {validation_totals['max_rows']} rows/trace). There are
                **{validation_totals['coord_nulls']:,} null `coord` values** and
                **{validation_totals['qc1_rows']:,} QC=1 rows**. Coordinate ranges in nm:
                x **[{validation_totals['x_min']:.3f}, {validation_totals['x_max']:.3f}]**,
                y **[{validation_totals['y_min']:.3f}, {validation_totals['y_max']:.3f}]**,
                z **[{validation_totals['z_min']:.3f}, {validation_totals['z_max']:.3f}]**.
                """
            ),
            mo.ui.table(validation_by_region),
            mo.md("### Example loci (first three rows of one trace per library)"),
            mo.ui.table(sample_rows),
        ]
    )
    return sample_rows, validation_by_region, validation_totals


@app.cell
def _(MAX_STRUCTURES, mo, trace_spans, validation_totals):
    mo.md(
        f"""
        Conversion used `MAX_STRUCTURES={MAX_STRUCTURES!r}` and validated
        **{validation_totals['structures']:,} of {len(trace_spans):,}** available traces.
        Use the Arrow schema metadata to recover experimental annotations. `chr` and
        non-null `coord` are populated from `region` and `g_pos`; no genome assembly or
        QC filtering is inferred.
        """
    )
    return


if __name__ == "__main__":
    app.run()
