# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "pandas"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    return (mo,)


@app.cell
def _(mo):
    mo.md(
        r"""
        # Beckwith et al. (2025): experimental DNA traces to Arrow

        Convert the 154,756 experimentally measured DNA traces in
        [figshare 27613239](https://doi.org/10.6084/m9.figshare.27613239), accompanying
        **“Nanoscale 3D DNA tracing in non-denatured cells resolves the Cohesin-dependent
        loop architecture of the genome in situ”**
        ([paper DOI](https://doi.org/10.1038/s41467-025-61689-y)).
        Each Arrow IPC file is one single-cell DNA trace readable by uchimata.

        The source `x`, `y`, `z` values are global spot positions in **nm** and are copied
        unchanged. `chr` and hg38 genomic positions are available for every point. Because
        source `g_pos` values are usually fractional, each output keeps `g_pos` as float64
        and also supplies uchimata's int64 `coord`, rounded to the nearest base pair.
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

    # None converts all 154,756 traces. A positive integer is a total limit; trial
    # selections alternate between the two source tables so both are exercised.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    ARCHIVE_URL = "https://ndownloader.figshare.com/files/50221866"
    ARCHIVE_SIZE = 278_547_456
    ARCHIVE_MD5 = "1ecbb593a878c345fd6489b0435f7449"
    ARCHIVE_PATH = DATA_DIR / "looptrace_experimental_data.zip"

    mo.md(
        f"""
        ## Download the coordinate archive

        Only `looptrace_experimental_data.zip` is needed: **{ARCHIVE_SIZE:,} bytes**
        (265.7 MiB). It contains the two gzip-compressed coordinate tables and a README.
        `Source_data.zip` is not downloaded because it contains derived figure tables
        (distances, contacts, scaling measurements, and statistics), not coordinates.

        The downloader uses an atomic temporary file and verifies both size and MD5.
        A complete, verified archive already in `{DATA_DIR.name}/` is reused.
        """
    )
    return ARCHIVE_MD5, ARCHIVE_PATH, ARCHIVE_SIZE, ARCHIVE_URL


@app.cell
def _():
    import hashlib
    import os
    from urllib.request import Request, urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def download_archive(url, destination, expected_size, expected_md5):
        if destination.exists():
            actual_size = destination.stat().st_size
            actual_md5 = file_md5(destination)
            if actual_size != expected_size or actual_md5 != expected_md5:
                raise ValueError(
                    f"Cached {destination} failed verification: {actual_size} bytes, "
                    f"MD5 {actual_md5}. Delete it and run this cell again."
                )
            return {"file": destination.name, "bytes": actual_size, "status": "cached"}

        request = Request(url, headers={"User-Agent": "beckwith-2025-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        digest = hashlib.md5()
        actual_size = 0
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
                while chunk := response.read(8 * 1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
                    actual_size += len(chunk)
            actual_md5 = digest.hexdigest()
            if actual_size != expected_size or actual_md5 != expected_md5:
                raise ValueError(
                    f"Downloaded {destination.name} failed verification: {actual_size} "
                    f"bytes, MD5 {actual_md5}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {"file": destination.name, "bytes": actual_size, "status": "downloaded"}

    return download_archive, file_md5


@app.cell
def _(ARCHIVE_MD5, ARCHIVE_PATH, ARCHIVE_SIZE, ARCHIVE_URL, download_archive):
    download_status = download_archive(
        ARCHIVE_URL, ARCHIVE_PATH, ARCHIVE_SIZE, ARCHIVE_MD5
    )
    download_status
    return (download_status,)


@app.cell
def _(ARCHIVE_PATH, mo):
    from zipfile import ZipFile

    with ZipFile(ARCHIVE_PATH) as archive:
        archive_members = [
            {
                "member": info.filename,
                "uncompressed_bytes": info.file_size,
                "bytes_in_zip": info.compress_size,
            }
            for info in archive.infolist()
        ]
        archive_readme = archive.read("README.txt").decode("utf-8")

    mo.vstack(
        [
            mo.md("### Archive contents and the deposit README"),
            mo.ui.table(archive_members),
            mo.md(f"```text\n{archive_readme}```"),
        ]
    )
    return archive_members, archive_readme


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse CSVs and reconstruct individual traces

        The CSVs are streamed directly from the ZIP through gzip; the large CSVs are never
        extracted to disk. Only coordinate, locus, and provenance columns are retained.

        The unnamed first CSV column is a stable original row number. Rows are sorted by
        this number, called `source_row`, before traces are reconstructed:

        * **Comparison table:** its `trace_id` directly identifies each of 36,277 traces.
        * **Combined table:** it has no `trace_id`. Every `frame_name == "Dp001"` starts a
          new trace; the following rows up to the next `Dp001` belong to that trace. This
          recovers 118,479 traces with contiguous source rows.

        The loader checks row counts, trace counts, non-null/finite values, unique source
        rows, and contiguous rows within every trace. Source row order is retained within
        each model. Traces have 10–30 loci, and different regions/experiments have different
        locus sets and genomic spacings; no global resolution is assumed.
        """
    )
    return


