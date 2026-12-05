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
        # Chen et al. (2023): SOX9 chromatin traces to Arrow

        This notebook converts the two FOF-CT core tables in 4DN replicate set
        [4DNESID7GI8N](https://data.4dnucleome.org/experiment-set-replicates/4DNESID7GI8N)
        for **“Structural elements promote architectural stripe formation and
        facilitate ultra-long-range gene regulation at a human disease locus”**
        ([10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009)).
        Each `Trace_ID` is one structure and becomes one Arrow IPC file.

        The traces are ORCA/multiplexed-DNA-FISH measurements at the human SOX9
        locus in H9-derived cranial neural crest cells carrying a CRISPR deletion
        of a promoter CTCF-binding site. Coordinates remain in the published
        nanometre frame; genomic positions use GRCh38.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path

    import numpy as np
    import pyarrow as pa

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    SET_ACCESSION = "4DNESID7GI8N"
    SET_METADATA_URL = (
        "https://data.4dnucleome.org/experiment-set-replicates/"
        f"{SET_ACCESSION}/?format=json"
    )
    MAX_DOWNLOAD_BYTES = 5_000_000_000

    # None converts every trace in both replicates. Set to a small positive integer
    # for a trial. A limited run does not remove Arrow files from earlier runs.
    MAX_STRUCTURES = None

    return (
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SET_ACCESSION,
        SET_METADATA_URL,
        np,
        pa,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Discover and download the coordinate tables

        The replicate-set metadata identifies files whose type is
        `FOF-CT - DNA-spot/trace core`. Their public `open_data_url` links are used
        because the portal's authenticated download endpoint can return HTTP 403.
        Only the two core CSVs are needed: the companion spot-quality tables and
        microscopy images are not downloaded. The metadata is also cached in
        `data/`; existing downloads with the expected byte count and MD5 are reused.
        """
    )
    return


@app.cell
def _(MAX_DOWNLOAD_BYTES):
    import hashlib
    import os
    from urllib.request import Request, urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            while chunk := stream.read(1024**2):
                digest.update(chunk)
        return digest.hexdigest()

    def download_file(url, destination, expected_size=None, expected_md5=None):
        """Download atomically, or reuse a cached file that passes validation."""
        if expected_size is not None and expected_size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing to download {destination.name}: larger than 5 GB")

        if destination.exists():
            valid = expected_size is None or destination.stat().st_size == expected_size
            valid = valid and (expected_md5 is None or file_md5(destination) == expected_md5)
            if valid:
                print(f"Cached: {destination.name}")
                return destination
            print(f"Replacing incomplete or changed cache entry: {destination.name}")

        temporary = destination.with_suffix(destination.suffix + ".part")
        request = Request(url, headers={"User-Agent": "chen-2023-arrow-converter/1.0"})
        try:
            with urlopen(request, timeout=120) as response:
                remote_size = response.headers.get("Content-Length")
                if remote_size is not None:
                    remote_size = int(remote_size)
                    if remote_size > MAX_DOWNLOAD_BYTES:
                        raise ValueError(f"Remote file is larger than 5 GB: {url}")
                    if expected_size is not None and remote_size != expected_size:
                        raise ValueError(
                            f"Remote size for {destination.name} is {remote_size:,}; "
                            f"metadata says {expected_size:,}"
                        )
                digest = hashlib.md5()
                downloaded_bytes = 0
                with temporary.open("wb") as output:
                    while chunk := response.read(1024**2):
                        downloaded_bytes += len(chunk)
                        if downloaded_bytes > MAX_DOWNLOAD_BYTES:
                            raise ValueError(f"Download exceeded 5 GB: {url}")
                        digest.update(chunk)
                        output.write(chunk)

            if expected_size is not None and downloaded_bytes != expected_size:
                raise OSError(
                    f"Incomplete download of {destination.name}: "
                    f"{downloaded_bytes:,} of {expected_size:,} bytes"
                )
            if expected_md5 is not None and digest.hexdigest() != expected_md5:
                raise OSError(f"MD5 mismatch after downloading {destination.name}")
            os.replace(temporary, destination)
            print(f"Downloaded: {destination.name} ({downloaded_bytes:,} bytes)")
            return destination
        finally:
            temporary.unlink(missing_ok=True)

    return (download_file,)


@app.cell
def _(DATA_DIR, SET_ACCESSION, SET_METADATA_URL, download_file):
    import json
    from pathlib import Path as _Path

    metadata_path = download_file(
        SET_METADATA_URL, DATA_DIR / f"{SET_ACCESSION}.json"
    )
    with metadata_path.open(encoding="utf-8") as stream:
        set_metadata = json.load(stream)

    source_files = []
    for experiment in set_metadata["experiments_in_set"]:
        for file_info in experiment.get("processed_files", []):
            if file_info.get("file_type") != "FOF-CT - DNA-spot/trace core":
                continue
            facets = file_info.get("track_and_facet_info", {})
            source_files.append(
                {
                    "accession": file_info["accession"],
                    "filename": file_info["display_title"],
                    "url": file_info["open_data_url"],
                    "size": file_info["file_size"],
                    "md5": file_info["md5sum"],
                    "genome_assembly": file_info["genome_assembly"],
                    "experiment": experiment["accession"],
                    "replicate": facets.get("replicate_info", "unknown"),
                }
            )

    if not source_files:
        raise ValueError("The replicate set contains no FOF-CT core coordinate tables")
    source_files.sort(key=lambda _source: (_source["replicate"], _source["accession"]))

    downloaded_sources = []
    for _source in source_files:
        destination = DATA_DIR / _Path(_source["filename"]).name
        path = download_file(
            _source["url"], destination, _source["size"], _source["md5"]
        )
        downloaded_sources.append({**_source, "path": path})

    download_inventory = [
        {
            "accession": _source["accession"],
            "experiment": _source["experiment"],
            "replicate": _source["replicate"],
            "bytes": _source["size"],
            "assembly": _source["genome_assembly"],
        }
        for _source in downloaded_sources
    ]
    print(
        f"Found {len(downloaded_sources)} core tables; "
        f"total CSV size {sum(s['size'] for s in downloaded_sources):,} bytes"
    )
    download_inventory
    return download_inventory, downloaded_sources


@app.cell
def _(mo):
    mo.md(
        """
        ## Read FOF-CT v0.1 and inspect the traces

        These CSVs have no ordinary header row. The column names are declared by
        `##columns=(...)` after the comment metadata, so the parser supplies that
        declaration to `csv.DictReader`. Only observed spots have rows. Traces are
        grouped without padding missing loci or interpolating coordinates, and row
        order within each trace is retained. Numeric trace IDs are sorted only to
        make output selection deterministic.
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
    COLUMN_PREFIX = "##columns=("

    def read_fof_ct(path):
        """Return FOF-CT metadata and rows grouped by trace.

        Each row is (x, y, z, chromosome, interval_start, interval_end).
        """
        header_metadata = {}
        columns = None
        traces = {}
        with path.open(newline="", encoding="utf-8-sig") as stream:
            for line in stream:
                if line.startswith(COLUMN_PREFIX):
                    declaration = line.rstrip("\r\n")
                    if not declaration.endswith(")"):
                        raise ValueError(f"Malformed column declaration in {path.name}")
                    columns = next(
                        csv.reader([declaration[len(COLUMN_PREFIX) : -1]])
                    )
                    break
                if line.startswith("##") and "=" in line:
                    key, value = line[2:].strip().split("=", 1)
                    header_metadata[key] = value

            if columns is None:
                raise ValueError(f"No FOF-CT ##columns declaration in {path.name}")
            missing = REQUIRED_COLUMNS.difference(columns)
            if missing:
                raise ValueError(f"Missing columns in {path.name}: {sorted(missing)}")

            reader = csv.DictReader(stream, fieldnames=columns)
            for data_row_number, record in enumerate(reader, start=1):
                if None in record or not record["Trace_ID"]:
                    raise ValueError(
                        f"Malformed row {data_row_number} in {path.name}: {record}"
                    )
                trace_id = record["Trace_ID"].strip()
                if not trace_id.isascii() or not trace_id.isdigit():
                    raise ValueError(
                        f"Expected a numeric Trace_ID in {path.name}, got {trace_id!r}"
                    )
                xyz = tuple(float(record[axis]) for axis in ("X", "Y", "Z"))
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(
                        f"Non-finite coordinate at data row {data_row_number} in {path.name}"
                    )
                start = int(record["Chrom_Start"])
                end = int(record["Chrom_End"])
                if start < 0 or end <= start:
                    raise ValueError(
                        f"Invalid genomic interval at data row {data_row_number} "
                        f"in {path.name}: {start}-{end}"
                    )
                traces.setdefault(trace_id, []).append(
                    (*xyz, record["Chrom"], start, end)
                )

        if not traces:
            raise ValueError(f"No coordinate rows in {path.name}")
        return header_metadata, traces

    return (read_fof_ct,)


@app.cell
def _(downloaded_sources, read_fof_ct):
    parsed_sources = []
    parse_inventory = []
    for _source in downloaded_sources:
        fof_metadata, traces = read_fof_ct(_source["path"])
        if fof_metadata.get("XYZ_unit") != "nm":
            raise ValueError(f"Unexpected coordinate units in {_source['filename']}")
        if fof_metadata.get("genome_assembly") != _source["genome_assembly"]:
            raise ValueError(f"Genome assembly disagreement for {_source['filename']}")

        _rows = [_row for _trace_rows in traces.values() for _row in _trace_rows]
        lengths = [len(_trace_rows) for _trace_rows in traces.values()]
        intervals = {(_row[4], _row[5]) for _row in _rows}
        source_summary = {
            "accession": _source["accession"],
            "replicate": _source["replicate"],
            "traces": len(traces),
            "observed_spots": len(_rows),
            "spots_per_trace_min": min(lengths),
            "spots_per_trace_max": max(lengths),
            "distinct_genomic_intervals": len(intervals),
            "chromosomes": ",".join(sorted({_row[3] for _row in _rows})),
            "interval_widths_bp": sorted({end - start for start, end in intervals}),
        }
        parse_inventory.append(source_summary)
        parsed_sources.append(
            {**_source, "fof_metadata": fof_metadata, "traces": traces}
        )
        print(
            f"{_source['accession']}: {len(traces):,} traces, {len(_rows):,} rows, "
            f"{min(lengths)}–{max(lengths)} spots/trace"
        )
    parse_inventory
    return parse_inventory, parsed_sources


@app.cell
def _(mo):
    mo.md(
        """
        ## Write one Arrow IPC file per trace

        Every output has exactly `x`, `y`, `z` (`float64`), `chr` (`string`), and
        `coord` (`int64`). `coord` is copied from `Chrom_Start`, the start of the
        source's 5 kb target interval, not the interval midpoint. `Chrom_End` is
        used for validation but is not an output column. Source and trace
        provenance, assembly, and coordinate units are retained as Arrow schema
        metadata. Files are named `<core-file-accession>_trace_<Trace_ID>.arrow`
        and written atomically with `pyarrow.ipc.new_file`.
        """
    )
    return


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, np, pa, parsed_sources):
    import os as _os

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    all_structures = [
        (_source, _trace_id, _source["traces"][_trace_id])
        for _source in parsed_sources
        for _trace_id in sorted(_source["traces"], key=int)
    ]
    selected_structures = all_structures[:MAX_STRUCTURES]

    def write_trace(source, trace_id, rows):
        destination = OUT_DIR / (
            f"{source['accession']}_trace_{int(trace_id):04d}.arrow"
        )
        n_rows = len(rows)
        arrays = [
            pa.array(
                np.fromiter((row[index] for row in rows), np.float64, n_rows),
                type=pa.float64(),
            )
            for index in range(3)
        ]
        arrays.extend(
            [
                pa.array([row[3] for row in rows], type=pa.string()),
                pa.array(
                    np.fromiter((row[4] for row in rows), np.int64, n_rows),
                    type=pa.int64(),
                ),
            ]
        )
        table = pa.Table.from_arrays(arrays, names=["x", "y", "z", "chr", "coord"])
        schema_metadata = {
            "dataset": "4DNESID7GI8N",
            "source_accession": source["accession"],
            "source_file": source["filename"],
            "experiment_accession": source["experiment"],
            "replicate": source["replicate"],
            "trace_id": trace_id,
            "genome_assembly": source["genome_assembly"],
            "xyz_unit": "nm",
            "coord_field": "Chrom_Start: start of the source genomic interval",
        }
        table = table.replace_schema_metadata(
            {key.encode(): str(value).encode() for key, value in schema_metadata.items()}
        )

        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.OSFile(str(temporary), "wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "path": destination,
            "source": source["accession"],
            "trace_id": trace_id,
            "rows": n_rows,
        }

    written_records = []
    for _index, (_source, _trace_id, _rows) in enumerate(selected_structures, start=1):
        written_records.append(write_trace(_source, _trace_id, _rows))
        if _index % 500 == 0:
            print(f"Wrote {_index:,}/{len(selected_structures):,} structures")
    print(
        f"Wrote {len(written_records):,} of {len(all_structures):,} structures "
        f"({sum(_record['rows'] for _record in written_records):,} rows) to {OUT_DIR}"
    )
    return (written_records,)


@app.cell
def _(np, pa, written_records):
    # Read back every selected Arrow file and check its schema and contents.
    source_summaries = {}
    chromosomes = set()
    coordinate_ranges = {
        axis: [float("inf"), float("-inf")] for axis in ("x", "y", "z")
    }
    coord_range = [None, None]
    first_rows = None

    for _index, _written_record in enumerate(written_records):
        with pa.ipc.open_file(str(_written_record["path"])) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"Unexpected columns in {_written_record['path'].name}")
        expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
        if table.schema.types != expected_types or table.num_rows != _written_record["rows"]:
            raise ValueError(f"Schema or row-count mismatch in {_written_record['path'].name}")
        if any(table[name].null_count for name in table.column_names):
            raise ValueError(f"Unexpected null in {_written_record['path'].name}")

        summary = source_summaries.setdefault(
            _written_record["source"],
            {"accession": _written_record["source"], "structures": 0, "rows": 0,
             "min_rows_per_structure": table.num_rows, "max_rows_per_structure": 0},
        )
        summary["structures"] += 1
        summary["rows"] += table.num_rows
        summary["min_rows_per_structure"] = min(
            summary["min_rows_per_structure"], table.num_rows
        )
        summary["max_rows_per_structure"] = max(
            summary["max_rows_per_structure"], table.num_rows
        )

        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            coordinate_ranges[axis][0] = min(
                coordinate_ranges[axis][0], float(np.min(values))
            )
            coordinate_ranges[axis][1] = max(
                coordinate_ranges[axis][1], float(np.max(values))
            )
        starts = table["coord"].to_pylist()
        current_range = (min(starts), max(starts))
        coord_range[0] = current_range[0] if coord_range[0] is None else min(coord_range[0], current_range[0])
        coord_range[1] = current_range[1] if coord_range[1] is None else max(coord_range[1], current_range[1])
        chromosomes.update(table["chr"].to_pylist())
        if _index == 0:
            first_rows = table.slice(0, 5).to_pydict()

    verification = {
        "selected_output": {
            "structures": len(written_records),
            "rows": sum(_record["rows"] for _record in written_records),
            "coordinate_ranges_nm": coordinate_ranges,
            "chromosomes": sorted(chromosomes),
            "coord_range_bp": coord_range,
        },
        "by_source": list(source_summaries.values()),
        "first_output_first_five_rows": first_rows,
    }
    print("Read-back verification passed:")
    print(verification["selected_output"])
    print(f"First output sample: {first_rows}")
    verification
    return (verification,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Caveats

        Undetected loci are absent, so traces have different lengths and may start
        or end at different genomic positions. No missing-bead placeholders are
        added. Although the portal description discusses 52 steps (#7–58), the
        core files themselves contain 77–78 distinct 5 kb intervals across the
        wider target library. The conversion deliberately trusts the genomic
        fields in the files rather than hard-coding that description.
        """
    )
    return


if __name__ == "__main__":
    app.run()
