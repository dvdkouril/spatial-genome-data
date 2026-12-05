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
        # Chen et al. (2023): single-chromatin SOX9 traces → Arrow

        Convert the DNA-spot/trace table in [4DN experiment set 4DNESL3FF6MP](https://data.4dnucleome.org/experiment-set-replicates/4DNESL3FF6MP)
        accompanying **“Structural elements promote architectural stripe formation and
        facilitate ultra-long-range gene regulation at a human disease locus”**
        ([10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009)).

        Each FOF-CT `Trace_ID` is one incomplete, single-chromatin 3D structure. The
        experiment used ORCA/multiplexed FISH in wild-type H9 human embryonic stem cells.
        Coordinates remain in the published nanometre units.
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

    # Convert the first N traces for a quick trial; None converts all 1,225 traces.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    SOURCE = {
        "filename": "4DNFI2979QSV.csv",
        # The portal's @@download endpoint returned 403; this is its public S3 URL.
        "url": "https://4dn-open-data-public.s3.amazonaws.com/fourfront-webprod/wfoutput/575a8bbf-e926-4776-a547-2febf8b84e07/4DNFI2979QSV.csv",
        "size": 5_365_571,
        "md5": "1392d95ca2b7fa881d665429a15133b5",
    }
    return BASE_DIR, DATA_DIR, MAX_DOWNLOAD_BYTES, MAX_STRUCTURES, OUT_DIR, SOURCE


@app.cell
def _(DATA_DIR, SOURCE, mo):
    mo.md(
        f"""
        ## Download the FOF-CT core table

        Download `{SOURCE['filename']}` to `{DATA_DIR.name}/` (5,365,571 bytes, about
        5.1 MiB). The public S3 object is checked against the size and MD5 registered in
        4DN. Existing valid files are reused. The spot-quality CSV, target-region BED,
        and oligo FASTA are not needed for coordinate conversion.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import time
    from urllib.request import Request, urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            while chunk := stream.read(1024**2):
                digest.update(chunk)
        return digest.hexdigest()

    def download_file(source, data_dir, max_bytes):
        if source["size"] > max_bytes:
            raise ValueError("Source exceeds the 5 GiB per-file download limit")
        destination = data_dir / source["filename"]
        if destination.exists():
            actual_size = destination.stat().st_size
            actual_md5 = file_md5(destination)
            if actual_size != source["size"] or actual_md5 != source["md5"]:
                raise ValueError(
                    f"Cached {destination} fails the size/MD5 check; delete it and rerun"
                )
            print(f"Using cached {destination.name} ({actual_size:,} bytes)")
            return destination

        request = Request(
            source["url"],
            method="HEAD",
            headers={"User-Agent": "chen-2023-arrow-converter/1.0"},
        )
        with urlopen(request, timeout=60) as response:
            remote_size = response.headers.get("Content-Length")
        if remote_size is not None and int(remote_size) != source["size"]:
            raise ValueError(
                f"Remote size changed: expected {source['size']:,}, got {remote_size}"
            )

        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            for attempt in range(1, 4):
                try:
                    request = Request(
                        source["url"],
                        headers={"User-Agent": "chen-2023-arrow-converter/1.0"},
                    )
                    with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                        downloaded = 0
                        while chunk := response.read(1024**2):
                            downloaded += len(chunk)
                            if downloaded > source["size"]:
                                raise IOError("Download exceeds the registered file size")
                            output.write(chunk)
                    if downloaded != source["size"]:
                        raise IOError(
                            f"Incomplete download: {downloaded:,} of {source['size']:,} bytes"
                        )
                    if file_md5(temporary) != source["md5"]:
                        raise IOError("Downloaded file fails its MD5 check")
                    os.replace(temporary, destination)
                    print(f"Downloaded {destination.name} ({downloaded:,} bytes)")
                    return destination
                except Exception:
                    temporary.unlink(missing_ok=True)
                    if attempt == 3:
                        raise
                    print(f"Download attempt {attempt} failed; retrying")
                    time.sleep(attempt)
        finally:
            temporary.unlink(missing_ok=True)
        raise AssertionError("unreachable")

    return download_file, file_md5


@app.cell
def _(DATA_DIR, MAX_DOWNLOAD_BYTES, SOURCE, download_file):
    source_path = download_file(SOURCE, DATA_DIR, MAX_DOWNLOAD_BYTES)
    return (source_path,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read traces and genomic positions

        FOF-CT v0.1 stores comments and dataset metadata in `#`-prefixed lines, not a
        conventional CSV header. Column names come from `##columns=(...)`. The conversion
        uses `Trace_ID` as the structure identifier, `X/Y/Z` as coordinates, `Chrom` as
        `chr`, and `Chrom_Start` as `coord` (the 5 kb locus start in bp).

        Rows are sorted by genomic start within each trace. Undetected loci are **not**
        interpolated: although the experiment description mentions 80 steps, only 78
        distinct loci occur in this table and individual traces contain fewer still.
        """
    )
    return


