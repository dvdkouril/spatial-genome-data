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
        # Patterson et al. (2023): hPSC chromatin traces to Arrow

        Convert the chromosome traces deposited with **“Female naïve human pluripotent
        stem cells carry X chromosomes with Xa-like and Xi-like folding conformations”**
        ([10.1126/sciadv.adf2245](https://doi.org/10.1126/sciadv.adf2245)).
        The [Wang Lab hPSC page](https://campuspress.yale.edu/wanglab/hpsc) links to the
        analyzed data used here.

        Each `Trace_ID` is one individual chrX folding conformation. The notebook writes
        one Apache Arrow IPC file per trace, with coordinates in microns and hg18 genomic
        coordinates, ready for uchimata.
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

    # None converts every trace. Set this to a small integer for a quick trial run.
    MAX_STRUCTURES = None

    DATASET = {
        "paper_title": (
            "Female naïve human pluripotent stem cells carry X chromosomes with "
            "Xa-like and Xi-like folding conformations"
        ),
        "paper_doi": "10.1126/sciadv.adf2245",
        "source_page": "https://campuspress.yale.edu/wanglab/hpsc",
        "archive_name": "hPSC_trace_data_4DN_updated.zip",
        "archive_url": (
            "http://192.99.37.111/downloads/hPSC/hPSC_trace_data_4DN_updated.zip"
        ),
        "archive_size": 8_485_759,
        "archive_sha256": (
            "4e86e6a69a726f909c318c3b8172ba214791af4547ef33125d6f78e540ef5891"
        ),
    }
    return BASE_DIR, DATA_DIR, DATASET, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATASET, mo):
    mo.md(
        f"""
        ## Download the trace archive

        Only `{DATASET['archive_name']}` is needed: **8,485,759 bytes (8.1 MiB)**,
        containing 25,157,829 bytes of CSV data. The separate 299 MiB MATLAB analysis-code
        archive is not downloaded. The source server uses HTTP, so the expected size and
        SHA-256 digest are checked. A complete existing download in `data/` is reused.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_archive(dataset, data_dir):
        destination = data_dir / dataset["archive_name"]
        expected_size = dataset["archive_size"]
        expected_digest = dataset["archive_sha256"]

        if not destination.exists():
            request = Request(
                dataset["archive_url"],
                headers={"User-Agent": "patterson-2023-arrow-converter/1.0"},
            )
            temporary = destination.with_suffix(".zip.part")
            try:
                with urlopen(request, timeout=120) as response, temporary.open("wb") as out:
                    shutil.copyfileobj(response, out)
                os.replace(temporary, destination)
                status = "downloaded"
            finally:
                temporary.unlink(missing_ok=True)
        else:
            status = "cached"

        actual_size = destination.stat().st_size
        if actual_size != expected_size:
            raise ValueError(
                f"{destination} has {actual_size:,} bytes; expected {expected_size:,}. "
                "Delete the incomplete or changed file and rerun the download cell."
            )
        digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        if digest != expected_digest:
            raise ValueError(
                f"SHA-256 mismatch for {destination}: got {digest}, expected "
                f"{expected_digest}. Delete the file and rerun the download cell."
            )
        return {"file": destination.name, "bytes": actual_size, "status": status}

    return (download_archive,)


@app.cell
def _(DATASET, DATA_DIR, download_archive):
    download_status = download_archive(DATASET, DATA_DIR)
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the FOF-CT tables

        The ZIP holds 21 CSV files for H7, H9, HES3, and IMR90 cell lines under different
        culture conditions, with XIST- or ATRX-labelled subsets where applicable. They are
        FOF-CT v0.1 tables with these fields after an unnamed source row counter:

        `Trace_ID, X, Y, Z, Chrom, Chrom_Start, Chrom_End`

        Metadata declares **hg18** and **micron**. Observed rows are kept in source order;
        missing loci are not interpolated. `coord` will be the source `Chrom_Start`, and
        an additional `coord_end` column retains `Chrom_End`, since the intervals are not a
        fixed-width bin grid. Two files contain Windows-1252 `naïve` text in their metadata,
        so decoding falls back from UTF-8 to Windows-1252 when necessary.
        """
    )
    return


@app.cell
def _():
    import csv
    import math
    import re
    from pathlib import Path as _Path

    EXPECTED_COLUMNS = [
        "Source_Row",
        "Trace_ID",
        "X",
        "Y",
        "Z",
        "Chrom",
        "Chrom_Start",
        "Chrom_End",
    ]
    EXPECTED_METADATA = {
        "FOF-CT_version": "v0.1",
        "Table_namespace": "4dn_FOF-CT_core",
        "genome_assembly": "hg18",
        "XYZ_unit": "micron",
    }

    def condition_name(member_name):
        filename = _Path(member_name).name
        suffix = " trace data.csv"
        if not filename.endswith(suffix):
            raise ValueError(f"Unexpected trace CSV name: {filename!r}")
        return filename[: -len(suffix)]

    def structure_stem(member_name, trace_id):
        # Plus/minus labels become words; source names remain intact in metadata.
        slug = condition_name(member_name).replace("+", "plus").replace("-", "minus")
        slug = re.sub(r"[^A-Za-z0-9]+", "_", slug).strip("_")
        return f"{slug}_trace_{trace_id:04d}"

    def read_source(archive, member_name):
        raw = archive.read(member_name)
        try:
            text = raw.decode("utf-8-sig")
            encoding = "utf-8"
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
            encoding = "cp1252"

        lines = text.splitlines()
        try:
            header_index = next(
                index for index, line in enumerate(lines) if line.startswith("##columns,")
            )
        except StopIteration as error:
            raise ValueError(f"No FOF-CT column header in {member_name}") from error

        metadata = {}
        for line in lines[:header_index]:
            first_field = next(csv.reader([line]))[0].lstrip("#")
            separator = "=" if "=" in first_field else ":" if ":" in first_field else None
            if separator is None:
                raise ValueError(f"Unrecognized metadata line in {member_name}: {line!r}")
            key, value = first_field.split(separator, 1)
            metadata[key.strip()] = value.strip()
        for key, expected in EXPECTED_METADATA.items():
            if metadata.get(key) != expected:
                raise ValueError(
                    f"{member_name}: {key} is {metadata.get(key)!r}, expected {expected!r}"
                )
        if "description" not in metadata:
            raise ValueError(f"{member_name}: missing description metadata")

        reader = csv.reader(lines[header_index:])
        header = next(reader)
        header[0] = "Source_Row"
        if header != EXPECTED_COLUMNS:
            raise ValueError(f"Unexpected columns in {member_name}: {header}")

        traces = {}
        trace_chromosomes = {}
        active_trace = None
        source_row_count = 0
        for source_row_count, fields in enumerate(reader, start=1):
            if len(fields) != len(EXPECTED_COLUMNS):
                raise ValueError(
                    f"{member_name}, source row {source_row_count}: expected 8 fields, "
                    f"got {len(fields)}"
                )
            if int(fields[0]) != source_row_count:
                raise ValueError(f"{member_name}: source row counter is not consecutive")
            trace_id = int(fields[1])
            xyz = tuple(float(value) for value in fields[2:5])
            if not all(math.isfinite(value) for value in xyz):
                raise ValueError(
                    f"{member_name}, source row {source_row_count}: non-finite coordinate"
                )
            chromosome = fields[5]
            start, end = int(fields[6]), int(fields[7])
            if not chromosome or start < 0 or end < start:
                raise ValueError(
                    f"{member_name}, source row {source_row_count}: invalid genomic interval"
                )

            if trace_id not in traces:
                traces[trace_id] = []
                trace_chromosomes[trace_id] = chromosome
                active_trace = trace_id
            elif trace_id != active_trace:
                raise ValueError(f"{member_name}: Trace_ID {trace_id} is not contiguous")
            if trace_chromosomes[trace_id] != chromosome:
                raise ValueError(f"{member_name}: Trace_ID {trace_id} mixes chromosomes")
            traces[trace_id].append((*xyz, chromosome, start, end))

        if not traces or source_row_count == 0:
            raise ValueError(f"No trace rows in {member_name}")
        return {
            "member": member_name,
            "encoding": encoding,
            "metadata": metadata,
            "traces": traces,
        }

    return condition_name, read_source, structure_stem


@app.cell
def _(
    DATA_DIR,
    DATASET,
    condition_name,
    mo,
    read_source,
    structure_stem,
):
    from zipfile import ZipFile

    source_members = []
    source_summaries = []
    all_output_names = []
    with ZipFile(DATA_DIR / DATASET["archive_name"]) as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f"ZIP CRC check failed for {bad_member}")
        csv_members = sorted(
            name for name in archive.namelist() if not name.endswith("/") and name.endswith(".csv")
        )
        for member in csv_members:
            source = read_source(archive, member)
            traces = source["traces"]
            lengths = [len(rows) for rows in traces.values()]
            source_members.append(member)
            all_output_names.extend(structure_stem(member, trace_id) for trace_id in traces)
            source_summaries.append(
                {
                    "condition": condition_name(member),
                    "encoding": source["encoding"],
                    "traces": len(traces),
                    "loci": sum(lengths),
                    "loci_per_trace_min": min(lengths),
                    "loci_per_trace_max": max(lengths),
                    "description": source["metadata"]["description"],
                }
            )

    if len(csv_members) != 21:
        raise ValueError(f"Expected 21 trace CSVs, found {len(csv_members)}")
    if len(all_output_names) != len(set(all_output_names)):
        raise ValueError("Output structure names are not unique")
    total_source_structures = sum(row["traces"] for row in source_summaries)
    total_source_loci = sum(row["loci"] for row in source_summaries)

    mo.vstack(
        [
            mo.md(
                f"Verified **{len(source_members)} CSVs**, **{total_source_structures:,} traces**, "
                f"and **{total_source_loci:,} observed loci**. Every CSV passes its ZIP CRC, "
                "schema, coordinate, and genomic-interval checks."
            ),
            mo.ui.table(source_summaries),
        ]
    )
    return source_members, source_summaries, total_source_loci, total_source_structures


@app.cell
def _(MAX_STRUCTURES, mo, total_source_loci, total_source_structures):
    mo.md(
        f"""
        ## Convert one chromosome trace per Arrow file

        There are **{total_source_structures:,}** source traces. `MAX_STRUCTURES` is currently
        `{MAX_STRUCTURES!r}`; set it near the top to convert only a prefix. Trace IDs restart
        in each CSV, so output names combine the condition and zero-padded trace ID, for
        example `H7_D6_XISTplus_trace_0001.arrow`.

        The Arrow columns are `x`, `y`, `z` (float64), `chr` (string), `coord` (int64), and
        `coord_end` (int64). The schema stores the paper, source member, trace ID, condition,
        unedited description, hg18 assembly, and coordinate units. Source ordering and values
        are otherwise unchanged. Across all traces there are {total_source_loci:,} rows.
        """
    )
    return


@app.cell
def _(DATASET, condition_name, structure_stem):
    import pyarrow as pa

    def write_trace(out_dir, source, trace_id):
        member = source["member"]
        rows = source["traces"][trace_id]
        source_metadata = source["metadata"]
        condition = condition_name(member)
        name = structure_stem(member, trace_id)
        metadata = {
            "paper_title": DATASET["paper_title"],
            "paper_doi": DATASET["paper_doi"],
            "source_page": DATASET["source_page"],
            "source_archive": DATASET["archive_name"],
            "source_member": member,
            "source_encoding": source["encoding"],
            "source_trace_id": str(trace_id),
            "structure_id": name,
            "cell_line": condition.split()[0],
            "condition": condition,
            "description": source_metadata["description"],
            "genome_assembly": source_metadata["genome_assembly"],
            "coordinate_units": source_metadata["XYZ_unit"],
            "fof_ct_version": source_metadata["FOF-CT_version"],
            "table_namespace": source_metadata["Table_namespace"],
            "coord_definition": "Chrom_Start: genomic interval start in bp",
            "coord_end_definition": "Chrom_End: genomic interval end in bp",
            "locus_order": "source CSV row order; observed loci only",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("coord_end", pa.int64(), nullable=False),
            ],
            metadata={key.encode(): value.encode("utf-8") for key, value in metadata.items()},
        )
        table = pa.Table.from_arrays(
            [pa.array([row[axis] for row in rows], type=pa.float64()) for axis in range(3)]
            + [
                pa.array([row[3] for row in rows], type=pa.string()),
                pa.array([row[4] for row in rows], type=pa.int64()),
                pa.array([row[5] for row in rows], type=pa.int64()),
            ],
            schema=schema,
        )

        destination = out_dir / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "structure": name,
            "condition": condition,
            "source_member": member,
            "trace_id": trace_id,
            "rows": len(rows),
            "arrow_file": destination,
        }

    return pa, write_trace


