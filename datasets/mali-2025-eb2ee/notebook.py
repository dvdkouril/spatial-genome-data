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
        # Mali et al. (2025): Drosophila chromosome-X snapshots to Arrow

        Convert the VTF conformations in
        [Onufriev-Lab/hi-c_model_validation](https://github.com/Onufriev-Lab/hi-c_model_validation)
        accompanying **“Quantifying conformational heterogeneity of 3D genome organization
        in fruit fly”** ([DOI: 10.1371/journal.pone.0326927](https://doi.org/10.1371/journal.pone.0326927)).
        Each output is one structure in Apache Arrow IPC format, readable by uchimata.

        These are TAD-resolution Langevin-dynamics conformations originally modeled by
        Tolokh et al. (2023). Every bead represents two paired homologous TADs in the
        euchromatic part of female *Drosophila melanogaster* chromosome X. Coordinates
        are copied unchanged; no centering, scaling, or resolution up-conversion is done.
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

    # Set to a small integer for a trial; None converts all 170 deposited snapshots.
    MAX_STRUCTURES = None

    REPOSITORY = "Onufriev-Lab/hi-c_model_validation"
    SOURCE_COMMIT = "ff95c3f31a62293c1287e5f83fa819885b2d8ee9"
    VTF_PREFIX = "Conformations_Tolokh_2023/"
    EXPECTED_X_BEADS = 184  # Specified in the paper's Methods.
    return (
        BASE_DIR,
        DATA_DIR,
        EXPECTED_X_BEADS,
        MAX_STRUCTURES,
        OUT_DIR,
        REPOSITORY,
        SOURCE_COMMIT,
        VTF_PREFIX,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Inventory and download

        A pinned Git commit makes discovery reproducible. The GitHub tree supplies exact
        byte sizes, which are also used to reject incomplete cached downloads. Only the
        repository README and selected VTFs are downloaded (about **4.16 MB** for all
        structures), preserving their paths under `data/`; the MP4, figures, and analysis
        result CSVs are not needed. Existing complete files are skipped.

        The Methods describes ten sets of 18 sampled conformations, but this deposit has
        **170** VTFs: sets 1, 3, 5, and 6 contain 17 each, sets 9 and 10 contain
        15 each, and the other sets contain 18. The notebook converts exactly the
        files present.
        """
    )
    return


@app.cell
def _(REPOSITORY):
    import os
    import shutil
    from urllib.parse import quote
    from urllib.request import Request, urlopen

    def fetch_bytes(url):
        request = Request(url, headers={"User-Agent": "mali-2025-arrow-converter/1.0"})
        with urlopen(request, timeout=60) as response:
            return response.read()

    def download_source(source_path, expected_size, data_dir, commit):
        """Download one pinned repository file atomically, or reuse a complete copy."""
        destination = data_dir / source_path
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {destination.stat().st_size} bytes; "
                    f"expected {expected_size}. Delete it and rerun this cell."
                )
            return {"file": source_path, "bytes": expected_size, "status": "cached"}

        destination.parent.mkdir(parents=True, exist_ok=True)
        url = (
            f"https://raw.githubusercontent.com/{REPOSITORY}/{commit}/"
            f"{quote(source_path)}"
        )
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(
                Request(url, headers={"User-Agent": "mali-2025-arrow-converter/1.0"}),
                timeout=60,
            ) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {source_path} has {actual_size} bytes; "
                    f"expected {expected_size}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {"file": source_path, "bytes": expected_size, "status": "downloaded"}

    return download_source, fetch_bytes


@app.cell
def _(
    DATA_DIR,
    MAX_STRUCTURES,
    REPOSITORY,
    SOURCE_COMMIT,
    VTF_PREFIX,
    fetch_bytes,
):
    import json
    import re

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    manifest_path = DATA_DIR / f"github-tree-{SOURCE_COMMIT[:12]}.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        tree_url = (
            f"https://api.github.com/repos/{REPOSITORY}/git/trees/"
            f"{SOURCE_COMMIT}?recursive=1"
        )
        manifest = json.loads(fetch_bytes(tree_url))
        temporary = manifest_path.with_suffix(".json.part")
        temporary.write_text(json.dumps(manifest), encoding="utf-8")
        temporary.replace(manifest_path)

    if manifest.get("truncated"):
        raise ValueError("GitHub returned a truncated repository tree")

    def natural_key(path):
        return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path)]

    all_structures = sorted(
        [
            {"path": entry["path"], "bytes": entry["size"]}
            for entry in manifest["tree"]
            if entry["type"] == "blob"
            and entry["path"].startswith(VTF_PREFIX)
            and entry["path"].endswith(".vtf")
        ],
        key=lambda record: natural_key(record["path"]),
    )
    if not all_structures:
        raise ValueError("No VTF structures found at the pinned commit")
    if any(record["bytes"] > 5_000_000_000 for record in all_structures):
        raise ValueError("A source structure exceeds the 5 GB per-file limit")

    selected_structures = (
        all_structures if MAX_STRUCTURES is None else all_structures[:MAX_STRUCTURES]
    )
    readme_record = next(
        entry
        for entry in manifest["tree"]
        if entry["type"] == "blob" and entry["path"] == "README.md"
    )
    download_jobs = [{"path": "README.md", "bytes": readme_record["size"]}] + selected_structures
    return all_structures, download_jobs, json, re, selected_structures


@app.cell
def _(DATA_DIR, SOURCE_COMMIT, download_jobs, download_source):
    from concurrent.futures import ThreadPoolExecutor

    # Eight workers avoid spending most of the download time on per-file HTTP latency.
    with ThreadPoolExecutor(max_workers=8) as pool:
        download_status = list(
            pool.map(
                lambda record: download_source(
                    record["path"], record["bytes"], DATA_DIR, SOURCE_COMMIT
                ),
                download_jobs,
            )
        )
    return (download_status,)


@app.cell
def _(MAX_STRUCTURES, all_structures, download_status, mo, selected_structures):
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(all_structures)}** VTF structures; selected "
                f"**{len(selected_structures)}** (`MAX_STRUCTURES={MAX_STRUCTURES!r}`). "
                f"The full VTF download is **{sum(r['bytes'] for r in all_structures):,} bytes**. "
                f"This run newly downloaded **{sum(r['status'] == 'downloaded' for r in download_status)}** "
                "files (including the README)."
            ),
            mo.ui.table(download_status),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse the VTF coordinates and genomic annotation

        `timestep ordered` introduces the sole coordinate block. Each data row is
        `x y z`, and its zero-based row number is the local VTF bead ID. The grouped
        `atom` declarations are checked against the expected IDs 0–183. Legacy `bond`
        records are ignored: some refer to a whole-nucleus atom beyond this extracted
        chromosome's local IDs.

        Every output contains `x`, `y`, `z` (float64), `chr` (string, always `X`), and
        `bead_id` (int64). **`coord` is deliberately omitted.** The README's
        `118020 = chromosome_length / number_of_TADs` is an average bin size used for
        genomic-distance analysis, not a table of exact TAD boundaries or a chromosome
        offset. Neither this deposit nor the paper supplies exact starts or identifies
        the genome assembly, so `bead_id * 118020` would be an unjustified coordinate.
        The 184-row file size outlier is still complete; its numbers simply have shorter
        decimal representations.

        Source, set, frame, bead semantics, and unit caveats are stored in Arrow schema
        metadata. The papers express model lengths in micrometres, but the VTF files do
        not explicitly declare coordinate units, so their values remain unscaled.
        """
    )
    return


@app.cell
def _(EXPECTED_X_BEADS, SOURCE_COMMIT, re):
    import math
    from pathlib import PurePosixPath

    import pyarrow as pa

    def read_vtf(path):
        lines = path.read_text(encoding="utf-8").splitlines()
        timestep_rows = [
            index for index, line in enumerate(lines) if line.strip() == "timestep ordered"
        ]
        if len(timestep_rows) != 1:
            raise ValueError(f"{path.name}: expected one ordered timestep, found {len(timestep_rows)}")

        declared_ids = set()
        for line in lines[: timestep_rows[0]]:
            stripped = line.strip()
            if not stripped.startswith("atom "):
                continue
            match = re.match(r"^atom\s+([0-9,]+)\s+radius\s+", stripped)
            if match is None:
                raise ValueError(f"{path.name}: unsupported atom declaration: {stripped!r}")
            declared_ids.update(int(value) for value in match.group(1).split(","))
        expected_ids = set(range(EXPECTED_X_BEADS))
        if declared_ids != expected_ids:
            raise ValueError(
                f"{path.name}: declared atom IDs do not match 0..{EXPECTED_X_BEADS - 1}"
            )

        coordinates = []
        for row_number, line in enumerate(lines[timestep_rows[0] + 1 :]):
            fields = line.split()
            if len(fields) != 3:
                raise ValueError(f"{path.name}: malformed coordinate row {row_number}: {line!r}")
            xyz = tuple(float(value) for value in fields)
            if not all(math.isfinite(value) for value in xyz):
                raise ValueError(f"{path.name}: non-finite coordinate at row {row_number}")
            coordinates.append(xyz)
        if len(coordinates) != EXPECTED_X_BEADS:
            raise ValueError(
                f"{path.name}: expected {EXPECTED_X_BEADS} coordinates, found {len(coordinates)}"
            )
        return coordinates

    def convert_structure(record, data_dir, out_dir):
        source_path = record["path"]
        coordinates = read_vtf(data_dir / source_path)
        source = PurePosixPath(source_path)
        model_id = source.stem
        set_name = source.parent.name
        frame_match = re.match(r"frame_(\d+)", model_id)
        if frame_match is None:
            raise ValueError(f"Cannot parse frame number from {source.name}")

        metadata = {
            b"paper_doi": b"10.1371/journal.pone.0326927",
            b"source_repository": b"https://github.com/Onufriev-Lab/hi-c_model_validation",
            b"source_commit": SOURCE_COMMIT.encode(),
            b"source_path": source_path.encode(),
            b"model_id": model_id.encode(),
            b"set": set_name.encode(),
            b"frame": frame_match.group(1).encode(),
            b"chromosome": b"X",
            b"bead_id": b"zero-based local chromosome-X TAD index from the VTF coordinate row",
            b"bead_identity": b"two paired homologous TADs; individual exact genomic boundaries unavailable",
            b"coordinate_units": b"not declared in VTF; published model lengths use micrometres; values unscaled",
            b"genomic_positions": b"coord omitted: average 118020 bp TAD size is not an exact locus map",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("bead_id", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array([row[axis] for row in coordinates], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array(["X"] * len(coordinates), type=pa.string()),
                pa.array(range(len(coordinates)), type=pa.int64()),
            ],
            schema=schema,
        )
        output_name = f"{set_name}__{model_id}.arrow"
        destination = out_dir / output_name
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": output_name,
            "source": source_path,
            "set": set_name,
            "frame": int(frame_match.group(1)),
            "rows": table.num_rows,
            "arrow_file": destination,
        }

    return convert_structure, math, pa, read_vtf


@app.cell
def _(DATA_DIR, OUT_DIR, convert_structure, selected_structures):
    conversions = [
        convert_structure(record, DATA_DIR, OUT_DIR) for record in selected_structures
    ]
    if len({record["file"] for record in conversions}) != len(conversions):
        raise ValueError("Output names collide")
    conversions
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate and inspect the Arrow files

        Read every output back with Arrow IPC, check the column types, chromosome values,
        bead ordering, finite coordinates, source metadata, and expected row count, then
        report coordinate ranges. A five-bead sample is shown below the summary.
        """
    )
    return


@app.cell
def _(EXPECTED_X_BEADS, SOURCE_COMMIT, conversions, math, pa):
    import numpy as np

    validation = []
    global_min = {axis: math.inf for axis in ("x", "y", "z")}
    global_max = {axis: -math.inf for axis in ("x", "y", "z")}
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "bead_id": pa.int64(),
    }

    for record in conversions:
        path = record["arrow_file"]
        with pa.ipc.open_file(path) as _reader:
            table = _reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: wrong type for {column}")
        if table.num_rows != EXPECTED_X_BEADS or table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: incorrect row count")
        if "coord" in table.column_names:
            raise ValueError(f"{path.name}: unsupported genomic coordinates were added")
        if set(table["chr"].to_pylist()) != {"X"}:
            raise ValueError(f"{path.name}: chromosome is not consistently X")
        if table["bead_id"].to_pylist() != list(range(EXPECTED_X_BEADS)):
            raise ValueError(f"{path.name}: bead IDs are not ordered 0..183")
        metadata = table.schema.metadata
        if metadata[b"source_commit"] != SOURCE_COMMIT.encode():
            raise ValueError(f"{path.name}: wrong source commit")
        if metadata[b"source_path"] != record["source"].encode():
            raise ValueError(f"{path.name}: wrong source path")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} values")
            ranges[column] = (float(values.min()), float(values.max()))
            global_min[column] = min(global_min[column], ranges[column][0])
            global_max[column] = max(global_max[column], ranges[column][1])
        validation.append(
            {
                "file": path.name,
                "set": record["set"],
                "rows": table.num_rows,
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "bytes": path.stat().st_size,
            }
        )

    global_ranges = {
        axis: (global_min[axis], global_max[axis]) for axis in ("x", "y", "z")
    }
    return global_ranges, np, validation


@app.cell
def _(conversions, global_ranges, mo, validation):
    row_counts = sorted({record["rows"] for record in validation})
    mo.vstack(
        [
            mo.md(
                f"Converted and validated **{len(conversions)}** Arrow files, with "
                f"**{sum(record['rows'] for record in conversions):,} beads** total. "
                f"Rows per structure: **{row_counts}**. Global ranges: "
                + "; ".join(
                    f"**{axis} = [{limits[0]:.6g}, {limits[1]:.6g}]**"
                    for axis, limits in global_ranges.items()
                )
                + ". `chr=X` is filled; `coord` is absent."
            ),
            mo.ui.table(validation),
        ]
    )
    return


@app.cell
def _(conversions, mo, pa):
    if conversions:
        with pa.ipc.open_file(conversions[0]["arrow_file"]) as _reader:
            sample_table = _reader.read_all().slice(0, 5)
        sample_view = mo.vstack(
            [
                mo.md(f"First five rows of `{conversions[0]['file']}`:"),
                mo.ui.table(sample_table.to_pylist()),
            ]
        )
    else:
        sample_view = mo.md(
            "No structures selected; set `MAX_STRUCTURES` to a positive integer or `None`."
        )
    sample_view
    return


if __name__ == "__main__":
    app.run()
