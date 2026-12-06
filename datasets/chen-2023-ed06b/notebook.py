# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "numpy", "pyarrow"]
# ///

import marimo

app = marimo.App()


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        """
        # Chen et al. (2023): SOX9 chromatin traces to Arrow

        This notebook downloads the two **FOF-CT v0.1 DNA-spot/trace core tables**
        from [4DN experiment set 4DNESNIOLISN](https://data.4dnucleome.org/experiment-set-replicates/4DNESNIOLISN)
        and writes one Arrow IPC file per single-chromatin trace for use with uchimata.

        The data are ORCA/multiplexed-FISH measurements from human H9-derived cranial
        neural crest cells with a CTCF-site deletion at E1.35. The coordinates are kept
        in their published **nanometer** units. `Chrom` and `Chrom_Start` become `chr`
        and `coord`; positions use the GRCh38 assembly.
        """
    )
    return


@app.cell
def _():
    import csv
    import hashlib
    import json
    import math
    import re
    from pathlib import Path
    from urllib.request import Request, urlopen

    import numpy as np
    import pyarrow as pa

    return Path, Request, csv, hashlib, json, math, np, pa, re, urlopen


@app.cell
def _(Path):
    # Paths are relative to this notebook, not the shell's current directory.
    ROOT = Path(__file__).resolve().parent
    DATA_DIR = ROOT / "data"
    OUT_DIR = ROOT / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Set to a positive integer for a quick run; None converts every trace.
    MAX_STRUCTURES = None

    return DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _():
    # Core-file accession, public S3 URL, size, and checksum verified from the 4DN API.
    # The spot-quality, BED, and FASTA companions are not needed for these columns.
    CORE_FILES = [
        {
            "accession": "4DNFIKB7G5HE",
            "replicate": "Biorep 1, Techrep 1",
            "url": "https://4dn-open-data-public.s3.amazonaws.com/fourfront-webprod/wfoutput/7dafd951-42df-405f-89f5-dff2e9bdb8d8/4DNFIKB7G5HE.csv",
            "file_size": 6151719,
            "md5sum": "61e88dc12d19151e9615119fdf90b27b",
        },
        {
            "accession": "4DNFI93ME446",
            "replicate": "Biorep 2, Techrep 1",
            "url": "https://4dn-open-data-public.s3.amazonaws.com/fourfront-webprod/wfoutput/a6d2b1c8-497b-4f1d-84c9-3dd58857f3a7/4DNFI93ME446.csv",
            "file_size": 6843167,
            "md5sum": "c01e5a4a126fa9d1af0ce89b296f9a9b",
        },
    ]
    return (CORE_FILES,)


@app.cell
def _(CORE_FILES, MAX_STRUCTURES, mo):
    mo.md(
        f"""
        ## 1. Download the core tables

        The two CSV files total **12.99 MB** (decimal). Downloads go into `data/`, are
        atomic, and are checked against the published size and MD5 checksum. Existing,
        verified files are skipped.

        - **{CORE_FILES[0]['accession']}** — {CORE_FILES[0]['replicate']}, {CORE_FILES[0]['file_size']:,} bytes
        - **{CORE_FILES[1]['accession']}** — {CORE_FILES[1]['replicate']}, {CORE_FILES[1]['file_size']:,} bytes

        `MAX_STRUCTURES` is currently **{MAX_STRUCTURES}**; the limit applies across
        both replicates, rather than separately to each file.
        """
    )
    return


