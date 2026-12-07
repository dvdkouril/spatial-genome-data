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
        r"""
        # Komoto et al. (2022): chromosome models to Arrow

        Convert Supplementary Tables S1–S5 accompanying **“Epigenetic-structural
        changes in X chromosomes promote Xic pairing during early differentiation of
        mouse embryonic stem cells”**
        ([10.2142/biophysico.bppb-v19.0018](https://doi.org/10.2142/biophysico.bppb-v19.0018)).
        The source is the paper's
        [Supplementary Table ZIP](https://pmc.ncbi.nlm.nih.gov/articles/PMC9174021/bin/19_e190018_Supplementary_Table.zip).

        Each CSV holds 20 independently inferred mouse chromosome traces (chr1–chr19
        and chrX), so the archive contains **200 structures**, rather than one structure
        per CSV. S1–S4 are 40-kb PASTIS MDS2/NMDS/PM1/PM2 models for ES and 2-day
        cells. S5 contains variable-resolution coarse-grained (CG) basic blob chains.
        Genomic positions use **mm9**; published XYZ values are in **micrometres**.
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

    # None converts all 200 structures. Set a positive integer for a quick trial.
    MAX_STRUCTURES = None

    ARCHIVE_NAME = "19_e190018_Supplementary_Table.zip"
    BUNDLE_NAME = "PMC9174021_supplementaryFiles.zip"
    SOURCE_URL = (
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC9174021/bin/"
        "19_e190018_Supplementary_Table.zip"
    )
    FALLBACK_URL = (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/"
        "PMC9174021/supplementaryFiles"
    )
    EXPECTED_ARCHIVE_BYTES = 13_507_367
    EXPECTED_BUNDLE_BYTES = 16_373_683
    # Calculated from the inspected copy; this also rejects HTML challenge pages.
    EXPECTED_ARCHIVE_SHA256 = (
        "c88b4248239fcd15d87029bd328a97c5c7f0e763250095167ca5643f882b0d6a"
    )
    MAX_DOWNLOAD_BYTES = 20_000_000
    EXPECTED_CHROMOSOMES = [str(number) for number in range(1, 20)] + ["X"]
    return (
        ARCHIVE_NAME,
        BASE_DIR,
        DATA_DIR,
        EXPECTED_ARCHIVE_BYTES,
        EXPECTED_ARCHIVE_SHA256,
        EXPECTED_BUNDLE_BYTES,
        EXPECTED_CHROMOSOMES,
        FALLBACK_URL,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_URL,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and verify the supplement

        Reuse a verified ZIP already in `data/`. Otherwise try the PMC link first.
        If PMC returns a browser challenge, use Europe PMC's supplementary-files API;
        that 16.4-MB outer ZIP also contains figures and a PDF, from which the identical
        13.5-MB table ZIP is extracted. No other outer-ZIP members are needed.

        Downloads are size-limited and temporary files are used throughout. The table
        ZIP must have the inspected size and SHA-256 before it is read.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_NAME,
    DATA_DIR,
    EXPECTED_ARCHIVE_BYTES,
    EXPECTED_ARCHIVE_SHA256,
    EXPECTED_BUNDLE_BYTES,
    FALLBACK_URL,
    MAX_DOWNLOAD_BYTES,
    SOURCE_URL,
):
    import hashlib
    import os
    from urllib.request import Request, urlopen
    from zipfile import ZipFile

    archive_path = DATA_DIR / ARCHIVE_NAME
    bundle_path = DATA_DIR / BUNDLE_NAME

    def sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024**2), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def valid_archive(path):
        return (
            path.is_file()
            and path.stat().st_size == EXPECTED_ARCHIVE_BYTES
            and sha256(path) == EXPECTED_ARCHIVE_SHA256
        )

    def extract_bundle(source):
        temporary = archive_path.with_suffix(".zip.part")
        try:
            with ZipFile(source) as bundle:
                info = bundle.getinfo(ARCHIVE_NAME)
                if info.file_size != EXPECTED_ARCHIVE_BYTES:
                    raise ValueError("Nested table ZIP has an unexpected size")
                with bundle.open(info) as src, temporary.open("wb") as dst:
                    for chunk in iter(lambda: src.read(1024**2), b""):
                        dst.write(chunk)
            if not valid_archive(temporary):
                raise ValueError("Nested table ZIP failed its size/SHA-256 check")
            os.replace(temporary, archive_path)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Extracted and verified {archive_path.name}")

    def download(url, destination):
        request = Request(url, headers={"User-Agent": "komoto-2022-arrow-converter/1.0"})
        with urlopen(request, timeout=120) as response:
            declared = response.headers.get("Content-Length")
            if declared is not None and int(declared) > MAX_DOWNLOAD_BYTES:
                raise ValueError(f"Refusing a {int(declared):,}-byte download")
            with destination.open("wb") as output:
                total = 0
                while chunk := response.read(1024**2):
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise ValueError("Download exceeded the 20-MB safety limit")
                    output.write(chunk)

    def get_archive():
        if valid_archive(archive_path):
            print(f"Using cached, verified {archive_path.name}")
            return archive_path
        if archive_path.exists():
            print("Cached table ZIP is incomplete or different; downloading it again")

        if bundle_path.is_file():
            try:
                extract_bundle(bundle_path)
                return archive_path
            except Exception as error:
                print(f"Cached Europe PMC bundle is unusable: {error}")

        errors = []
        temporary = DATA_DIR / ".supplementary-download.part"
        for url, is_bundle in ((SOURCE_URL, False), (FALLBACK_URL, True)):
            try:
                print(f"Downloading {url}")
                download(url, temporary)
                if is_bundle:
                    if temporary.stat().st_size != EXPECTED_BUNDLE_BYTES:
                        raise ValueError("Europe PMC bundle has an unexpected size")
                    extract_bundle(temporary)
                    os.replace(temporary, bundle_path)
                else:
                    if not valid_archive(temporary):
                        raise ValueError(
                            "PMC response is not the expected ZIP (possibly a browser challenge)"
                        )
                    os.replace(temporary, archive_path)
                return archive_path
            except Exception as error:
                errors.append(f"{url}: {type(error).__name__}: {error}")
                print(f"Trying the next source after: {errors[-1]}")
            finally:
                temporary.unlink(missing_ok=True)
        raise RuntimeError("Could not obtain the table ZIP:\n" + "\n".join(errors))

    archive_path = get_archive()
    return archive_path, sha256


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Inspect and parse the CSV files

        Row 1 is a title and row 2 contains labels. Data rows have seven fields:
        region/blob index, genomic interval, epigenomic attribution, boundary score or
        blob radius, then x, y, z. The final three headers are blank, so coordinates
        are read positionally. The source heading's `(_m)` is a mangled micrometre
        label; the paper explicitly discusses these coordinates in μm, so no scaling
        is applied.

        All source rows are retained. A source `nan,nan,nan` becomes null x/y/z, not a
        point at the origin. `chr` comes from the index and `coord` is the interval's
        start in bp. One S5b row (`chr. 9-19`) has the invalid interval `3.75E+11`;
        its chromosome and XYZ are retained, but its `coord` is null rather than guessed.
        """
    )
    return