@app.cell
def _():
    import gzip

    import numpy as np
    import pandas as pd
    import pyarrow as pa

    SOURCE_SPECS = (
        {
            "key": "comparison",
            "member": "looptrace_RPE1_denaturing_nondenaturing_FISH_comparison.csv.gz",
            "expected_rows": 902_469,
            "expected_traces": 36_277,
        },
        {
            "key": "combined",
            "member": "looptrace_RPE1_HKWT_dRAD21_dCTCF_dWAPL_experimental_data_combined.csv.gz",
            "expected_rows": 3_007_772,
            "expected_traces": 118_479,
        },
    )
    CATEGORICAL_COLUMNS = (
        "cell_type",
        "exp",
        "position",
        "region_name",
        "chr",
        "frame_name",
    )
    TRACE_METADATA_COLUMNS = ("cell_type", "exp", "position", "region_name", "chr")

    def load_source(archive_path, spec):
        from zipfile import ZipFile

        value_columns = ["g_pos", "x", "y", "z"]
        columns = ["Unnamed: 0", *CATEGORICAL_COLUMNS, *value_columns]
        if spec["key"] == "comparison":
            columns.append("trace_id")
        dtypes = {column: "category" for column in CATEGORICAL_COLUMNS}
        dtypes["Unnamed: 0"] = "int64"
        if spec["key"] == "comparison":
            dtypes["trace_id"] = "string"

        with ZipFile(archive_path) as archive:
            with archive.open(spec["member"]) as compressed:
                with gzip.open(compressed, mode="rb") as csv_stream:
                    frame = pd.read_csv(
                        csv_stream,
                        usecols=columns,
                        dtype=dtypes,
                    )

        frame = frame.rename(columns={"Unnamed: 0": "source_row"})
        frame = frame.sort_values("source_row", kind="mergesort").reset_index(drop=True)
        if len(frame) != spec["expected_rows"]:
            raise ValueError(
                f"{spec['key']}: found {len(frame):,} rows, "
                f"expected {spec['expected_rows']:,}"
            )
        null_counts = frame.isna().sum()
        if int(null_counts.sum()):
            raise ValueError(f"{spec['key']}: null values: {null_counts.to_dict()}")
        if not frame["source_row"].is_unique:
            raise ValueError(f"{spec['key']}: source_row values are not unique")
        for column in value_columns:
            if not np.isfinite(frame[column].to_numpy()).all():
                raise ValueError(f"{spec['key']}: non-finite values in {column}")

        if spec["key"] == "comparison":
            groups = frame.groupby(
                "trace_id", sort=False, observed=True, dropna=False
            ).indices
            traces = [
                {
                    "name": f"comparison_trace-{trace_id}",
                    "source_id": str(trace_id),
                    "row_indices": row_indices,
                }
                for trace_id, row_indices in groups.items()
            ]
        else:
            starts = np.flatnonzero(frame["frame_name"].eq("Dp001").to_numpy())
            if len(starts) == 0 or starts[0] != 0:
                raise ValueError("Combined table does not begin every trace with Dp001")
            ends = np.append(starts[1:], len(frame))
            traces = []
            for start, end in zip(starts, ends, strict=True):
                row_indices = np.arange(start, end, dtype=np.int64)
                source_id = f"{int(frame['source_row'].iloc[start]):07d}"
                traces.append(
                    {
                        "name": f"combined_trace-{source_id}",
                        "source_id": source_id,
                        "row_indices": row_indices,
                    }
                )

        if len(traces) != spec["expected_traces"]:
            raise ValueError(
                f"{spec['key']}: found {len(traces):,} traces, "
                f"expected {spec['expected_traces']:,}"
            )
        if sum(len(trace["row_indices"]) for trace in traces) != len(frame):
            raise ValueError(f"{spec['key']}: traces do not cover every source row once")

        source_rows = frame["source_row"].to_numpy()
        for trace in traces:
            indices = trace["row_indices"]
            if frame["frame_name"].iloc[indices[0]] != "Dp001":
                raise ValueError(f"{trace['name']}: first locus is not Dp001")
            if len(indices) > 1 and not np.all(np.diff(source_rows[indices]) == 1):
                raise ValueError(f"{trace['name']}: source rows are not contiguous")

        return {**spec, "frame": frame, "traces": traces}

    return (
        CATEGORICAL_COLUMNS,
        SOURCE_SPECS,
        TRACE_METADATA_COLUMNS,
        load_source,
        np,
        pa,
        pd,
    )