@app.cell
def _(CORE_FILES, DATA_DIR, Path, Request, hashlib, urlopen):
    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as handle:
            while chunk := handle.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()


    def download_core_file(record):
        destination = DATA_DIR / f"{record['accession']}.csv"
        if destination.exists():
            if destination.stat().st_size != record["file_size"]:
                raise ValueError(f"Unexpected size for existing {destination}")
            if file_md5(destination) != record["md5sum"]:
                raise ValueError(f"Checksum mismatch for existing {destination}")
            print(f"Verified existing {destination.name}; skipping download")
            return destination

        if record["file_size"] > 5 * 1024**3:
            raise ValueError(f"Refusing to download a file larger than 5 GiB: {destination}")

        temporary = destination.with_suffix(".csv.part")
        request = Request(record["url"], headers={"User-Agent": "4DN-FOFCT-to-Arrow/1.0"})
        print(f"Downloading {record['accession']} ({record['file_size']:,} bytes)")
        digest = hashlib.md5()
        downloaded = 0
        with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                if downloaded > 5 * 1024**3:
                    raise ValueError(f"Download exceeded 5 GiB: {destination}")
        if downloaded != record["file_size"]:
            raise ValueError(f"Expected {record['file_size']} bytes, got {downloaded}")
        if digest.hexdigest() != record["md5sum"]:
            raise ValueError(f"Checksum mismatch for downloaded {destination}")
        temporary.replace(destination)
        return destination


    core_paths = [download_core_file(record) for record in CORE_FILES]
    return (core_paths,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 2. Read FOF-CT traces

        Metadata lines start with `#`; the `##columns=(...)` line supplies the CSV
        header. Rows are grouped by `Trace_ID`. Source row order is retained within a
        trace, and absent localizations are left absent—no positions are imputed.
        `Spot_ID`, `Chrom_End`, and quality measurements are not part of the requested
        Arrow schema.
        """
    )
    return


@app.cell
def _(csv, math):
    REQUIRED_COLUMNS = {"Trace_ID", "X", "Y", "Z", "Chrom", "Chrom_Start"}


    def read_fof_ct(path):
        metadata = []
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for line in handle:
                if not line.startswith("#"):
                    break
                metadata.append(line.strip())

        column_line = next(
            (line for line in metadata if line.startswith("##columns=(")), None
        )
        if column_line is None or not column_line.endswith(")"):
            raise ValueError(f"No valid ##columns header in {path}")
        columns = column_line.removeprefix("##columns=(").removesuffix(")").split(",")
        missing = REQUIRED_COLUMNS.difference(columns)
        if missing:
            raise ValueError(f"Missing FOF-CT columns {sorted(missing)} in {path}")

        traces = {}
        with path.open(encoding="utf-8-sig", newline="") as handle:
            data_lines = (
                line for line in handle if line.strip() and not line.startswith("#")
            )
            reader = csv.DictReader(data_lines, fieldnames=columns)
            for row in reader:
                xyz = [float(row[axis]) for axis in ("X", "Y", "Z")]
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"Non-finite coordinate in {path}: {row}")
                trace_id = row["Trace_ID"]
                traces.setdefault(trace_id, []).append(
                    (*xyz, row["Chrom"], int(row["Chrom_Start"]))
                )
        if not traces:
            raise ValueError(f"No trace rows found in {path}")
        return metadata, traces


    return (read_fof_ct,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 3. Write and validate one Arrow IPC file per trace

        Every output has exactly `x`, `y`, `z` (`float64`), `chr` (`string`), and
        `coord` (`int64`). File names include the source accession and original trace
        ID. Existing `.arrow` files in `out/` are replaced so that a limited run cannot
        be confused with an earlier full run. Finally, every new file is read back to
        check its schema, row count, and coordinate bounds.
        """
    )
    return