@app.cell
def _(EXPECTED_CHROMOSOMES, archive_path, mo):
    import csv
    import io
    import math
    import re
    from zipfile import ZipFile as _ZipFile

    member_pattern = re.compile(
        r"Supplementary_Table_ (S[1-5][ab])__(ES|2-day)_cell_model_"
        r"(mds2|nmds|pm1|pm2|cg)\.csv"
    )
    region_index_pattern = re.compile(r"chr\. ([0-9]+|X)-([0-9]+)")
    interval_pattern = re.compile(r"([0-9]+)-([0-9]+)")

    def read_member(member):
        match = member_pattern.fullmatch(member)
        if match is None:
            raise ValueError(f"Unexpected CSV name: {member}")
        label, condition, method = match.groups()
        with _ZipFile(archive_path) as package:
            with package.open(member) as binary:
                text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
                reader = csv.reader(text)
                title_row = next(reader)
                header = next(reader)
                if (
                    len(header) != 7
                    or header[0] not in {"Region index", "Blob index"}
                    or header[1] != "Genome region (bp)"
                    or not header[4].strip().startswith("Coordinate of")
                    or not header[4].strip().endswith("(_m)")
                    or header[5:] != ["", ""]
                ):
                    raise ValueError(f"Unexpected header in {member}: {header}")

                groups = {}
                for line_number, row in enumerate(reader, start=3):
                    if len(row) != 7:
                        raise ValueError(f"{member}:{line_number}: expected 7 fields")
                    index_match = region_index_pattern.fullmatch(row[0])
                    if index_match is None:
                        raise ValueError(f"Bad region index at {member}:{line_number}")
                    chromosome, bead_number = index_match.groups()
                    group = groups.setdefault(
                        chromosome,
                        {"rows": [], "interval_label": header[1], "index_label": header[0]},
                    )
                    if int(bead_number) != len(group["rows"]) + 1:
                        raise ValueError(f"Non-sequential index at {member}:{line_number}")

                    interval_match = interval_pattern.fullmatch(row[1])
                    if interval_match is None:
                        start = None
                    else:
                        start, end = map(int, interval_match.groups())
                        if end < start:
                            raise ValueError(f"Reversed interval at {member}:{line_number}")

                    xyz = [float(value) for value in row[4:7]]
                    finite = [math.isfinite(value) for value in xyz]
                    if any(finite) and not all(finite):
                        raise ValueError(f"Partial XYZ at {member}:{line_number}")
                    if not all(finite):
                        xyz = [math.nan, math.nan, math.nan]
                    group["rows"].append((start, xyz, row[1], line_number))

        if list(groups) != EXPECTED_CHROMOSOMES:
            raise ValueError(f"Unexpected chromosome inventory in {member}: {list(groups)}")
        return {
            "member": member,
            "label": label,
            "condition": condition,
            "method": method,
            "title": title_row[0],
            "groups": groups,
        }

    source_inventory = []
    structures = []
    parsed_members = {}
    with _ZipFile(archive_path) as package:
        csv_members = sorted(name for name in package.namelist() if name.endswith(".csv"))
    if len(csv_members) != 10:
        raise ValueError(f"Expected 10 CSV files, found {len(csv_members)}")

    for member in csv_members:
        parsed = read_member(member)
        parsed_members[member] = parsed
        rows = [row for group in parsed["groups"].values() for row in group["rows"]]
        missing_xyz = sum(not math.isfinite(row[1][0]) for row in rows)
        missing_coord = sum(row[0] is None for row in rows)
        source_inventory.append(
            {
                "table": parsed["label"],
                "cells": parsed["condition"],
                "method": parsed["method"],
                "chromosome_structures": len(parsed["groups"]),
                "source_rows": len(rows),
                "rows_with_null_xyz": missing_xyz,
                "rows_with_null_coord": missing_coord,
            }
        )
        for chromosome in EXPECTED_CHROMOSOMES:
            condition_tag = "ES" if parsed["condition"] == "ES" else "2day"
            structure_id = (
                f"{parsed['label']}_{condition_tag}_{parsed['method']}_chr{chromosome}"
            )
            structures.append(
                {
                    "id": structure_id,
                    "member": member,
                    "label": parsed["label"],
                    "condition": parsed["condition"],
                    "method": parsed["method"],
                    "chromosome": chromosome,
                    "rows": len(parsed["groups"][chromosome]["rows"]),
                }
            )

    first_group = parsed_members[csv_members[0]]["groups"]["1"]["rows"][:5]
    source_preview = [
        {
            "source_interval": row[2],
            "coord": row[0],
            "x": None if math.isnan(row[1][0]) else row[1][0],
            "y": None if math.isnan(row[1][1]) else row[1][1],
            "z": None if math.isnan(row[1][2]) else row[1][2],
        }
        for row in first_group
    ]
    print(f"Inspected {len(csv_members)} CSVs and found {len(structures)} structures")
    mo.vstack([mo.ui.table(source_inventory), mo.md("First five parsed S1a/chr1 rows:"), source_preview])
    return member_pattern, read_member, source_inventory, source_preview, structures