@app.cell
def _():
    import csv
    import math
    from collections import defaultdict

    EXPECTED_COLUMNS = (
        "Spot_ID",
        "Trace_ID",
        "X",
        "Y",
        "Z",
        "Chrom",
        "Chrom_Start",
        "Chrom_End",
    )

    def read_fof_ct(path):
        metadata = {}
        columns = None
        traces = defaultdict(list)
        with path.open(encoding="utf-8", newline="") as stream:
            for line_number, line in enumerate(stream, start=1):
                if not line.strip():
                    continue
                if line.startswith("##columns="):
                    if columns is not None:
                        raise ValueError("Duplicate FOF-CT column declaration")
                    declaration = line.strip().removeprefix("##columns=")
                    if not (declaration.startswith("(") and declaration.endswith(")")):
                        raise ValueError(f"Unexpected column declaration on line {line_number}")
                    columns = tuple(next(csv.reader([declaration[1:-1]], strict=True)))
                    continue
                if line.startswith("##"):
                    key, separator, value = line.strip()[2:].partition("=")
                    if separator:
                        metadata[key] = value
                    continue
                if line.startswith("#"):
                    continue
                if columns is None:
                    raise ValueError("Data encountered before the FOF-CT column declaration")

                row = next(csv.reader([line], strict=True))
                if len(row) != len(columns):
                    raise ValueError(f"Wrong field count on line {line_number}")
                record = dict(zip(columns, row, strict=True))
                trace_id = int(record["Trace_ID"])
                observation = {
                    "spot_id": int(record["Spot_ID"]),
                    "x": float(record["X"]),
                    "y": float(record["Y"]),
                    "z": float(record["Z"]),
                    "chr": record["Chrom"],
                    "coord": int(record["Chrom_Start"]),
                    "end": int(record["Chrom_End"]),
                }
                if not observation["chr"]:
                    raise ValueError(f"Empty chromosome on line {line_number}")
                if observation["end"] <= observation["coord"]:
                    raise ValueError(f"Invalid genomic interval on line {line_number}")
                if not all(math.isfinite(observation[axis]) for axis in ("x", "y", "z")):
                    raise ValueError(f"Non-finite coordinate on line {line_number}")
                traces[trace_id].append(observation)

        if columns != EXPECTED_COLUMNS:
            raise ValueError(f"Unexpected FOF-CT columns: {columns!r}")
        if metadata.get("FOF-CT_version") != "v0.1":
            raise ValueError(f"Unexpected FOF-CT version: {metadata.get('FOF-CT_version')!r}")
        if metadata.get("Table_namespace") != "4dn_FOF-CT_core":
            raise ValueError("This is not the expected FOF-CT core table")
        if metadata.get("genome_assembly") != "GRCh38" or metadata.get("XYZ_unit") != "nm":
            raise ValueError(f"Unexpected assembly or coordinate units: {metadata}")
        if not traces:
            raise ValueError("No traces found")

        for trace_id, observations in traces.items():
            observations.sort(key=lambda row: (row["chr"], row["coord"], row["end"]))
            loci = {(row["chr"], row["coord"]) for row in observations}
            if len(loci) != len(observations):
                raise ValueError(f"Duplicate genomic locus in trace {trace_id}")
        return metadata, dict(sorted(traces.items()))

    return (read_fof_ct,)