@app.cell
def _(CORE_FILES, MAX_STRUCTURES, OUT_DIR, core_paths, math, np, pa, re, read_fof_ct):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    ARROW_SCHEMA = pa.schema(
        [
            ("x", pa.float64()),
            ("y", pa.float64()),
            ("z", pa.float64()),
            ("chr", pa.string()),
            ("coord", pa.int64()),
        ]
    )


    def trace_table(rows):
        return pa.Table.from_arrays(
            [
                np.asarray([row[0] for row in rows], dtype=np.float64),
                np.asarray([row[1] for row in rows], dtype=np.float64),
                np.asarray([row[2] for row in rows], dtype=np.float64),
                pa.array([row[3] for row in rows], type=pa.string()),
                np.asarray([row[4] for row in rows], dtype=np.int64),
            ],
            schema=ARROW_SCHEMA,
        )


    def safe_trace_id(trace_id):
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", trace_id).strip("._")
        return safe or "unknown"


    def update_bounds(bounds, rows):
        for axis_index, axis in enumerate(("x", "y", "z")):
            values = [row[axis_index] for row in rows]
            bounds[f"{axis}_min_nm"] = min(bounds[f"{axis}_min_nm"], min(values))
            bounds[f"{axis}_max_nm"] = max(bounds[f"{axis}_max_nm"], max(values))


    for old_output in OUT_DIR.glob("*.arrow"):
        old_output.unlink()

    converted = []
    source_summary = []
    for record, source_path in zip(CORE_FILES, core_paths, strict=True):
        if MAX_STRUCTURES is not None and len(converted) >= MAX_STRUCTURES:
            break
        _, traces = read_fof_ct(source_path)
        source_rows = 0
        source_sizes = []
        bounds = {f"{axis}_{edge}_nm": value for axis in "xyz" for edge, value in (("min", math.inf), ("max", -math.inf))}
        for trace_id, rows in traces.items():
            if MAX_STRUCTURES is not None and len(converted) >= MAX_STRUCTURES:
                break
            output_path = OUT_DIR / f"{record['accession']}_trace_{safe_trace_id(trace_id)}.arrow"
            if output_path in [item["path"] for item in converted]:
                raise ValueError(f"Output filename collision: {output_path}")
            table = trace_table(rows)
            with pa.OSFile(str(output_path), "wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            converted.append(
                {"path": output_path, "trace_id": trace_id, "rows": len(rows)}
            )
            source_rows += len(rows)
            source_sizes.append(len(rows))
            update_bounds(bounds, rows)
        source_summary.append(
            {
                "source": source_path.name,
                "replicate": record["replicate"],
                "structures_written": len(source_sizes),
                "spots_written": source_rows,
                "min_spots_per_structure": min(source_sizes),
                "max_spots_per_structure": max(source_sizes),
                **bounds,
            }
        )
        print(
            f"{source_path.name}: wrote {len(source_sizes):,} traces "
            f"containing {source_rows:,} spots"
        )
    return ARROW_SCHEMA, converted, source_summary


@app.cell
def _(ARROW_SCHEMA, OUT_DIR, converted, math, pa):
    def verify_outputs():
        actual_paths = sorted(OUT_DIR.glob("*.arrow"))
        expected_paths = sorted(item["path"] for item in converted)
        if actual_paths != expected_paths:
            raise ValueError("Output directory contents do not match this run")

        bounds = {axis: [math.inf, -math.inf] for axis in "xyz"}
        chromosomes = set()
        coord_min, coord_max = math.inf, -math.inf
        total_rows = 0
        for item in converted:
            with pa.ipc.open_file(str(item["path"])) as reader:
                table = reader.read_all()
            if table.schema != ARROW_SCHEMA:
                raise ValueError(f"Unexpected schema in {item['path']}")
            if table.num_rows != item["rows"]:
                raise ValueError(f"Row-count mismatch in {item['path']}")
            total_rows += table.num_rows
            for axis in "xyz":
                values = table[axis].to_numpy(zero_copy_only=False)
                bounds[axis][0] = min(bounds[axis][0], float(values.min()))
                bounds[axis][1] = max(bounds[axis][1], float(values.max()))
            chromosomes.update(table["chr"].to_pylist())
            coordinates = table["coord"].to_numpy(zero_copy_only=False)
            coord_min = min(coord_min, int(coordinates.min()))
            coord_max = max(coord_max, int(coordinates.max()))

        return {
            "arrow_files": len(converted),
            "total_spots": total_rows,
            "rows_per_structure": {
                "min": min(item["rows"] for item in converted),
                "max": max(item["rows"] for item in converted),
            },
            "coordinate_ranges_nm": bounds,
            "chromosomes": sorted(chromosomes),
            "coord_range_bp": [coord_min, coord_max],
        }


    verification = verify_outputs()
    with pa.ipc.open_file(str(converted[0]["path"])) as reader:
        first_structure_preview = reader.read_all().slice(0, 5).to_pylist()
    return first_structure_preview, verification


@app.cell
def _(converted, json, mo, source_summary, verification, first_structure_preview):
    print(json.dumps({"sources": source_summary, "verification": verification}, indent=2))
    print(f"\nFirst five rows of {converted[0]['path'].name}:")
    print(json.dumps(first_structure_preview, indent=2))
    mo.md(
        f"""
        ### Conversion complete

        Wrote and read back **{verification['arrow_files']:,} Arrow structures**
        containing **{verification['total_spots']:,} spots**. The printed summary above
        reports the per-replicate counts and exact coordinate ranges; the preview shows
        the first five rows of the first structure.
        """
    )
    return


if __name__ == "__main__":
    app.run()
