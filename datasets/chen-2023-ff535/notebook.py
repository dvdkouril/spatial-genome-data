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
        # Chen et al. (2023): ORCA chromatin traces to Arrow

        Convert the SOX9-locus traces in
        [4DN experiment set 4DNESWPT973M](https://data.4dnucleome.org/experiment-set-replicates/4DNESWPT973M)
        from **“Structural elements promote architectural stripe formation and facilitate
        ultra-long-range gene regulation at a human disease locus”**
        ([DOI: 10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009)).
        Each Arrow IPC file represents one chromatin trace and can be opened by uchimata.

        The source is 4DN's FOF-CT v0.1 DNA-spot/trace core table for H9 embryonic
        stem-cell-derived cranial neural crest cells. Its X/Y/Z values are in **nm**;
        genomic positions use **GRCh38**. Coordinates are copied without rescaling.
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

    # Use a small positive integer for a trial run; None converts all 1,757 traces.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    SOURCE_URL = (
        "https://4dn-open-data-public.s3.amazonaws.com/fourfront-webprod/"
        "wfoutput/d7c49c25-8a48-4c65-bdda-f63df73042a9/4DNFIQBBDIA6.csv"
    )
    SOURCE_NAME = "4DNFIQBBDIA6.csv"
    SOURCE_SIZE = 7_924_883
    SOURCE_MD5 = "08a2926a11ec571ff2981144421c3df1"

    mo.md(
        f"""
        ## Download the core table

        Download only `{SOURCE_NAME}` ({SOURCE_SIZE:,} bytes, about 7.6 MiB) into
        `{DATA_DIR.name}/`. This public 4DN S3 URL serves the released file without a
        login. Existing files are reused after checking their size and MD5 checksum.
        The optional spot-quality table and reference BED/FASTA are not needed for the
        coordinates or genomic positions.
        """
    )
    return SOURCE_MD5, SOURCE_NAME, SOURCE_SIZE, SOURCE_URL


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def check_source(path, expected_size, expected_md5):
        actual_size = path.stat().st_size
        if actual_size != expected_size:
            raise ValueError(
                f"{path} has {actual_size:,} bytes; expected {expected_size:,}. "
                "Delete the incomplete or changed file and run this cell again."
            )
        actual_md5 = file_md5(path)
        if actual_md5 != expected_md5:
            raise ValueError(
                f"{path} has MD5 {actual_md5}; expected {expected_md5}. "
                "Delete the incomplete or changed file and run this cell again."
            )

    def download_file(url, destination, expected_size, expected_md5):
        """Reuse a verified cache or download atomically into data/."""
        if destination.exists():
            check_source(destination, expected_size, expected_md5)
            return "cached"

        request = Request(url, headers={"User-Agent": "chen-2023-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            check_source(temporary, expected_size, expected_md5)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return check_source, download_file


@app.cell
def _(DATA_DIR, SOURCE_MD5, SOURCE_NAME, SOURCE_SIZE, SOURCE_URL, download_file):
    source_path = DATA_DIR / SOURCE_NAME
    download_status = download_file(SOURCE_URL, source_path, SOURCE_SIZE, SOURCE_MD5)
    {"file": source_path.name, "bytes": SOURCE_SIZE, "status": download_status}
    return download_status, source_path


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse the FOF-CT spots and group traces

        Lines beginning with `#` are metadata, not data. In particular,
        `##columns=(Spot_ID,Trace_ID,X,Y,Z,Chrom,Chrom_Start,Chrom_End)` declares the
        columns: there is no ordinary CSV header row. The parser checks that declaration,
        the nm units, and the GRCh38 assembly before reading any spots.

        Rows are grouped by numeric `Trace_ID`. Within each trace they are ordered by
        `Chrom_Start`, which becomes the Arrow `coord` column. `Chrom` becomes `chr`.
        Missing detections are absent from the source and remain absent: no NaN beads
        are inserted to make traces the same length. The three one-spot traces are kept.
        """
    )
    return


@app.cell
def _():
    import csv
    import itertools
    import math

    EXPECTED_COLUMNS = [
        "Spot_ID",
        "Trace_ID",
        "X",
        "Y",
        "Z",
        "Chrom",
        "Chrom_Start",
        "Chrom_End",
    ]

    def read_fof_ct(path):
        metadata = {}
        # A trace contains (x, y, z, chromosome, genomic_start) tuples.
        traces = {}
        spot_ids = set()

        with path.open("r", encoding="utf-8", newline="") as stream:
            first_data_line = None
            for line in stream:
                if line.startswith("#"):
                    if line.startswith("##") and "=" in line:
                        key, value = line[2:].rstrip("\r\n").split("=", 1)
                        metadata[key] = value
                    continue
                if line.strip():
                    first_data_line = line
                    break

            if first_data_line is None:
                raise ValueError(f"No data rows in {path}")
            declaration = metadata.get("columns", "")
            columns = declaration.removeprefix("(").removesuffix(")").split(",")
            if columns != EXPECTED_COLUMNS:
                raise ValueError(f"Unexpected FOF-CT columns: {declaration!r}")
            if metadata.get("XYZ_unit") != "nm":
                raise ValueError(f"Expected nm coordinates, found {metadata.get('XYZ_unit')!r}")
            if metadata.get("genome_assembly") != "GRCh38":
                raise ValueError(
                    f"Expected GRCh38 positions, found {metadata.get('genome_assembly')!r}"
                )

            # Chain the first non-comment line back in: it is data, not a header.
            data_lines = itertools.chain((first_data_line,), stream)
            reader = csv.DictReader(data_lines, fieldnames=columns)
            for row_number, row in enumerate(reader, start=1):
                if None in row or any(row[name] is None for name in columns):
                    raise ValueError(f"Malformed CSV row {row_number}")
                spot_id = int(row["Spot_ID"])
                trace_id = int(row["Trace_ID"])
                if spot_id in spot_ids:
                    raise ValueError(f"Duplicate Spot_ID {spot_id}")
                if trace_id <= 0:
                    raise ValueError(f"Non-positive Trace_ID {trace_id}")
                spot_ids.add(spot_id)

                xyz = tuple(float(row[name]) for name in ("X", "Y", "Z"))
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"Non-finite coordinate at Spot_ID {spot_id}")
                chromosome = row["Chrom"]
                start = int(row["Chrom_Start"])
                end = int(row["Chrom_End"])
                if not chromosome or start < 0 or end <= start:
                    raise ValueError(f"Invalid genomic interval at Spot_ID {spot_id}")
                traces.setdefault(trace_id, []).append((*xyz, chromosome, start))

        if not traces:
            raise ValueError(f"No traces in {path}")
        for trace_id, spots in traces.items():
            spots.sort(key=lambda spot: spot[4])
            if len({spot[4] for spot in spots}) != len(spots):
                raise ValueError(f"Trace {trace_id} has duplicate genomic starts")
        return traces, metadata

    return (read_fof_ct,)


@app.cell
def _(read_fof_ct, source_path):
    traces, source_metadata = read_fof_ct(source_path)
    all_spots = [spot for spots in traces.values() for spot in spots]
    distinct_intervals = {(spot[3], spot[4]) for spot in all_spots}
    trace_summary = {
        "FOF-CT version": source_metadata["FOF-CT_version"],
        "spots": len(all_spots),
        "traces": len(traces),
        "spots per trace": f"{min(map(len, traces.values()))}–{max(map(len, traces.values()))}",
        "one-spot traces": sum(len(spots) == 1 for spots in traces.values()),
        "chromosomes": ", ".join(sorted({spot[3] for spot in all_spots})),
        "distinct 5-kb target starts": len(distinct_intervals),
        "genomic start range (bp)": (
            f"{min(spot[4] for spot in all_spots):,}–"
            f"{max(spot[4] for spot in all_spots):,}"
        ),
        "coordinate units": source_metadata["XYZ_unit"],
        "genome assembly": source_metadata["genome_assembly"],
    }
    trace_summary
    return all_spots, source_metadata, trace_summary, traces


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Write one Arrow IPC file per trace

        `MAX_STRUCTURES` limits the numerically sorted trace IDs selected below. Each
        `out/trace_NNNN.arrow` has `x`, `y`, `z` (float64), `chr` (string), and `coord`
        (int64, the 5-kb target interval's start in bp). There are no null rows.
        Trace ID, source checksum, coordinate units, assembly, and publication links
        are stored as Arrow schema metadata. Files are replaced atomically.
        """
    )
    return


@app.cell
def _(SOURCE_MD5):
    import numpy as np
    import pyarrow as pa

    def write_trace(trace_id, spots, out_dir, source_metadata, source_md5):
        output_name = f"trace_{trace_id:04d}.arrow"
        metadata = {
            "paper_doi": "10.1016/j.molcel.2023.03.009",
            "dataset": (
                "https://data.4dnucleome.org/experiment-set-replicates/4DNESWPT973M"
            ),
            "source_file": "4DNFIQBBDIA6.csv",
            "source_md5": source_md5,
            "fof_ct_version": source_metadata["FOF-CT_version"],
            "trace_id": str(trace_id),
            "coordinate_units": source_metadata["XYZ_unit"],
            "genome_assembly": source_metadata["genome_assembly"],
            "coord": "Chrom_Start (bp) of each observed DNA spot",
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
        table = pa.Table.from_arrays(
            [
                pa.array([spot[axis] for spot in spots], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array([spot[3] for spot in spots], type=pa.string()),
                pa.array([spot[4] for spot in spots], type=pa.int64()),
            ],
            schema=schema,
        )

        destination = out_dir / output_name
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {"trace_id": trace_id, "file": output_name, "rows": table.num_rows}

    return np, pa, write_trace


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, SOURCE_MD5, source_metadata, traces, write_trace):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES <= 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    trace_ids = sorted(traces)
    selected_ids = trace_ids if MAX_STRUCTURES is None else trace_ids[:MAX_STRUCTURES]
    conversions = [
        write_trace(trace_id, traces[trace_id], OUT_DIR, source_metadata, SOURCE_MD5)
        for trace_id in selected_ids
    ]
    return conversions, selected_ids, trace_ids


@app.cell
def _(MAX_STRUCTURES, conversions, mo, trace_ids):
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(trace_ids):,}** traces and wrote "
                f"**{len(conversions):,}** Arrow files "
                f"(MAX_STRUCTURES={MAX_STRUCTURES!r}). A preview of the conversion log:"
            ),
            mo.ui.table(conversions[:12]),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read back and validate the results

        Check every selected Arrow file's schema, values, genomic ordering, and row
        count against the parsed source. The summary includes the total beads and
        global coordinate ranges; the table previews individual output files.
        """
    )
    return


@app.cell
def _(OUT_DIR, conversions, np, pa, traces):
    validation = []
    for record in conversions:
        path = OUT_DIR / record["file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        expected_columns = ["x", "y", "z", "chr", "coord"]
        expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
        if table.column_names != expected_columns:
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        if [table.schema.field(name).type for name in expected_columns] != expected_types:
            raise TypeError(f"{path.name}: unexpected Arrow types")
        if any(table[name].null_count for name in expected_columns):
            raise ValueError(f"{path.name}: null values found")

        source_spots = traces[record["trace_id"]]
        if table.num_rows != len(source_spots):
            raise ValueError(f"{path.name}: row count differs from source")
        for axis, name in enumerate(("x", "y", "z")):
            values = table[name].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {name} coordinate")
            if not np.array_equal(values, np.array([spot[axis] for spot in source_spots])):
                raise ValueError(f"{path.name}: {name} values differ from source")
        if table["chr"].to_pylist() != [spot[3] for spot in source_spots]:
            raise ValueError(f"{path.name}: chromosome values differ from source")
        positions = table["coord"].to_pylist()
        if positions != [spot[4] for spot in source_spots]:
            raise ValueError(f"{path.name}: genomic positions differ from source")
        if positions != sorted(positions):
            raise ValueError(f"{path.name}: genomic positions are not sorted")

        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "chr": ",".join(sorted(set(table["chr"].to_pylist()))),
                "coord_start": min(positions),
                "coord_end": max(positions),
                "x_min": float(table["x"].to_numpy().min()),
                "x_max": float(table["x"].to_numpy().max()),
                "y_min": float(table["y"].to_numpy().min()),
                "y_max": float(table["y"].to_numpy().max()),
                "z_min": float(table["z"].to_numpy().min()),
                "z_max": float(table["z"].to_numpy().max()),
            }
        )
    return (validation,)


@app.cell
def _(conversions, mo, validation):
    axis_ranges = {
        axis: (
            min(row[f"{axis}_min"] for row in validation),
            max(row[f"{axis}_max"] for row in validation),
        )
        for axis in ("x", "y", "z")
    }
    range_text = "; ".join(
        f"{axis.upper()} {bounds[0]:,.3f}–{bounds[1]:,.3f} nm"
        for axis, bounds in axis_ranges.items()
    )
    mo.vstack(
        [
            mo.md(
                f"""
                Validated **{len(conversions):,}** files containing
                **{sum(row['rows'] for row in validation):,}** observed spots.
                Spots per converted trace: **{min(row['rows'] for row in validation)}–
                {max(row['rows'] for row in validation)}**. Global ranges: {range_text}.
                Both `chr` and `coord` are populated in every row. Preview:
                """
            ),
            mo.ui.table(validation[:12]),
        ]
    )
    return axis_ranges, range_text


if __name__ == "__main__":
    app.run()
