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

    mo.md(
        """
        # Le et al. (2026): ORCA chromatin spots to Arrow

        Convert FOF-CT traces from [Zenodo 21014658](https://doi.org/10.5281/zenodo.21014658),
        accompanying **“Single-cell 3D genome imaging shows super-enhancer hubs are rare,
        nonspecific, and neither necessary nor sufficient for transcriptional bursting”**
        ([paper DOI](https://doi.org/10.1016/j.xgen.2026.101331)). These are measurements
        in mouse embryonic stem cells using Optical Reconstruction of Chromatin Architecture
        (ORCA). Coordinates are copied unchanged, in microns, and genomic positions use mm10.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # None converts the complete deposit (42,242 traces); use e.g. 6 for a quick test.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    DEPOSIT_FILES = {
        "Readme.txt": {
            "url": "https://zenodo.org/api/records/21014658/files/Readme.txt/content",
            "size": 1_341,
            "md5": "5c41d0bbcc8edc10725723b49c5b0f43",
        },
        "FOF-CT_spot_tables.zip": {
            "url": "https://zenodo.org/api/records/21014658/files/FOF-CT_spot_tables.zip/content",
            "size": 371_438_751,
            "md5": "143c78eb4a8fb3c855049328f0cff193",
        },
    }
    # Keep an explicit, stable order when MAX_STRUCTURES is used for a trial run.
    SOURCE_MEMBERS = (
        ("WT-E14", "FOF-CT_spot_tables/WT-E14_FOF-CT_core.csv"),
        ("perturb", "FOF-CT_spot_tables/perturb_FOF-CT_core.csv"),
        ("rnadna", "FOF-CT_spot_tables/rnadna_FOF-CT_core.csv"),
    )
    return (
        DATA_DIR,
        DEPOSIT_FILES,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_MEMBERS,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download and check the coordinate archive

        The 371,438,751-byte (354.2 MiB) ZIP contains three core coordinate tables plus
        matching cell and quality tables. Only the core CSV members are read, directly from
        the ZIP; the large archive is not extracted. The tiny deposit README is also retained.
        Existing files are reused only after their size and published MD5 checksum match.
        """
    )
    return