@app.cell
def _(ARCHIVE_PATH, SOURCE_SPECS, load_source, pd):
    sources = {spec["key"]: load_source(ARCHIVE_PATH, spec) for spec in SOURCE_SPECS}
    source_summary = [
        {
            "table": key,
            "rows": len(source["frame"]),
            "traces": len(source["traces"]),
            "beads_per_trace": str(
                pd.Series(
                    [len(trace["row_indices"]) for trace in source["traces"]]
                )
                .value_counts()
                .sort_index()
                .to_dict()
            ),
        }
        for key, source in sources.items()
    ]
    source_summary
    return source_summary, sources


@app.cell
def _(mo, source_summary):
    total_traces = sum(row["traces"] for row in source_summary)
    total_beads = sum(row["rows"] for row in source_summary)
    mo.vstack(
        [
            mo.md(
                f"Reconstructed **{total_traces:,} traces** containing "
                f"**{total_beads:,} loci**. The dictionary values below are trace counts "
                "for each beads-per-trace length."
            ),
            mo.ui.table(source_summary),
        ]
    )
    return total_beads, total_traces


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Select traces and write Arrow IPC files

        `MAX_STRUCTURES = None` selects everything. For a trial, a positive integer limits
        the **total** number written; selection alternates between comparison and combined
        tables so even a very small run tests both reconstruction methods.

        Comparison filenames use the published trace ID. Combined filenames use the first
        original source-row number, which is stable and unique. Each trace is checked for
        consistent cell/FOV/region/chromosome metadata, unique locus names, and ascending
        genomic positions. Cell type, experiment, imaging field, region, locus names, source
        provenance, genome assembly, units, and rounding rule are stored as Arrow schema
        metadata. Files are replaced atomically after successful writes.
        """
    )
    return


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, TRACE_METADATA_COLUMNS, np, pa, sources):
    def select_traces(sources, maximum):
        if maximum is not None and (type(maximum) is not int or maximum <= 0):
            raise ValueError("MAX_STRUCTURES must be None or a positive integer")
        if maximum is None:
            return [
                (key, trace)
                for key, source in sources.items()
                for trace in source["traces"]
            ]

        selected = []
        rank = 0
        while len(selected) < maximum:
            added = False
            for key, source in sources.items():
                if rank < len(source["traces"]):
                    selected.append((key, source["traces"][rank]))
                    added = True
                    if len(selected) == maximum:
                        break
            if not added:
                break
            rank += 1
        return selected

    def convert_trace(source, trace, out_dir):
        frame = source["frame"].iloc[trace["row_indices"]]
        metadata = {}
        for column in TRACE_METADATA_COLUMNS:
            values = frame[column]
            if values.nunique(dropna=False) != 1:
                raise ValueError(f"{trace['name']}: inconsistent {column}")
            metadata[column] = str(values.iloc[0])
        if not frame["frame_name"].is_unique:
            raise ValueError(f"{trace['name']}: duplicate frame_name within trace")

        g_pos = frame["g_pos"].to_numpy(dtype=np.float64)
        if len(g_pos) > 1 and not np.all(np.diff(g_pos) > 0):
            raise ValueError(f"{trace['name']}: genomic positions are not ascending")
        coord = np.rint(g_pos).astype(np.int64)
        locus_names = [str(value) for value in frame["frame_name"]]

        schema_metadata = {
            b"paper_doi": b"10.1038/s41467-025-61689-y",
            b"dataset_doi": b"10.6084/m9.figshare.27613239.v2",
            b"source_archive": b"looptrace_experimental_data.zip",
            b"source_member": source["member"].encode(),
            b"source_table": source["key"].encode(),
            b"source_trace_id": trace["source_id"].encode(),
            b"source_first_row": str(int(frame["source_row"].iloc[0])).encode(),
            b"source_last_row": str(int(frame["source_row"].iloc[-1])).encode(),
            b"cell_type": metadata["cell_type"].encode(),
            b"experiment": metadata["exp"].encode(),
            b"image_position": metadata["position"].encode(),
            b"region_name": metadata["region_name"].encode(),
            b"genome_assembly": b"hg38",
            b"coordinate_units": b"nm",
            b"locus_names": ",".join(locus_names).encode(),
            b"coord_rule": b"numpy.rint(g_pos): nearest integer bp, ties to even",
            b"g_pos_description": b"original fractional hg38 genomic position in bp",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("g_pos", pa.float64(), nullable=False),
            ],
            metadata=schema_metadata,
        )
        arrays = [
            pa.array(frame[column].to_numpy(dtype=np.float64), type=pa.float64())
            for column in ("x", "y", "z")
        ]
        arrays.extend(
            [
                pa.array([metadata["chr"]] * len(frame), type=pa.string()),
                pa.array(coord, type=pa.int64()),
                pa.array(g_pos, type=pa.float64()),
            ]
        )
        table = pa.Table.from_arrays(arrays, schema=schema)

        destination = out_dir / f"{trace['name']}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": destination.name,
            "source": source["key"],
            "source_trace_id": trace["source_id"],
            "cell_type": metadata["cell_type"],
            "region": metadata["region_name"],
            "rows": table.num_rows,
        }

    selected_traces = select_traces(sources, MAX_STRUCTURES)
    output_names = [trace["name"] for _, trace in selected_traces]
    if len(output_names) != len(set(output_names)):
        raise ValueError("Output filenames are not unique")

    conversion_records = []
    for index, (key, trace) in enumerate(selected_traces, start=1):
        conversion_records.append(convert_trace(sources[key], trace, OUT_DIR))
        if index % 10_000 == 0:
            print(f"Converted {index:,} / {len(selected_traces):,} traces")

    {
        "selected": len(selected_traces),
        "converted": len(conversion_records),
        "beads": sum(record["rows"] for record in conversion_records),
        "first_files": [record["file"] for record in conversion_records[:4]],
    }
    return conversion_records, convert_trace, select_traces, selected_traces


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, conversion_records, mo, total_traces):
    mo.vstack(
        [
            mo.md(
                f"Wrote **{len(conversion_records):,} of {total_traces:,}** traces "
                f"(MAX_STRUCTURES={MAX_STRUCTURES!r}), containing "
                f"**{sum(record['rows'] for record in conversion_records):,} beads**. "
                f"`{OUT_DIR.name}/` currently contains "
                f"**{len(list(OUT_DIR.glob('*.arrow'))):,}** Arrow files."
            ),
            mo.ui.table(conversion_records[:20]),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow files

        Read back every selected output and check the exact column order and types, row
        counts, non-null genomic fields, finite coordinates, and `coord == rint(g_pos)`.
        Aggregate row counts and coordinate ranges are calculated from the files themselves,
        not inferred from the CSV. The per-file table below shows one sample from each
        source; validation covers every file selected above.
        """
    )
    return