@app.cell
def _(
    DATA_DIR,
    DATASET,
    MAX_STRUCTURES,
    OUT_DIR,
    mo,
    read_source,
    source_members,
    total_source_structures,
    write_trace,
):
    from zipfile import ZipFile as _ZipFile

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    expected_count = (
        total_source_structures
        if MAX_STRUCTURES is None
        else min(MAX_STRUCTURES, total_source_structures)
    )

    conversions = []
    with _ZipFile(DATA_DIR / DATASET["archive_name"]) as _archive:
        for _member in source_members:
            if len(conversions) == expected_count:
                break
            _source = read_source(_archive, _member)
            for trace_id in _source["traces"]:
                if len(conversions) == expected_count:
                    break
                conversions.append(write_trace(OUT_DIR, _source, trace_id))

    if len(conversions) != expected_count:
        raise ValueError(f"Converted {len(conversions)} traces; expected {expected_count}")
    conversion_preview = [
        {key: str(value) for key, value in record.items()} for record in conversions[:12]
    ]
    mo.vstack(
        [
            mo.md(
                f"Wrote **{len(conversions):,} Arrow files** containing "
                f"**{sum(record['rows'] for record in conversions):,} loci**. "
                f"The first {len(conversion_preview)} outputs are shown below."
            ),
            mo.ui.table(conversion_preview),
        ]
    )
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the outputs

        Read every selected Arrow file back, check its schema, provenance, row count, finite
        coordinates, non-null chromosome/positions and interval ordering, then report ranges
        per condition and global totals. A bounded prefix of the conversion table is displayed
        above to keep the notebook responsive when creating more than ten thousand small files.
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
        "coord_end": pa.int64(),
    }
    per_condition = {}
    chromosomes = set()
    global_ranges = {axis: [float("inf"), float("-inf")] for axis in ("x", "y", "z")}
    row_lengths = []
    output_bytes = 0
    sample_rows = []

    for record in conversions:
        path = record["arrow_file"]
        output_bytes += path.stat().st_size
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise TypeError(f"{path.name}: unexpected columns {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")
            if table[column].null_count:
                raise ValueError(f"{path.name}: null value in {column}")
        if table.num_rows != record["rows"] or table.num_rows == 0:
            raise ValueError(f"{path.name}: row count does not match conversion")

        metadata = table.schema.metadata
        for key, expected in (
            (b"source_trace_id", str(record["trace_id"])),
            (b"source_member", record["source_member"]),
            (b"genome_assembly", "hg18"),
            (b"coordinate_units", "micron"),
        ):
            if metadata.get(key) != expected.encode():
                raise ValueError(f"{path.name}: incorrect {key.decode()} metadata")

        condition = record["condition"]
        summary = per_condition.setdefault(
            condition,
            {
                "condition": condition,
                "structures": 0,
                "loci": 0,
                "loci_per_trace_min": float("inf"),
                "loci_per_trace_max": 0,
                **{f"{axis}_min": float("inf") for axis in ("x", "y", "z")},
                **{f"{axis}_max": float("-inf") for axis in ("x", "y", "z")},
            },
        )
        summary["structures"] += 1
        summary["loci"] += table.num_rows
        summary["loci_per_trace_min"] = min(summary["loci_per_trace_min"], table.num_rows)
        summary["loci_per_trace_max"] = max(summary["loci_per_trace_max"], table.num_rows)
        row_lengths.append(table.num_rows)

        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {axis} coordinate")
            minimum, maximum = float(values.min()), float(values.max())
            global_ranges[axis][0] = min(global_ranges[axis][0], minimum)
            global_ranges[axis][1] = max(global_ranges[axis][1], maximum)
            summary[f"{axis}_min"] = min(summary[f"{axis}_min"], minimum)
            summary[f"{axis}_max"] = max(summary[f"{axis}_max"], maximum)

        starts = table["coord"].to_numpy(zero_copy_only=False)
        ends = table["coord_end"].to_numpy(zero_copy_only=False)
        if (starts < 0).any() or (ends < starts).any():
            raise ValueError(f"{path.name}: invalid genomic interval")
        trace_chromosomes = set(table["chr"].to_pylist())
        if len(trace_chromosomes) != 1:
            raise ValueError(f"{path.name}: one trace should have one chromosome")
        chromosomes.update(trace_chromosomes)
        if not sample_rows:
            sample_rows = table.slice(0, 5).to_pylist()

    validation_summary = list(per_condition.values())
    global_summary = {
        "structures": len(conversions),
        "loci": sum(row_lengths),
        "loci_per_trace_min": min(row_lengths) if row_lengths else None,
        "loci_per_trace_max": max(row_lengths) if row_lengths else None,
        "chromosomes": ", ".join(sorted(chromosomes)),
        "x_range": tuple(global_ranges["x"]) if conversions else None,
        "y_range": tuple(global_ranges["y"]) if conversions else None,
        "z_range": tuple(global_ranges["z"]) if conversions else None,
        "arrow_bytes": output_bytes,
    }
    return global_summary, sample_rows, validation_summary


@app.cell
def _(global_summary, mo, sample_rows, validation_summary):
    mo.vstack(
        [
            mo.md(
                f"Validated **{global_summary['structures']:,} Arrow files** and "
                f"**{global_summary['loci']:,} loci**. Output size is "
                f"**{global_summary['arrow_bytes'] / 1_048_576:.1f} MiB**. "
                "All genomic coordinates remain on hg18."
            ),
            mo.ui.table([{key: str(value) for key, value in global_summary.items()}]),
            mo.md("### Validation by source condition"),
            mo.ui.table(validation_summary),
            mo.md("### First five rows of the first selected trace"),
            mo.ui.table(sample_rows),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
