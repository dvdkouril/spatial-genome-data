# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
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
        # Trussart et al. (2015): toy and reconstructed genomes to Arrow

        Convert the 3D XYZ models accompanying **“Assessing the limits of restraint-based
        3D modeling of genomes and genomic domains”**
        ([DOI 10.1093/nar/gkv221](https://doi.org/10.1093/nar/gkv221)).
        The original [3DGenomes dataset link](http://www.3DGenomes.org/datasets) is now
        unavailable, so this notebook uses its Internet Archive capture.

        There are **4,200 toy-genome models** and **168 reconstructed models**. Each model
        becomes one Arrow IPC file containing `x`, `y`, `z`, `chr`, `coord`, and the source
        `particle_id`. Coordinates are copied without scaling. The Chimera CMM files are
        duplicate representations of the reconstructed XYZ models and are not converted.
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

    # Set to a small integer for a trial; None converts all 4,368 XYZ structures.
    # Existing selected outputs are replaced atomically; unselected old outputs are kept.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    ARCHIVE_URL = (
        "https://web.archive.org/web/20170422031122id_/"
        "http://sgt.cnag.cat/3dg/datasets/files/20150115_Trussart_Dataset.zip"
    )
    ARCHIVE_SIZE = 67_132_324
    ZIP_PATH = DATA_DIR / "20150115_Trussart_Dataset.zip"
    ARCHIVE_ROOT = "20150115_Trussart_Dataset"

    mo.md(
        f"""
        ## Download the dataset

        Download `{ZIP_PATH.name}` ({ARCHIVE_SIZE / 1_000_000:.1f} MB) directly from the
        Wayback Machine into `data/`. A cached file with the expected byte size is reused;
        an interrupted download is never treated as complete. The ZIP expands to about
        367 MB, but the converter reads members directly and does not extract it.
        """
    )
    return ARCHIVE_ROOT, ARCHIVE_SIZE, ARCHIVE_URL, ZIP_PATH


@app.cell
def _():
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and run this cell again."
                )
            return "cached"

        temporary = destination.with_suffix(destination.suffix + ".part")
        request = Request(url, headers={"User-Agent": "trussart-2015-arrow-converter/1.0"})
        for attempt in range(1, 4):
            try:
                with urlopen(request, timeout=180) as response:
                    content_length = response.headers.get("Content-Length")
                    if content_length is not None and int(content_length) != expected_size:
                        raise ValueError(f"Unexpected Content-Length: {content_length}")
                    with temporary.open("wb") as output:
                        shutil.copyfileobj(response, output, length=1024 * 1024)
                if temporary.stat().st_size != expected_size:
                    raise ValueError("Downloaded file has an unexpected size")
                os.replace(temporary, destination)
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 3:
                    raise
                time.sleep(2 * attempt)
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(ARCHIVE_SIZE, ARCHIVE_URL, ZIP_PATH, download_file):
    download_status = download_file(ARCHIVE_URL, ZIP_PATH, ARCHIVE_SIZE)
    print(f"{ZIP_PATH.name}: {download_status} ({ZIP_PATH.stat().st_size:,} bytes)")
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Inventory and XYZ formats

        Ignore macOS resource-fork entries and select every real `.xyz` member. The two
        source layouts are:

        * **Reconstructed:** `particle_id  chromosome:start-end  x  y  z`, preceded by
          key/value header lines. Genomic starts and chromosome names come from these rows.
        * **Toy:** `particle_id  x  y  z`, with no genomic annotation in the file.

        The paper states that toy chromosomes were segmented into equal-length bins. Each
        toy folder has the same bead count as its matching reconstructed folder (626 for
        density 40, 402 for 75, and 202 for 150). For toy models, `chr` and `coord` therefore
        copy the matching reconstructed model's bin grid. This is an inference, not source
        annotation; every affected Arrow schema records the exact grid source. The XYZ row
        intervals—not the slightly inconsistent `START`/`END` header range—are authoritative.
        """
    )
    return


@app.cell
def _():
    import math
    import re

    def natural_sort_key(value):
        return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", value))

    def parse_xyz(text, member_name):
        is_reconstructed = "/Reconstructed_Models/" in member_name
        kind = "reconstructed" if is_reconstructed else "toy"
        columns = {
            name: []
            for name in ("x", "y", "z", "chr", "coord", "particle_id", "coord_end")
        }
        header = {}
        raw_header = []

        for line_number, raw_line in enumerate(text.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#"):
                raw_header.append(raw_line)
                match = re.match(r"#\s*([A-Z][A-Z ]*?)\s*:\s*(.*?)\s*$", line)
                if match:
                    header[match.group(1)] = match.group(2)
                continue

            fields = line.split()
            expected_fields = 5 if is_reconstructed else 4
            if len(fields) != expected_fields:
                raise ValueError(
                    f"{member_name}:{line_number}: expected {expected_fields} fields, "
                    f"got {len(fields)}"
                )
            try:
                particle_id = int(fields[0])
                xyz = [float(value) for value in fields[-3:]]
            except ValueError as error:
                raise ValueError(f"Cannot parse {member_name}:{line_number}") from error
            if not all(math.isfinite(value) for value in xyz):
                raise ValueError(f"Non-finite coordinate in {member_name}:{line_number}")

            if is_reconstructed:
                locus = re.fullmatch(r"([^:\s]+):(\d+)-(\d+)", fields[1])
                if locus is None:
                    raise ValueError(f"Bad locus in {member_name}:{line_number}: {fields[1]}")
                chrom = locus.group(1)
                start, end = int(locus.group(2)), int(locus.group(3))
                if end < start:
                    raise ValueError(f"Reversed interval in {member_name}:{line_number}")
            else:
                chrom, start, end = None, None, None

            columns["particle_id"].append(particle_id)
            for axis, value in zip(("x", "y", "z"), xyz):
                columns[axis].append(value)
            columns["chr"].append(chrom)
            columns["coord"].append(start)
            columns["coord_end"].append(end)

        if not columns["particle_id"]:
            raise ValueError(f"No beads in {member_name}")
        expected_ids = list(range(1, len(columns["particle_id"]) + 1))
        if columns["particle_id"] != expected_ids:
            raise ValueError(f"Particle IDs are not consecutive from 1 in {member_name}")

        if is_reconstructed:
            resolution = int(header["RESOLUTION"])
            for start, end in zip(columns["coord"], columns["coord_end"]):
                if end - start + 1 != resolution:
                    raise ValueError(f"Interval width differs from RESOLUTION in {member_name}")
            if set(columns["chr"]) != {header["CHROMOSOME"]}:
                raise ValueError(f"Row/header chromosome mismatch in {member_name}")

        return {
            "kind": kind,
            "columns": columns,
            "header": header,
            "raw_header": "\n".join(raw_header),
        }

    return natural_sort_key, parse_xyz


@app.cell
def _(ARCHIVE_ROOT, ZIP_PATH, natural_sort_key):
    from zipfile import ZipFile as _ZipFile

    with _ZipFile(ZIP_PATH) as _archive:
        source_members = sorted(
            (
                info.filename
                for info in _archive.infolist()
                if not info.is_dir()
                and info.filename.startswith(ARCHIVE_ROOT + "/")
                and not info.filename.startswith("__MACOSX/")
                and info.filename.endswith(".xyz")
            ),
            key=natural_sort_key,
        )

    reconstructed_count = sum("/Reconstructed_Models/" in name for name in source_members)
    toy_count = sum("/Toy_Models/" in name for name in source_members)
    inventory = {
        "toy_xyz": toy_count,
        "reconstructed_xyz": reconstructed_count,
        "total_xyz": len(source_members),
    }
    if inventory != {"toy_xyz": 4200, "reconstructed_xyz": 168, "total_xyz": 4368}:
        raise ValueError(f"Unexpected archive inventory: {inventory}")
    print(inventory)
    return inventory, source_members


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert to Arrow IPC

        File names retain all identifiers needed to distinguish models, for example
        `toy_res_150_TAD_set_0_model_1.arrow` and
        `reconstructed_150_TADlike_alpha_100_set0.arrow`. `MAX_STRUCTURES` limits the
        deterministic, naturally sorted input list.

        `x`, `y`, and `z` are float64; `coord` and `particle_id` are int64; `chr` is string.
        Schema metadata retains the original header, source ZIP member, architecture,
        linear density, variability set, alpha/model number where applicable, bin size, and
        whether genomic annotation was explicit or inferred.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_ROOT,
    MAX_STRUCTURES,
    OUT_DIR,
    ZIP_PATH,
    parse_xyz,
    source_members,
):
    import os as _os
    import re as _re
    from pathlib import PurePosixPath
    from zipfile import ZipFile

    import numpy as np
    import pyarrow as pa

    def make_metadata(member, parsed, resolution_folder, grid_source=None, inferred_resolution=None):
        relative = PurePosixPath(member).relative_to(ARCHIVE_ROOT)
        is_toy = parsed["kind"] == "toy"
        stem = PurePosixPath(member).stem
        set_match = _re.search(r"(?:set_|_set)(\d+)$", relative.parent.name if is_toy else stem)
        metadata = {
            "paper_doi": "10.1093/nar/gkv221",
            "source_archive": ZIP_PATH.name,
            "source_member": member,
            "model_kind": parsed["kind"],
            "architecture": "TAD-like" if resolution_folder.endswith("_TAD") else "non-TAD-like",
            "linear_density_bp_per_nm": resolution_folder.split("_")[1],
            "structural_variability_set": set_match.group(1) if set_match else "unknown",
            "bin_size_bp": parsed["header"].get("RESOLUTION", inferred_resolution or ""),
            "genomic_annotation": (
                "inferred equal-length bins; grid copied from " + grid_source
                if is_toy
                else "explicit chromosome:start-end labels in this XYZ file"
            ),
            "xyz_raw_header": parsed["raw_header"],
            "coordinates": "unmodified source values",
        }
        if is_toy:
            metadata["model_number"] = stem.removeprefix("model_")
            metadata["genomic_grid_source"] = grid_source or ""
        else:
            alpha = _re.search(r"_alpha_(\d+)_set\d+$", stem)
            if alpha is None:
                raise ValueError(f"No alpha identifier in {member}")
            metadata["alpha"] = alpha.group(1)
        for key, value in parsed["header"].items():
            metadata["xyz_header_" + key.lower().replace(" ", "_")] = value
        return metadata

    def write_arrow(path, columns, metadata):
        schema = pa.schema(
            [
                pa.field("x", pa.float64()),
                pa.field("y", pa.float64()),
                pa.field("z", pa.float64()),
                pa.field("chr", pa.string()),
                pa.field("coord", pa.int64()),
                pa.field("particle_id", pa.int64()),
            ],
            metadata={key.encode(): str(value).encode() for key, value in metadata.items()},
        )
        table = pa.Table.from_arrays(
            [
                pa.array(columns["x"], type=pa.float64()),
                pa.array(columns["y"], type=pa.float64()),
                pa.array(columns["z"], type=pa.float64()),
                pa.array(columns["chr"], type=pa.string()),
                pa.array(columns["coord"], type=pa.int64()),
                pa.array(columns["particle_id"], type=pa.int64()),
            ],
            schema=schema,
        )
        temporary = path.with_suffix(".arrow.part")
        try:
            with pa.OSFile(str(temporary), "wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            _os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return table

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    selected_members = source_members if MAX_STRUCTURES is None else source_members[:MAX_STRUCTURES]
    reference_grids = {}
    output_paths = []
    output_names = set()
    conversion_summary = []

    with ZipFile(ZIP_PATH) as archive:
        # Keep a separate grid for each density/architecture folder (six in total).
        for member in source_members:
            if "/Reconstructed_Models/" not in member:
                continue
            resolution_folder = PurePosixPath(member).relative_to(ARCHIVE_ROOT).parts[1]
            if resolution_folder in reference_grids:
                continue
            parsed = parse_xyz(archive.read(member).decode("utf-8"), member)
            reference_grids[resolution_folder] = {
                "member": member,
                "chr": parsed["columns"]["chr"],
                "coord": parsed["columns"]["coord"],
                "resolution": parsed["header"]["RESOLUTION"],
            }

        for index, member in enumerate(selected_members, start=1):
            relative = PurePosixPath(member).relative_to(ARCHIVE_ROOT)
            resolution_folder = relative.parts[1]
            parsed = parse_xyz(archive.read(member).decode("utf-8"), member)
            columns = parsed["columns"]
            grid_source = None
            inferred_resolution = None

            if parsed["kind"] == "toy":
                grid = reference_grids[resolution_folder]
                if len(columns["particle_id"]) != len(grid["coord"]):
                    raise ValueError(f"Toy/reference grid length mismatch for {member}")
                columns["chr"] = list(grid["chr"])
                columns["coord"] = list(grid["coord"])
                inferred_resolution = grid["resolution"]
                grid_source = grid["member"]
                output_name = "toy_" + "_".join(relative.parts[1:])[:-4] + ".arrow"
            else:
                output_name = "reconstructed_" + PurePosixPath(member).stem + ".arrow"

            if output_name in output_names:
                raise ValueError(f"Duplicate output name: {output_name}")
            output_names.add(output_name)
            output_path = OUT_DIR / output_name
            arrow_metadata = make_metadata(
                member, parsed, resolution_folder, grid_source, inferred_resolution
            )
            converted_table = write_arrow(output_path, columns, arrow_metadata)
            output_paths.append(output_path)
            conversion_summary.append(
                {
                    "file": output_path.name,
                    "kind": parsed["kind"],
                    "rows": converted_table.num_rows,
                    **{
                        f"{bound}_{axis}": float(
                            getattr(np, bound)(converted_table[axis].combine_chunks().to_numpy())
                        )
                        for axis in ("x", "y", "z")
                        for bound in ("min", "max")
                    },
                }
            )
            if index % 250 == 0 or index == len(selected_members):
                print(f"Converted {index:,}/{len(selected_members):,} structures")

    return conversion_summary, output_paths


@app.cell
def _(OUT_DIR, conversion_summary, mo, output_paths):
    mo.md(
        f"""
        ## Validate the outputs

        Read back all {len(output_paths):,} selected Arrow files from `{OUT_DIR.name}/`.
        Check the IPC schema, row counts, finite coordinates, non-null genomic fields, and
        source metadata. The report below also gives row counts and coordinate ranges.
        """
    )
    return


@app.cell
def _(conversion_summary, output_paths):
    import numpy as _np
    import pyarrow as _pa

    expected_types = {
        "x": _pa.float64(),
        "y": _pa.float64(),
        "z": _pa.float64(),
        "chr": _pa.string(),
        "coord": _pa.int64(),
        "particle_id": _pa.int64(),
    }
    expected_rows = {item["file"]: item["rows"] for item in conversion_summary}
    kind_by_file = {item["file"]: item["kind"] for item in conversion_summary}
    rows_by_kind = {}
    samples = {}
    coordinate_ranges = {
        axis: [float("inf"), float("-inf")] for axis in ("x", "y", "z")
    }

    for path in output_paths:
        with _pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        for name, expected_type in expected_types.items():
            if table.schema.field(name).type != expected_type:
                raise ValueError(f"Wrong type for {name} in {path.name}")
        if table.num_rows != expected_rows[path.name]:
            raise ValueError(f"Row-count mismatch in {path.name}")
        if table["chr"].null_count or table["coord"].null_count:
            raise ValueError(f"Null genomic annotation in {path.name}")
        if table["particle_id"][0].as_py() != 1:
            raise ValueError(f"Bad particle IDs in {path.name}")
        if table["particle_id"][-1].as_py() != table.num_rows:
            raise ValueError(f"Bad particle IDs in {path.name}")

        for axis in ("x", "y", "z"):
            values = table[axis].combine_chunks().to_numpy()
            if not _np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} coordinate in {path.name}")
            coordinate_ranges[axis][0] = min(coordinate_ranges[axis][0], float(values.min()))
            coordinate_ranges[axis][1] = max(coordinate_ranges[axis][1], float(values.max()))

        kind = kind_by_file[path.name]
        rows_by_kind[kind] = rows_by_kind.get(kind, 0) + table.num_rows
        metadata = {key.decode(): value.decode() for key, value in table.schema.metadata.items()}
        if metadata["model_kind"] != kind or metadata["paper_doi"] != "10.1093/nar/gkv221":
            raise ValueError(f"Source metadata mismatch in {path.name}")
        expected_annotation = "inferred equal-length bins" if kind == "toy" else "explicit chromosome:start-end"
        if not metadata["genomic_annotation"].startswith(expected_annotation):
            raise ValueError(f"Genomic provenance mismatch in {path.name}")
        if kind not in samples:
            samples[kind] = {
                "file": path.name,
                "rows": table.slice(0, 3).to_pylist(),
                "genomic_annotation": metadata["genomic_annotation"],
            }

    validation_report = {
        "files": len(output_paths),
        "total_rows": sum(rows_by_kind.values()),
        "rows_by_kind": rows_by_kind,
        "structure_row_counts": {
            kind: sorted({item["rows"] for item in conversion_summary if item["kind"] == kind})
            for kind in rows_by_kind
        },
        "coordinate_ranges": {
            axis: {"min": bounds[0], "max": bounds[1]}
            for axis, bounds in coordinate_ranges.items()
        },
        "chr_and_coord_filled": True,
        "samples": samples,
    }
    print(validation_report)
    validation_report
    return (validation_report,)


if __name__ == "__main__":
    app.run()