@app.cell
def _(OUT_DIR, conversion_records, np, pa):
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
        "g_pos": pa.float64(),
    }
    per_source = {}
    length_counts = {}
    coordinate_ranges = {
        column: [float("inf"), float("-inf")] for column in ("x", "y", "z")
    }
    chromosomes = set()
    samples = {}
    example_rows = []

    for record in conversion_records:
        path = OUT_DIR / record["file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} has the wrong type")
            if table[column].null_count:
                raise ValueError(f"{path.name}: null values in {column}")
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count changed during IPC round trip")

        g_pos = table["g_pos"].to_numpy(zero_copy_only=False)
        expected_coord = np.rint(g_pos).astype(np.int64)
        if not np.array_equal(table["coord"].to_numpy(zero_copy_only=False), expected_coord):
            raise ValueError(f"{path.name}: coord does not match rounded g_pos")

        chromosomes.update(table["chr"].to_pylist())
        sample = {"file": path.name, "rows": table.num_rows}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} coordinates")
            minimum = float(values.min())
            maximum = float(values.max())
            coordinate_ranges[column][0] = min(coordinate_ranges[column][0], minimum)
            coordinate_ranges[column][1] = max(coordinate_ranges[column][1], maximum)
            sample[f"{column}_range"] = [minimum, maximum]

        source_stats = per_source.setdefault(record["source"], {"files": 0, "beads": 0})
        source_stats["files"] += 1
        source_stats["beads"] += table.num_rows
        length_counts[table.num_rows] = length_counts.get(table.num_rows, 0) + 1
        if record["source"] not in samples:
            samples[record["source"]] = sample
            if not example_rows:
                example_rows = table.slice(0, 5).to_pylist()

    validation_summary = {
        "files_validated": len(conversion_records),
        "beads_validated": sum(stats["beads"] for stats in per_source.values()),
        "per_source": per_source,
        "beads_per_trace_counts": dict(sorted(length_counts.items())),
        "coordinate_ranges_nm": coordinate_ranges,
        "chromosomes": sorted(chromosomes),
    }
    validation_summary
    return (
        chromosomes,
        coordinate_ranges,
        example_rows,
        expected_types,
        length_counts,
        per_source,
        samples,
        validation_summary,
    )


@app.cell
def _(example_rows, mo, samples, validation_summary):
    mo.vstack(
        [
            mo.md(
                f"Validated **{validation_summary['files_validated']:,} files** and "
                f"**{validation_summary['beads_validated']:,} beads**. All outputs have "
                "x/y/z, chr, coord, and the lossless source g_pos column."
            ),
            mo.md("### Aggregate coordinate ranges (nm)"),
            mo.ui.table(
                [
                    {"axis": axis, "minimum": limits[0], "maximum": limits[1]}
                    for axis, limits in validation_summary["coordinate_ranges_nm"].items()
                ]
            ),
            mo.md("### One validated file from each source table"),
            mo.ui.table(list(samples.values())),
            mo.md("### First five beads of the first validated file"),
            mo.ui.table(example_rows),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
