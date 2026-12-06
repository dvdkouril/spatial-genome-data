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
        # Tark-Dame et al. polymer snapshots → Arrow

        Convert the simulated chromatin conformations deposited for
        **“Depletion of the Chromatin Looping Proteins CTCF and Cohesin Causes
        Chromatin Compaction: Insight into Chromatin Folding by Polymer
        Modelling”** (Tark-Dame et al., 2014,
        [10.1371/journal.pcbi.1003877](https://doi.org/10.1371/journal.pcbi.1003877)).

        The source is the paper's [UvA DARE record](https://dare.uva.nl/id/080af7e8-199b-4720-a057-fde8c1bfa0b7).
        Three tar archives contain **61,210 single-chain, 1,050-monomer lattice
        configurations**: production simulations and their initialization steps.
        Each `.conf` member becomes one Arrow IPC file in `out/`.
        """
    )
    return (mo,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Source files and conversion limit

        The downloads total 463.9 MB (442.4 MiB). Existing files with the expected
        size are reused. `MAX_STRUCTURES` is a limit across the whole deposit, in
        the archives' storage order (`globules_9`, then `8`, then `7`); `None`
        converts everything. A small limit can select initialization snapshots,
        because those precede production snapshots in `globules_9`.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc

    BASE_DIR = Path(__file__).parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Set to a small positive integer for a quick trial; None means all 61,210.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    README_SOURCE = {
        "filename": "README.txt",
        "url": "https://pure.uva.nl/ws/files/45270322/152010_README.txt",
        "size": 2_437,
    }
    ARCHIVES = (
        {
            "filename": "globules_9.tar.gz",
            "url": "https://pure.uva.nl/ws/files/45270326/149918_globules_9.tar.gz",
            "size": 60_805_049,
            "sha256": "11259d490c74899213160ca725945096e885fd4681e01e50ccbacb9d106f7480",
            "structures": 8_088,
            "model": "short-range looping series (p_long = 0)",
        },
        {
            "filename": "globules_8.tar.gz",
            "url": "https://pure.uva.nl/ws/files/45270328/149974_globules_8.tar.gz",
            "size": 256_704_435,
            "sha256": "9925536002c2bfbab05abc0430c115fd02e28d6e4d5b8409bfed5c57d479fdc2",
            "structures": 31_042,
            "model": "adapted Dynamic Loop model",
        },
        {
            "filename": "globules_7.tar.gz",
            "url": "https://pure.uva.nl/ws/files/45270338/150050_globules_7.tar.gz",
            "size": 146_367_849,
            "sha256": "5fbb09b62f183789f803f01a095f8a9c125c6d51c67d483387e97e41246f21be",
            "structures": 22_080,
            "model": "domain-adapted Dynamic Loop model",
        },
    )
    TOTAL_STRUCTURES = sum(source["structures"] for source in ARCHIVES)
    return (
        ARCHIVES,
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        README_SOURCE,
        TOTAL_STRUCTURES,
        ipc,
        np,
        pa,
    )


@app.cell
def _(
    ARCHIVES,
    DATA_DIR,
    MAX_DOWNLOAD_BYTES,
    MAX_STRUCTURES,
    README_SOURCE,
):
    import hashlib
    import time
    import urllib.request

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    # Do not download later archives when a small limit does not reach them.
    selected_archives = []
    if MAX_STRUCTURES is None:
        selected_archives = list(ARCHIVES)
    else:
        download_remaining = MAX_STRUCTURES
        for archive_to_download in ARCHIVES:
            if download_remaining <= 0:
                break
            selected_archives.append(archive_to_download)
            download_remaining -= archive_to_download["structures"]

    def file_sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(4 * 1024**2):
                digest.update(chunk)
        return digest.hexdigest()

    def download_file(source):
        filename = source["filename"]
        expected_size = source["size"]
        if expected_size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing {filename}: expected size exceeds 5 GiB")
        destination = DATA_DIR / filename
        if destination.exists():
            actual_size = destination.stat().st_size
            expected_hash = source.get("sha256")
            hash_matches = expected_hash is None or file_sha256(destination) == expected_hash
            if actual_size == expected_size and hash_matches:
                print(f"Already downloaded: {filename} ({actual_size:,} bytes)")
                return destination
            print(f"Replacing incomplete or changed file: {filename}")
            destination.unlink()

        partial = destination.with_name(destination.name + ".part")
        request = urllib.request.Request(
            source["url"], headers={"User-Agent": "tarkdame-arrow-converter/1.0"}
        )
        for attempt in range(1, 4):
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    content_length = response.headers.get("Content-Length")
                    if content_length is not None and int(content_length) > MAX_DOWNLOAD_BYTES:
                        raise ValueError(f"Refusing {filename}: remote file exceeds 5 GiB")
                    with partial.open("wb") as output:
                        while chunk := response.read(1024**2):
                            output.write(chunk)
                actual_size = partial.stat().st_size
                if actual_size != expected_size:
                    raise OSError(
                        f"Size mismatch for {filename}: {actual_size:,} != {expected_size:,}"
                    )
                expected_hash = source.get("sha256")
                if expected_hash is not None and file_sha256(partial) != expected_hash:
                    raise OSError(f"SHA-256 mismatch for {filename}")
                partial.replace(destination)
                print(f"Downloaded: {filename} ({actual_size:,} bytes)")
                return destination
            except Exception:
                partial.unlink(missing_ok=True)
                if attempt == 3:
                    raise
                print(f"Download attempt {attempt} failed for {filename}; retrying")
                time.sleep(attempt)
        raise AssertionError("unreachable")

    readme_path = download_file(README_SOURCE)
    archive_paths = [download_file(source) for source in selected_archives]
    expected_download = README_SOURCE["size"] + sum(
        selected_source["size"] for selected_source in selected_archives
    )
    print(
        f"Selected {len(selected_archives)} archive(s); "
        f"cached/download size is {expected_download / 1024**2:.1f} MiB at most."
    )
    return archive_paths, readme_path, selected_archives


@app.cell
def _(mo, readme_path):
    # Show the authors' format description, excluding the unrelated FISH section.
    readme_text = readme_path.read_text(encoding="utf-8")
    simulation_readme = readme_text.split("README FOR FISH DATA FILES")[0]
    mo.md(
        """
        ## Authors' `.conf` format description

        The downloaded README defines the headers and five body columns. The
        header also contains transient loop-bond pairs; they are not needed to
        draw the polymer backbone and are not exported as genomic positions.
        """
        + "\n```text\n"
        + simulation_readme.strip()
        + "\n```"
    )
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Parse structures and preserve provenance

        A streaming tar reader avoids extracting the archives. After the
        `chain monomer x y z` header, five numeric columns are decoded in their
        original row order. The chain and monomer indices are validated but are
        not extra Arrow columns. Output names join the archive name and complete
        relative member path with `__`, preventing initialization/production
        filename collisions. Schema metadata retains `model_id` (archive and
        relative path), model variant, parameter directory, stage, `mcstep`, and
        dynamic-bond count.

        Coordinates are copied as published and only cast to **float64**. They
        remain in simulation-lattice units. Writes are atomic and existing valid
        outputs are reused, so an interrupted full conversion can be resumed.
        """
    )
    return


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, OUT_DIR, ipc, np, pa, selected_archives):
    import os
    import tarfile
    from pathlib import PurePosixPath

    def parse_conf(payload, model_id):
        """Return coordinates and source headers from one .conf member."""
        lines = payload.splitlines(keepends=True)
        body_start = None
        headers = {}
        for index, raw_line in enumerate(lines):
            line = raw_line.decode("ascii").strip()
            if line == "# chain monomer x y z":
                body_start = index + 1
                break
            if not line.startswith("#"):
                raise ValueError(f"Unexpected non-header line in {model_id}: {line!r}")
            fields = line[1:].split(maxsplit=2)
            if len(fields) >= 2:
                headers[fields[0]] = fields[1] if len(fields) == 2 else fields[1] + " " + fields[2]
        if body_start is None:
            raise ValueError(f"Missing coordinate header in {model_id}")
        for required in ("mcstep", "chains", "monomers", "bonds"):
            if required not in headers:
                raise ValueError(f"Missing #{required} header in {model_id}")

        body = b"".join(lines[body_start:]).decode("ascii")
        values = np.fromstring(body, dtype=np.float64, sep=" ")
        if values.size == 0 or values.size % 5:
            raise ValueError(f"Body is not a nonempty five-column table in {model_id}")
        rows = values.reshape(-1, 5)
        expected_rows = int(headers["monomers"])
        if len(rows) != expected_rows:
            raise ValueError(
                f"Monomer count mismatch in {model_id}: {len(rows)} != {expected_rows}"
            )
        if int(headers["chains"]) != 1:
            raise ValueError(f"Expected one polymer chain in {model_id}")
        if not np.array_equal(rows[:, 0], np.zeros(expected_rows)):
            raise ValueError(f"Unexpected chain indices in {model_id}")
        if not np.array_equal(rows[:, 1], np.arange(expected_rows)):
            raise ValueError(f"Monomers are not in overall-index order in {model_id}")
        xyz = np.ascontiguousarray(rows[:, 2:5], dtype=np.float64)
        if not np.isfinite(xyz).all():
            raise ValueError(f"Non-finite coordinates in {model_id}")
        return xyz, headers

    def output_name(archive_name, member_name):
        archive_tag = archive_name.removesuffix(".tar.gz")
        member_tag = member_name.removesuffix(".conf").replace("/", "__")
        return f"{archive_tag}__{member_tag}.arrow"

    def make_table(xyz, metadata):
        schema = pa.schema(
            [
                pa.field("x", pa.float64()),
                pa.field("y", pa.float64()),
                pa.field("z", pa.float64()),
            ],
            metadata={key.encode("utf-8"): str(value).encode("utf-8") for key, value in metadata.items()},
        )
        return pa.Table.from_arrays(
            [pa.array(xyz[:, index], type=pa.float64()) for index in range(3)],
            schema=schema,
        )

    def write_arrow(table, destination):
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            with temporary.open("wb") as sink:
                with ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    def summarize(table, record):
        xyz = np.column_stack(
            [table[axis].to_numpy(zero_copy_only=False) for axis in ("x", "y", "z")]
        )
        return {
            **record,
            "rows": table.num_rows,
            "x_range": (float(xyz[:, 0].min()), float(xyz[:, 0].max())),
            "y_range": (float(xyz[:, 1].min()), float(xyz[:, 1].max())),
            "z_range": (float(xyz[:, 2].min()), float(xyz[:, 2].max())),
        }

    def existing_table(path, model_id):
        """Read a cached output, returning None if it must be regenerated."""
        if not path.exists():
            return None
        try:
            with ipc.open_file(str(path)) as reader:
                table = reader.read_all()
            if table.column_names != ["x", "y", "z"]:
                return None
            if any(table.schema.field(axis).type != pa.float64() for axis in ("x", "y", "z")):
                return None
            metadata = table.schema.metadata or {}
            if metadata.get(b"model_id", b"").decode("utf-8") != model_id:
                return None
            return table
        except Exception:
            return None

    conversion_records = []
    structures_remaining = MAX_STRUCTURES
    stop = False
    for archive_source in selected_archives:
        archive_path = DATA_DIR / archive_source["filename"]
        seen_in_archive = 0
        print(f"Reading {archive_source['filename']}")
        with tarfile.open(archive_path, mode="r|gz") as archive:
            for member in archive:
                if structures_remaining == 0:
                    stop = True
                    break
                if not member.isfile() or not member.name.endswith(".conf"):
                    continue
                extracted = archive.extractfile(member)
                if extracted is None:
                    raise OSError(f"Cannot read {member.name} from {archive_path}")
                model_id = f"{archive_source['filename']}:{member.name}"
                path_parts = PurePosixPath(member.name).parts
                parameters = path_parts[0] if path_parts else ""
                structure_stage = path_parts[1] if len(path_parts) > 2 else "main"
                destination = OUT_DIR / output_name(archive_source["filename"], member.name)
                output_record = {
                    "file": destination.name,
                    "archive": archive_source["filename"],
                    "model": archive_source["model"],
                    "parameters": parameters,
                    "stage": structure_stage,
                    "model_id": model_id,
                }
                table = existing_table(destination, model_id)
                status = "existing"
                if table is None:
                    xyz, headers = parse_conf(extracted.read(), model_id)
                    mcstep = int(headers["mcstep"])
                    bond_count = int(headers["bonds"].split()[0])
                    metadata = {
                        "model_id": model_id,
                        "source_archive": archive_source["filename"],
                        "source_member": member.name,
                        "model": archive_source["model"],
                        "parameters": parameters,
                        "stage": structure_stage,
                        "mcstep": mcstep,
                        "monomers": len(xyz),
                        "dynamic_bonds": bond_count,
                        "coordinate_units": "simulation lattice units",
                        "genomic_mapping": "not supplied; chr and coord intentionally omitted",
                    }
                    table = make_table(xyz, metadata)
                    write_arrow(table, destination)
                    status = "written"
                metadata = table.schema.metadata or {}
                output_record["mcstep"] = int(metadata.get(b"mcstep", b"-1"))
                output_record["dynamic_bonds"] = int(metadata.get(b"dynamic_bonds", b"-1"))
                output_record["status"] = status
                output_record["bytes"] = destination.stat().st_size
                conversion_records.append(summarize(table, output_record))
                seen_in_archive += 1
                if structures_remaining is not None:
                    structures_remaining -= 1
                if len(conversion_records) % 500 == 0:
                    print(f"Processed {len(conversion_records):,} structures")
        if not stop and seen_in_archive != archive_source["structures"]:
            raise ValueError(
                f"Structure count changed in {archive_source['filename']}: "
                f"{seen_in_archive:,} != {archive_source['structures']:,}"
            )
        if stop:
            break

    if MAX_STRUCTURES is None and len(conversion_records) != 61_210:
        raise ValueError(f"Expected 61,210 structures, converted {len(conversion_records):,}")
    print(
        f"Available {len(conversion_records):,} selected Arrow files: "
        f"{sum(r['status'] == 'written' for r in conversion_records):,} newly written, "
        f"{sum(r['status'] == 'existing' for r in conversion_records):,} reused."
    )
    return conversion_records, parse_conf