@app.cell
def _(MAX_STRUCTURES, mo, structures):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int)
        or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    selected_structures = (
        structures if MAX_STRUCTURES is None else structures[:MAX_STRUCTURES]
    )
    mo.md(
        f"Selected **{len(selected_structures)} of {len(structures)}** structures "
        f"(`MAX_STRUCTURES = {MAX_STRUCTURES!r}`). A limited run does not remove "
        "outputs from an earlier run."
    )
    return (selected_structures,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Write one Arrow IPC file per chromosome structure

        Output names are `out/<table>_<cells>_<method>_chr<N>.arrow`. Every file has
        exactly `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). XYZ values
        are copied without centering or scaling. Arrow schema metadata records source,
        mm9 assembly, units, model identity, and missing-data handling. Writes are atomic.
        """
    )
    return


@app.cell
def _(OUT_DIR, archive_path, read_member, selected_structures):
    import json as _json
    import os as _os
    from pathlib import Path as _Path

    import numpy as np
    import pyarrow as pa

    conversion_records = []
    selected_by_member = {}
    for _structure in selected_structures:
        selected_by_member.setdefault(_structure["member"], []).append(_structure)

    for _member, _member_structures in selected_by_member.items():
        _parsed = read_member(_member)
        for structure in _member_structures:
            _rows = _parsed["groups"][structure["chromosome"]]["rows"]
            _xyz = np.asarray([row[1] for row in _rows], dtype=np.float64)
            genomic_starts = [row[0] for row in _rows]
            _missing_xyz = ~np.isfinite(_xyz).all(axis=1)
            if _missing_xyz.all():
                raise ValueError(f"No finite coordinates in {structure['id']}")

            unmapped = [
                {"source_row": row[3], "source_interval": row[2]}
                for row in _rows
                if row[0] is None
            ]
            metadata = {
                "paper_doi": "10.2142/biophysico.bppb-v19.0018",
                "source_url": (
                    "https://pmc.ncbi.nlm.nih.gov/articles/PMC9174021/bin/"
                    "19_e190018_Supplementary_Table.zip"
                ),
                "source_member": _member,
                "source_title": _parsed["title"],
                "structure_id": structure["id"],
                "cell_state": _parsed["condition"],
                "method": _parsed["method"],
                "genome_assembly": "mm9",
                "coordinate_units": "micrometres; values copied without scaling",
                "coord_definition": "start of the published genomic interval in bp",
                "missing_xyz": "source nan,nan,nan rows retained as null x/y/z",
                "unmapped_intervals": _json.dumps(unmapped),
            }
            schema = pa.schema(
                [
                    pa.field("x", pa.float64()),
                    pa.field("y", pa.float64()),
                    pa.field("z", pa.float64()),
                    pa.field("chr", pa.string(), nullable=False),
                    pa.field("coord", pa.int64()),
                ],
                metadata={key.encode(): value.encode() for key, value in metadata.items()},
            )
            arrays = [
                pa.array(_xyz[:, axis], type=pa.float64(), mask=_missing_xyz)
                for axis in range(3)
            ] + [
                pa.array(
                    [f"chr{structure['chromosome']}"] * len(_rows),
                    type=pa.string(),
                ),
                pa.array(genomic_starts, type=pa.int64()),
            ]
            _table = pa.Table.from_arrays(arrays, schema=schema)

            output_path = OUT_DIR / f"{structure['id']}.arrow"
            temporary = output_path.with_suffix(".arrow.part")
            try:
                with temporary.open("wb") as sink:
                    with pa.ipc.new_file(sink, _table.schema) as writer:
                        writer.write_table(_table)
                _os.replace(temporary, output_path)
            finally:
                temporary.unlink(missing_ok=True)

            conversion_records.append(
                {
                    **structure,
                    "path": _Path(output_path),
                    "xyz": _xyz,
                    "genomic_starts": genomic_starts,
                    "null_xyz_rows": int(_missing_xyz.sum()),
                    "null_coord_rows": sum(start is None for start in genomic_starts),
                    "bytes": output_path.stat().st_size,
                }
            )
        print(f"{_parsed['label']}: wrote {len(_member_structures)} chromosome structures")

    print(f"Wrote {len(conversion_records)} Arrow IPC files")
    return conversion_records, np, pa


@app.cell
def _(conversion_records, mo, np, pa):
    import json as _json

    expected_columns = ["x", "y", "z", "chr", "coord"]
    expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
    global_min = np.full(3, np.inf)
    global_max = np.full(3, -np.inf)
    by_source = {}
    total_rows = 0
    finite_xyz_rows = 0
    null_xyz_rows = 0
    null_coord_rows = 0

    for record in conversion_records:
        with pa.ipc.open_file(str(record["path"])) as reader:
            table = reader.read_all()
        if table.column_names != expected_columns or table.schema.types != expected_types:
            raise ValueError(f"Unexpected schema in {record['path'].name}")
        if table.num_rows != record["rows"]:
            raise ValueError(f"Row-count mismatch in {record['path'].name}")
        if table["chr"].null_count or set(table["chr"].to_pylist()) != {
            f"chr{record['chromosome']}"
        }:
            raise ValueError(f"Chromosome mismatch in {record['path'].name}")
        if table["coord"].to_pylist() != record["genomic_starts"]:
            raise ValueError(f"Genomic-coordinate mismatch in {record['path'].name}")

        xyz = np.column_stack(
            [
                np.asarray(table[axis].to_pylist(), dtype=np.float64)
                for axis in ("x", "y", "z")
            ]
        )
        if not np.array_equal(xyz, record["xyz"], equal_nan=True):
            raise ValueError(f"XYZ changed during conversion in {record['path'].name}")
        if table["x"].null_count != record["null_xyz_rows"] or any(
            table[axis].null_count != record["null_xyz_rows"] for axis in ("y", "z")
        ):
            raise ValueError(f"Missing-XYZ mismatch in {record['path'].name}")
        finite = np.isfinite(xyz).all(axis=1)
        if not np.isfinite(xyz[finite]).all():
            raise ValueError(f"Non-finite published coordinate in {record['path'].name}")
        global_min = np.minimum(global_min, xyz[finite].min(axis=0))
        global_max = np.maximum(global_max, xyz[finite].max(axis=0))

        source = by_source.setdefault(
            record["label"],
            {"structures": 0, "rows": 0, "null_xyz_rows": 0, "null_coord_rows": 0},
        )
        source["structures"] += 1
        source["rows"] += table.num_rows
        source["null_xyz_rows"] += record["null_xyz_rows"]
        source["null_coord_rows"] += record["null_coord_rows"]
        total_rows += table.num_rows
        finite_xyz_rows += int(finite.sum())
        null_xyz_rows += record["null_xyz_rows"]
        null_coord_rows += record["null_coord_rows"]

    row_counts = [record["rows"] for record in conversion_records]
    validation_summary = {
        "arrow_files_read_back_and_validated": len(conversion_records),
        "total_rows": total_rows,
        "rows_per_structure_min_max": [min(row_counts), max(row_counts)],
        "finite_xyz_rows": finite_xyz_rows,
        "null_xyz_rows": null_xyz_rows,
        "null_coord_rows": null_coord_rows,
        "coordinate_ranges_micrometres": {
            axis: {"min": float(global_min[index]), "max": float(global_max[index])}
            for index, axis in enumerate(("x", "y", "z"))
        },
        "by_source_table": by_source,
        "output_bytes": sum(record["bytes"] for record in conversion_records),
        "columns": "x/y/z float64; chr string; coord int64",
    }
    print(_json.dumps(validation_summary, indent=2))
    mo.md("## Validation summary\n\n```json\n" + _json.dumps(validation_summary, indent=2) + "\n```")
    return (validation_summary,)


@app.cell
def _(conversion_records, pa):
    # Show real, positioned beads rather than S1a's initial unresolved (null-XYZ) rows.
    first_output_preview = []
    if conversion_records:
        with pa.ipc.open_file(str(conversion_records[0]["path"])) as _reader:
            first_table = _reader.read_all()
        first_output_preview = first_table.drop_null().slice(0, 5).to_pylist()
    print(first_output_preview)
    first_output_preview
    return (first_output_preview,)


if __name__ == "__main__":
    app.run()