@app.cell
def _(mo, read_fof_ct, source_path):
    source_metadata, traces = read_fof_ct(source_path)
    all_loci = {
        (row["chr"], row["coord"], row["end"])
        for observations in traces.values()
        for row in observations
    }
    observation_counts = [len(observations) for observations in traces.values()]
    source_summary = {
        "traces": len(traces),
        "observations": sum(observation_counts),
        "min_observations_per_trace": min(observation_counts),
        "max_observations_per_trace": max(observation_counts),
        "distinct_loci": len(all_loci),
        "chromosomes": sorted({locus[0] for locus in all_loci}),
        "first_locus_start": min(locus[1] for locus in all_loci),
        "last_locus_end": max(locus[2] for locus in all_loci),
    }
    mo.md(
        f"""
        Found **{source_summary['traces']:,} traces** with
        **{source_summary['observations']:,} spots**. Each trace has
        **{source_summary['min_observations_per_trace']}–{source_summary['max_observations_per_trace']}**
        detected loci. Across the file there are **{source_summary['distinct_loci']}**
        distinct 5 kb loci on **{', '.join(source_summary['chromosomes'])}**, spanning
        **{source_summary['first_locus_start']:,}–{source_summary['last_locus_end']:,} bp**
        (GRCh38). Two traces have a single detected locus; they are retained as valid,
        minimal structures.
        """
    )
    return source_metadata, source_summary, traces


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Write one Arrow IPC file per trace

        Each selected trace becomes `out/trace_NNNN.arrow`. Files contain exactly
        `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). The schema metadata
        records the Trace_ID, source accession, paper DOI, GRCh38 assembly, and `XYZ_unit=nm`.
        `Chrom_End` and spot-quality fields are not output; `coord` is the interval start.
        """
    )
    return


@app.cell
def _():
    import numpy as np
    import pyarrow as pa

    def convert_trace(trace_id, observations, out_dir, source_metadata):
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={
                "paper_doi": "10.1016/j.molcel.2023.03.009",
                "source_dataset": "https://data.4dnucleome.org/experiment-set-replicates/4DNESL3FF6MP",
                "source_file": "4DNFI2979QSV.csv",
                "fof_ct_version": source_metadata["FOF-CT_version"],
                "genome_assembly": source_metadata["genome_assembly"],
                "XYZ_unit": source_metadata["XYZ_unit"],
                "trace_id": str(trace_id),
                "coord_field": "Chrom_Start: start of the 5 kb target interval in bp",
            },
        )
        table = pa.Table.from_arrays(
            [
                pa.array([row[axis] for row in observations], type=pa.float64())
                for axis in ("x", "y", "z")
            ]
            + [
                pa.array([row["chr"] for row in observations], type=pa.string()),
                pa.array([row["coord"] for row in observations], type=pa.int64()),
            ],
            schema=schema,
        )
        destination = out_dir / f"trace_{trace_id:04d}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {"file": destination, "trace_id": trace_id, "rows": table.num_rows}

    return convert_trace, np, pa


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, convert_trace, source_metadata, traces):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int)
        or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    trace_ids = sorted(traces)
    selected_trace_ids = trace_ids if MAX_STRUCTURES is None else trace_ids[:MAX_STRUCTURES]
    conversions = [
        convert_trace(trace_id, traces[trace_id], OUT_DIR, source_metadata)
        for trace_id in selected_trace_ids
    ]
    print(
        f"Converted {len(conversions):,} of {len(traces):,} traces "
        f"(MAX_STRUCTURES={MAX_STRUCTURES!r})"
    )
    return conversions, selected_trace_ids


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow files

        Read each output back with Arrow IPC, check its schema and row count, require finite
        coordinates, and verify strictly increasing genomic starts. The ranges below are
        aggregated over the selected structures; the table provides per-trace details.
        """
    )
    return


@app.cell
def _(conversions, np, pa, source_metadata):
    validation = []
    for record in conversions:
        path = record["file"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
        if table.schema.types != expected_types:
            raise TypeError(f"Unexpected Arrow types in {path.name}: {table.schema.types}")
        if table.num_rows != record["rows"] or table.num_rows == 0:
            raise ValueError(f"Wrong or empty row count in {path.name}")
        if table.schema.metadata[b"trace_id"] != str(record["trace_id"]).encode():
            raise ValueError(f"Trace_ID metadata mismatch in {path.name}")
        if table.schema.metadata[b"genome_assembly"] != source_metadata["genome_assembly"].encode():
            raise ValueError(f"Assembly metadata mismatch in {path.name}")
        if table.schema.metadata[b"XYZ_unit"] != source_metadata["XYZ_unit"].encode():
            raise ValueError(f"Unit metadata mismatch in {path.name}")

        genomic_starts = table["coord"].to_numpy(zero_copy_only=False)
        if len(genomic_starts) > 1 and not (np.diff(genomic_starts) > 0).all():
            raise ValueError(f"Genomic starts are not strictly increasing in {path.name}")
        validation_record = {
            "file": path.name,
            "trace_id": record["trace_id"],
            "rows": table.num_rows,
            "chr": ", ".join(sorted(set(table["chr"].to_pylist()))),
            "coord_first_bp": int(genomic_starts[0]),
            "coord_last_bp": int(genomic_starts[-1]),
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} coordinate in {path.name}")
            validation_record[f"{axis}_min_nm"] = float(values.min())
            validation_record[f"{axis}_max_nm"] = float(values.max())
        validation.append(validation_record)
    return (validation,)


@app.cell
def _(MAX_STRUCTURES, conversions, mo, source_summary, traces, validation):
    if validation:
        aggregate = {
            axis: (
                min(row[f"{axis}_min_nm"] for row in validation),
                max(row[f"{axis}_max_nm"] for row in validation),
            )
            for axis in ("x", "y", "z")
        }
        range_text = "; ".join(
            f"**{axis}** {bounds[0]:,.3f}–{bounds[1]:,.3f} nm"
            for axis, bounds in aggregate.items()
        )
        summary = mo.md(
            f"""
            Converted and validated **{len(conversions):,} of {len(traces):,} structures**
            (`MAX_STRUCTURES={MAX_STRUCTURES!r}`), containing
            **{sum(row['rows'] for row in validation):,} spots**. Selected files have
            **{min(row['rows'] for row in validation)}–{max(row['rows'] for row in validation)} rows**.
            Aggregate coordinate ranges: {range_text}. `chr` and `coord` are filled for every row.

            The full source has {source_summary['observations']:,} spots; selecting fewer structures
            naturally converts fewer rows.
            """
        )
        details = mo.ui.table(validation, page_size=10)
    else:
        summary = mo.md("No structures selected; set `MAX_STRUCTURES` to a positive integer or `None`.")
        details = mo.md("")
    mo.vstack([summary, details])
    return


if __name__ == "__main__":
    app.run()