@app.cell
def _(MAX_DOWNLOAD_BYTES):
    import hashlib
    import shutil
    import time
    import urllib.request

    def download_file(destination, spec):
        if spec["size"] > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing to download {destination.name}: larger than 5 GiB")

        def check_file(path):
            if path.stat().st_size != spec["size"]:
                return False
            digest = hashlib.md5()
            with path.open("rb") as stream:
                while chunk := stream.read(1024**2):
                    digest.update(chunk)
            return digest.hexdigest() == spec["md5"]

        if destination.exists():
            if check_file(destination):
                return {"file": destination.name, "bytes": spec["size"], "status": "cached"}
            raise ValueError(
                f"Cached {destination} has the wrong size or checksum. "
                "Delete it and run this cell again."
            )

        partial = destination.with_suffix(destination.suffix + ".part")
        for attempt in range(1, 4):
            try:
                request = urllib.request.Request(
                    spec["url"], headers={"User-Agent": "le-2026-orca-arrow/1.0"}
                )
                with urllib.request.urlopen(request, timeout=120) as response:
                    with partial.open("wb") as output:
                        shutil.copyfileobj(response, output, length=1024**2)
                if not check_file(partial):
                    raise IOError(f"Size or checksum mismatch after downloading {destination.name}")
                partial.replace(destination)
                return {
                    "file": destination.name,
                    "bytes": spec["size"],
                    "status": "downloaded",
                }
            except Exception:
                partial.unlink(missing_ok=True)
                if attempt == 3:
                    raise
                print(f"Download attempt {attempt} failed for {destination.name}; retrying")
                time.sleep(attempt)
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(DATA_DIR, DEPOSIT_FILES, download_file):
    downloads = [
        download_file(DATA_DIR / filename, spec) for filename, spec in DEPOSIT_FILES.items()
    ]
    downloads
    return (downloads,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Read FOF-CT v1.0 and stream one structure per trace

        FOF-CT places its schema in `##columns=(...)`, not a normal CSV header. The reader
        validates that schema, the mm10 assembly, and micron units before parsing rows.

        A structure is a contiguous run with the same `Trace_ID`, `Cell_ID`, and `Allele_ID`.
        The experiment prefix makes output names globally unique. Each Arrow file retains the
        required `x`, `y`, `z`, `chr`, and `coord` columns plus `chrom_end`, `trace_id`,
        `cell_id`, `allele_id`, and `spot_id`. No spot is synthesized or quality-filtered.

        **Caveat:** these traces often contain spots at multiple separately targeted,
        non-contiguous loci, rather than a continuous polymer at fixed 15 kb spacing. Source
        order and duplicate coordinates are preserved; the outputs should not be interpreted
        as continuous 15 kb-resolution chromosome chains. With `MAX_STRUCTURES = None`, every
        archive row is visited. A limited run does not remove outputs from earlier runs.
        """
    )
    return


@app.cell
def _():
    import csv
    import io
    import zipfile

    import numpy as np
    import pyarrow as pa

    REQUIRED_COLUMNS = (
        "Spot_ID",
        "Trace_ID",
        "X",
        "Y",
        "Z",
        "Chrom",
        "Chrom_Start",
        "Chrom_End",
        "Cell_ID",
        "Allele_ID",
    )

    def read_header(stream):
        metadata = {}
        line_count = 0
        while True:
            line = stream.readline()
            line_count += 1
            if not line:
                raise ValueError("FOF-CT data ended before ##columns")
            if line.startswith("##columns=(") and line.rstrip().endswith(")"):
                columns = tuple(line.strip()[len("##columns=(") : -1].split(","))
                return metadata, columns, line_count
            if line.startswith("##") and "=" in line:
                key, value = line[2:].strip().split("=", 1)
                metadata[key] = value
            elif not line.startswith("#"):
                raise ValueError(f"Data row before FOF-CT ##columns: {line[:100]!r}")

    def iter_traces(archive, member_name):
        """Yield ((trace, cell, allele), raw_csv_rows, columns) without loading a whole CSV."""
        with archive.open(member_name) as raw:
            with io.TextIOWrapper(raw, encoding="utf-8", newline="") as stream:
                metadata, columns, header_lines = read_header(stream)
                expected = {
                    "FOF-CT_version": "v1.0",
                    "Table_namespace": "4dn_FOF-CT_core",
                    "genome_assembly": "mm10",
                    "XYZ_unit": "micron",
                }
                for key, value in expected.items():
                    if metadata.get(key) != value:
                        raise ValueError(f"{member_name}: expected {key}={value}, got {metadata.get(key)!r}")
                if any(column not in columns for column in REQUIRED_COLUMNS):
                    raise ValueError(f"{member_name}: missing required FOF-CT columns: {columns}")
                index = {column: columns.index(column) for column in REQUIRED_COLUMNS}

                reader = csv.reader(stream)
                current_key = None
                rows = []
                seen_keys = set()
                for source_line, row in enumerate(reader, start=header_lines + 1):
                    if len(row) != len(columns):
                        raise ValueError(
                            f"{member_name}:{source_line}: {len(row)} fields, expected {len(columns)}"
                        )
                    try:
                        key = tuple(
                            int(row[index[column]])
                            for column in ("Trace_ID", "Cell_ID", "Allele_ID")
                        )
                    except ValueError as error:
                        raise ValueError(f"{member_name}:{source_line}: invalid structure ID") from error
                    if key != current_key:
                        if key in seen_keys:
                            raise ValueError(f"{member_name}: non-contiguous structure key {key}")
                        seen_keys.add(key)
                        if current_key is not None:
                            yield current_key, rows, columns
                        current_key = key
                        rows = []
                    rows.append(row)
                if current_key is not None:
                    yield current_key, rows, columns

    def write_trace(out_dir, archive_name, member_name, experiment, key, rows, columns):
        index = {column: columns.index(column) for column in REQUIRED_COLUMNS}
        trace_id, cell_id, allele_id = key
        name = f"{experiment}_trace-{trace_id}_cell-{cell_id}_allele-{allele_id}"
        n_rows = len(rows)
        try:
            xyz = {
                axis: np.asarray([float(row[index[source]]) for row in rows], dtype=np.float64)
                for axis, source in (("x", "X"), ("y", "Y"), ("z", "Z"))
            }
            chrom_end = np.asarray(
                [int(row[index["Chrom_End"]]) for row in rows], dtype=np.int64
            )
            coord = np.asarray(
                [int(row[index["Chrom_Start"]]) for row in rows], dtype=np.int64
            )
            spot_id = np.asarray(
                [int(row[index["Spot_ID"]]) for row in rows], dtype=np.int64
            )
        except ValueError as error:
            raise ValueError(f"{member_name}: invalid value in {name}") from error
        for axis, values in xyz.items():
            if values.shape != (n_rows,) or not np.isfinite(values).all():
                raise ValueError(f"{name}: missing or non-finite {axis} coordinates")
        if np.any(coord < 0) or np.any(chrom_end < coord):
            raise ValueError(f"{name}: invalid genomic interval")

        metadata = {
            b"paper_doi": b"10.1016/j.xgen.2026.101331",
            b"dataset_doi": b"10.5281/zenodo.21014658",
            b"source_archive": archive_name.encode(),
            b"source_member": member_name.encode(),
            b"experiment": experiment.encode(),
            b"assembly": b"mm10",
            b"coordinate_units": b"micron",
            b"structure_definition": b"source Trace_ID + Cell_ID + Allele_ID",
            b"trace_id": str(trace_id).encode(),
            b"cell_id": str(cell_id).encode(),
            b"allele_id": str(allele_id).encode(),
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("chrom_end", pa.int64(), nullable=False),
                pa.field("trace_id", pa.int64(), nullable=False),
                pa.field("cell_id", pa.int64(), nullable=False),
                pa.field("allele_id", pa.int64(), nullable=False),
                pa.field("spot_id", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz["x"], type=pa.float64()),
                pa.array(xyz["y"], type=pa.float64()),
                pa.array(xyz["z"], type=pa.float64()),
                pa.array([row[index["Chrom"]] for row in rows], type=pa.string()),
                pa.array(coord, type=pa.int64()),
                pa.array(chrom_end, type=pa.int64()),
                pa.array(np.full(n_rows, trace_id, dtype=np.int64), type=pa.int64()),
                pa.array(np.full(n_rows, cell_id, dtype=np.int64), type=pa.int64()),
                pa.array(np.full(n_rows, allele_id, dtype=np.int64), type=pa.int64()),
                pa.array(spot_id, type=pa.int64()),
            ],
            schema=schema,
        )
        destination = out_dir / f"{name}.arrow"
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        try:
            with pa.ipc.new_file(temporary, schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "structure": name,
            "experiment": experiment,
            "source": member_name,
            "path": destination,
            "rows": n_rows,
            "x_range": (float(xyz["x"].min()), float(xyz["x"].max())),
            "y_range": (float(xyz["y"].min()), float(xyz["y"].max())),
            "z_range": (float(xyz["z"].min()), float(xyz["z"].max())),
        }

    return iter_traces, np, pa, write_trace, zipfile


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, OUT_DIR, SOURCE_MEMBERS, iter_traces, write_trace, zipfile):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    archive_path = DATA_DIR / "FOF-CT_spot_tables.zip"
    conversions = []
    output_names = set()
    with zipfile.ZipFile(archive_path) as archive:
        for _experiment, _member_name in SOURCE_MEMBERS:
            if MAX_STRUCTURES is not None and len(conversions) >= MAX_STRUCTURES:
                break
            _source_start = len(conversions)
            for _key, _raw_rows, _columns in iter_traces(archive, _member_name):
                if MAX_STRUCTURES is not None and len(conversions) >= MAX_STRUCTURES:
                    break
                _record = write_trace(
                    OUT_DIR,
                    archive_path.name,
                    _member_name,
                    _experiment,
                    _key,
                    _raw_rows,
                    _columns,
                )
                if _record["structure"] in output_names:
                    raise ValueError(f"Output name collision: {_record['structure']}")
                output_names.add(_record["structure"])
                conversions.append(_record)
                if len(conversions) % 2_500 == 0:
                    print(f"Converted {len(conversions):,} structures")
            print(
                f"{_experiment}: {len(conversions) - _source_start:,} structures, "
                f"{sum(_row['rows'] for _row in conversions[_source_start:]):,} spots"
            )

    print(
        f"Wrote {len(conversions):,} Arrow files with "
        f"{sum(row['rows'] for row in conversions):,} spots (MAX_STRUCTURES={MAX_STRUCTURES!r})"
    )
    return (conversions,)


@app.cell
def _(MAX_STRUCTURES, conversions, mo):
    from collections import Counter

    counts = Counter(_record["experiment"] for _record in conversions)
    spot_counts = Counter()
    for _record in conversions:
        spot_counts[_record["experiment"]] += _record["rows"]
    conversion_summary = [
        {
            "experiment": _experiment,
            "structures": counts[_experiment],
            "spots": spot_counts[_experiment],
        }
        for _experiment in sorted(counts)
    ]
    examples = conversions if len(conversions) <= 10 else conversions[:5] + conversions[-5:]
    mo.vstack(
        [
            mo.md(
                f"### Wrote {len(conversions):,} Arrow files\n"
                f"`MAX_STRUCTURES={MAX_STRUCTURES!r}`. Examples of output records:"
            ),
            mo.ui.table(conversion_summary),
            mo.ui.table(
                [
                    {
                        "file": _record["path"].name,
                        "rows": _record["rows"],
                        "x_range": _record["x_range"],
                        "y_range": _record["y_range"],
                        "z_range": _record["z_range"],
                    }
                    for _record in examples
                ]
            ),
        ]
    )
    return conversion_summary, examples


@app.cell
def _(mo):
    mo.md(
        """
        ## Read the results back

        Reopen every selected file, verify required Arrow types and row counts, reject
        non-finite coordinates, and aggregate the published coordinate ranges. Also check
        that the source identifiers are constant within each structure. The preview below
        shows actual rows from the first selected output.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    from collections import defaultdict
    import math

    required_types = {"x": pa.float64(), "y": pa.float64(), "z": pa.float64(),
                      "chr": pa.string(), "coord": pa.int64()}
    summary = defaultdict(lambda: {
        "structures": 0,
        "spots": 0,
        "x_min": math.inf,
        "x_max": -math.inf,
        "y_min": math.inf,
        "y_max": -math.inf,
        "z_min": math.inf,
        "z_max": -math.inf,
    })
    preview_rows = []
    preview_name = None
    for file_index, _record in enumerate(conversions):
        path = _record["path"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.num_rows != _record["rows"]:
            raise ValueError(f"{path.name}: row count changed")
        for column, expected_type in required_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} must be {expected_type}")
        if any(column.null_count for column in table.columns):
            raise ValueError(f"{path.name}: unexpected null values")
        expected_ids = (
            int(table["trace_id"][0]),
            int(table["cell_id"][0]),
            int(table["allele_id"][0]),
        )
        for column, value in zip(("trace_id", "cell_id", "allele_id"), expected_ids):
            if not np.all(table[column].to_numpy(zero_copy_only=False) == value):
                raise ValueError(f"{path.name}: inconsistent {column}")

        result = summary[_record["experiment"]]
        result["structures"] += 1
        result["spots"] += table.num_rows
        ranges = {}
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {axis}")
            low, high = float(values.min()), float(values.max())
            if not np.isclose([low, high], _record[f"{axis}_range"]).all():
                raise ValueError(f"{path.name}: {axis} range changed on readback")
            ranges[axis] = (low, high)
            result[f"{axis}_min"] = min(result[f"{axis}_min"], low)
            result[f"{axis}_max"] = max(result[f"{axis}_max"], high)
        if file_index == 0:
            preview_name = path.name
            preview_rows = table.slice(0, 5).to_pylist()
        if (file_index + 1) % 5_000 == 0:
            print(f"Validated {file_index + 1:,} Arrow files")

    validation_summary = [
        dict(experiment=_experiment, **summary[_experiment]) for _experiment in sorted(summary)
    ]
    print(validation_summary)
    return preview_name, preview_rows, validation_summary


@app.cell
def _(conversion_summary, conversions, mo, preview_name, preview_rows, validation_summary):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(conversions):,}** Arrow files containing "
                f"**{sum(_row['spots'] for _row in validation_summary):,}** spots."
            ),
            mo.ui.table(validation_summary),
            mo.md(f"First five rows of `{preview_name}`:" if preview_name else "No structures selected."),
            mo.ui.table(preview_rows),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