@app.cell
def _(mo, np, conversion_records, ipc, MAX_STRUCTURES, TOTAL_STRUCTURES, OUT_DIR):

    if not conversion_records:
        summary = mo.md("No structures selected. Set `MAX_STRUCTURES` to a positive integer or `None`.")
    else:
        expected_count = (
            TOTAL_STRUCTURES
            if MAX_STRUCTURES is None
            else min(MAX_STRUCTURES, TOTAL_STRUCTURES)
        )
        if len(conversion_records) != expected_count:
            raise ValueError(
                f"Selected {len(conversion_records)} structures; expected {expected_count}"
            )

        groups = {}
        for summary_record in conversion_records:
            key = (summary_record["archive"], summary_record["stage"])
            if key not in groups:
                groups[key] = {
                    "count": 0,
                    "row_counts": set(),
                    "mcsteps": [],
                    "min": np.full(3, np.inf),
                    "max": np.full(3, -np.inf),
                }
            group = groups[key]
            group["count"] += 1
            group["row_counts"].add(summary_record["rows"])
            group["mcsteps"].append(summary_record["mcstep"])
            ranges = np.array([summary_record[f"{axis}_range"] for axis in "xyz"])
            group["min"] = np.minimum(group["min"], ranges[:, 0])
            group["max"] = np.maximum(group["max"], ranges[:, 1])

        lines = [
            "## Arrow output check",
            "",
            f"**{len(conversion_records):,} files**, "
            f"**{sum(r['rows'] for r in conversion_records):,} rows**, "
            f"**{sum(r['bytes'] for r in conversion_records) / 1024**3:.2f} GiB** on disk.  ",
            "Every file has only `x`, `y`, `z` (`float64`); `chr` and `coord` are absent because no exact genomic mapping was published.  ",
            "Ranges below are global within each archive/stage group, in lattice units.",
            "",
            "| Archive | Stage | Files | Rows/file | mcstep range | x range | y range | z range |",
            "|---|---|---:|---|---:|---:|---:|---:|",
        ]
        for (archive_name, group_stage), group in groups.items():
            row_counts = "/".join(str(n) for n in sorted(group["row_counts"]))
            mcsteps = group["mcsteps"]
            range_text = [
                f"{group['min'][i]:g} … {group['max'][i]:g}" for i in range(3)
            ]
            lines.append(
                f"| {archive_name} | {group_stage} | {group['count']:,} | {row_counts} | "
                f"{min(mcsteps):,} … {max(mcsteps):,} | "
                + " | ".join(range_text)
                + " |"
            )

        # Reopen a few IPC files as an independent schema/data sanity check.
        lines.extend(["", "First rows of the first selected output:"])
        first = conversion_records[0]
        output_path = OUT_DIR / first["file"]
        with ipc.open_file(str(output_path)) as reader:
            first_table = reader.read_all()
        lines.append(f"`{first['file']}` — schema: `{first_table.schema}`")
        lines.append("```python\n" + repr(first_table.slice(0, 3).to_pylist()) + "\n```")
        summary = mo.md("\n".join(lines))
        print("\n".join(lines[:12]))
        print("Example rows:", first_table.slice(0, 3).to_pylist())
    summary
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Genomic-coordinate caveat and scope

        These are generic, coarse-grained polymers calibrated conceptually to
        chromosomes, not coordinate models of named human loci. The Methods say
        only that a monomer should represent **at least about 50 kb** and compare
        a 1,050-monomer polymer with chromosomes of different sizes. They give no
        chromosome, assembly, genomic origin, or exact fixed bp-per-monomer map.
        Therefore adding `chr` or numeric `coord` values would invent a mapping.

        The four FISH tables on DARE contain experimental pairwise distances, not
        3D bead coordinates, and are intentionally not converted. Dynamic loop
        pairs are transient simulation bonds rather than polymer backbone rows;
        their per-snapshot count is retained as Arrow metadata, but the pairs are
        not exported. To analyze those pairs, extend `parse_conf` to decode the
        parenthesized `(i,j)` entries on the `# bonds` line.
        """
    )
    return


if __name__ == "__main__":
    app.run()
