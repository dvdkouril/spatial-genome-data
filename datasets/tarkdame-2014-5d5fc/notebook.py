# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "marimo",
#     "numpy",
#     "pyarrow",
# ]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App()


@app.cell
def _():
    import hashlib
    import io
    import itertools
    import re
    import shutil
    from collections import Counter
    from pathlib import Path
    from urllib.request import Request, urlopen
    from zipfile import ZipFile

    import marimo as mo
    import numpy as np
    import pyarrow as pa

    return Counter, Path, Request, ZipFile, hashlib, io, itertools, mo, np, pa, re, shutil, urlopen


@app.cell
def _(mo):
    mo.md(
        """
        # Tark-Dame et al. (2014): Dynamic Loop Model conformations

        This notebook downloads the three simulation archives from
        [heiDATA, doi:10.11588/DATA/10028](https://doi.org/10.11588/DATA/10028)
        and writes one Apache Arrow IPC file per `.conf` snapshot. The associated
        paper is [*Depletion of the Chromatin Looping Proteins CTCF and Cohesin
        Causes Chromatin Compaction: Insight into Chromatin Folding by Polymer
        Modelling*](https://doi.org/10.1371/journal.pcbi.1003877).

        Each output contains the published lattice coordinates as `x`, `y`, and
        `z` (float64), without centering or rescaling. The ZIP, parameter folder,
        simulation stage, snapshot, Monte Carlo step, and bond count are retained
        in the output name or Arrow schema metadata.
        """
    )
    return


@app.cell
def _(Path):
    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Set this to a small positive integer for a quick trial. None converts all
    # snapshots from all three archives. Existing Arrow files are skipped.
    MAX_STRUCTURES = None

    # IDs, sizes, and MD5 checksums come from the heiDATA Dataverse API record.
    ARCHIVES = (
        {
            "filename": "globules_7.zip",
            "id": 307,
            "size": 151_444_714,
            "md5": "77485bf2273165bc175b3cd8ca3d6f27",
        },
        {
            "filename": "globules_8.zip",
            "id": 308,
            "size": 263_658_329,
            "md5": "98e0763f675969c720557a4a56aae14e",
        },
        {
            "filename": "globules_9.zip",
            "id": 306,
            "size": 64_071_035,
            "md5": "f99301569b6f64022fbf484144e2ff54",
        },
    )
    README = {
        "filename": "README.txt",
        "id": 309,
        "size": 2_437,
        "md5": "f939caad10bc530b554fdb7b57999c39",
    }
    return ARCHIVES, DATA_DIR, MAX_STRUCTURES, OUT_DIR, README


@app.cell
def _(mo):
    mo.md(
        """
        ## 1. Download and verify the source files

        The ZIPs total about 479 MB. Downloads go into `data/` beside this
        notebook, use a `.part` temporary file, and are skipped when the existing
        file has the expected size and MD5. The small deposit README is also
        downloaded. The four FISH text tables are not downloaded: they contain
        experimental distance measurements, not 3D model coordinates.
        """
    )
    return


@app.cell
def _(Request, hashlib, shutil, urlopen):
    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()


    def download_one(spec, destination_dir):
        destination = destination_dir / spec["filename"]
        if destination.exists():
            if (
                destination.stat().st_size == spec["size"]
                and file_md5(destination) == spec["md5"]
            ):
                print(f"Using verified download: {destination.name}")
                return destination
            print(f"Replacing invalid existing file: {destination.name}")

        temporary = destination.with_name(destination.name + ".part")
        temporary.unlink(missing_ok=True)
        url = f"https://heidata.uni-heidelberg.de/api/access/datafile/{spec['id']}"
        request = Request(url, headers={"User-Agent": "tarkdame-arrow-converter/1.0"})
        print(f"Downloading {destination.name} ({spec['size'] / 1e6:.1f} MB)")
        with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output, length=4 * 1024 * 1024)

        if temporary.stat().st_size != spec["size"]:
            raise RuntimeError(f"Size mismatch for {destination.name}; incomplete .part retained")
        if file_md5(temporary) != spec["md5"]:
            raise RuntimeError(f"MD5 mismatch for {destination.name}; invalid .part retained")
        temporary.replace(destination)
        print(f"Verified {destination.name}")
        return destination

    return download_one,


@app.cell
def _(ARCHIVES, DATA_DIR, README, download_one):
    for spec in (README, *ARCHIVES):
        download_one(spec, DATA_DIR)
    archive_paths = [DATA_DIR / spec["filename"] for spec in ARCHIVES]
    return (archive_paths,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 2. Inventory the snapshots and inspect the format

        Every `.conf` member is treated as a structure, including the small
        `init_saw/` and `init_bond_intra/` initialization series as well as the
        main simulation snapshots. The five body columns are chain index,
        overall monomer index, x, y, and z. All chains have 1,050 monomers.

        There is no defensible genomic mapping to add. The paper describes each
        monomer as a coarse-grained DNA stretch of **at least 50 kb**, but gives
        neither a fixed bp-per-monomer resolution nor a chromosome or genomic
        start for these generic model chains. Consequently `chr` and `coord`
        are omitted rather than filled with invented positions; row order still
        follows the published monomer index. Coordinates remain in simulation
        lattice units.
        """
    )
    return


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, ZipFile, archive_paths, re):
    def output_path_for(archive_path, member_name):
        member_stem = member_name.removesuffix(".conf")
        safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", member_stem.replace("/", "__"))
        return OUT_DIR / f"{archive_path.stem}__{safe_stem}.arrow"


    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    all_snapshots = []
    archive_inventory = []
    for current_archive_path in archive_paths:
        with ZipFile(current_archive_path) as current_archive:
            members = sorted(
                (
                    info
                    for info in current_archive.infolist()
                    if not info.is_dir() and info.filename.endswith(".conf")
                ),
                key=lambda info: info.filename,
            )
        all_snapshots.extend((current_archive_path, info) for info in members)
        archive_inventory.append(
            {
                "archive": current_archive_path.name,
                "production_snapshots": sum(
                    info.filename.count("/") == 1 for info in members
                ),
                "initialization_snapshots": sum(
                    info.filename.count("/") == 2 for info in members
                ),
                "total": len(members),
            }
        )

    selected_snapshots = (
        all_snapshots
        if MAX_STRUCTURES is None
        else all_snapshots[:MAX_STRUCTURES]
    )
    selected_output_paths = [
        output_path_for(source_archive_path, info.filename)
        for source_archive_path, info in selected_snapshots
    ]
    if len(set(selected_output_paths)) != len(selected_output_paths):
        raise RuntimeError("Output names are not unique")

    sample_archive, sample_info = selected_snapshots[0]
    with ZipFile(sample_archive) as sample_zip:
        sample_text = sample_zip.read(sample_info).decode("ascii")

    inventory_summary = {
        "archives": archive_inventory,
        "deposit_total": len(all_snapshots),
        "selected_for_this_run": len(selected_snapshots),
    }
    print(inventory_summary)
    return output_path_for, sample_info, sample_text, selected_output_paths, selected_snapshots


@app.cell
def _(mo, sample_info, sample_text):
    mo.md(
        f"""
        Example member: `{sample_info.filename}` (first 30 lines):

        ```text
        {chr(10).join(sample_text.splitlines()[:30])}
        ```
        """
    )
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## 3. Convert each snapshot to Arrow IPC

        The parser ignores `#` header lines when loading the five-column body,
        then checks the declared monomer count and sequential monomer indices.
        Only body columns 3–5 become Arrow columns. Writes are atomic and an
        existing output is skipped, making a full conversion resumable.
        """
    )
    return


@app.cell
def _(io, np, pa):
    def conf_to_table(raw, archive_name, member_name):
        header = {}
        for line in raw.splitlines():
            if line.startswith(b"#"):
                fields = line.decode("ascii").split()
                if (
                    len(fields) >= 3
                    and fields[1] in {"mcstep", "chains", "monomers", "bonds", "fixes"}
                ):
                    header[fields[1]] = int(fields[2])

        missing = {"mcstep", "chains", "monomers", "bonds"} - header.keys()
        if missing:
            raise ValueError(f"{member_name}: missing header fields {sorted(missing)}")

        body = np.loadtxt(
            io.BytesIO(raw), comments="#", dtype=np.float64, ndmin=2
        )
        if body.shape[1] != 5:
            raise ValueError(f"{member_name}: expected five columns, got {body.shape}")
        if len(body) != header["monomers"]:
            raise ValueError(
                f"{member_name}: header declares {header['monomers']} monomers, "
                f"but body has {len(body)} rows"
            )
        if not np.array_equal(body[:, 1], np.arange(header["monomers"])):
            raise ValueError(f"{member_name}: monomer indices are not sequential")
        if not np.isfinite(body).all():
            raise ValueError(f"{member_name}: non-finite input value")

        parts = member_name.split("/")
        metadata = {
            "source_dataset": "https://doi.org/10.11588/DATA/10028",
            "source_archive": archive_name,
            "source_member": member_name,
            "model_parameters": parts[0],
            "simulation_stage": parts[1] if len(parts) == 3 else "production",
            "mcstep": str(header["mcstep"]),
            "chains": str(header["chains"]),
            "monomers": str(header["monomers"]),
            "bonds": str(header["bonds"]),
            "coordinate_units": "simulation lattice units; no physical rescaling applied",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64()),
                pa.field("y", pa.float64()),
                pa.field("z", pa.float64()),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )
        return pa.Table.from_arrays(
            [pa.array(body[:, column], type=pa.float64()) for column in (2, 3, 4)],
            schema=schema,
        )


    def write_arrow(table, output_path):
        temporary = output_path.with_name(output_path.name + ".part")
        temporary.unlink(missing_ok=True)
        with pa.ipc.new_file(str(temporary), table.schema) as writer:
            writer.write_table(table)
        temporary.replace(output_path)

    return conf_to_table, write_arrow


@app.cell
def _(
    ZipFile,
    conf_to_table,
    itertools,
    output_path_for,
    selected_snapshots,
    write_arrow,
):
    written = 0
    skipped = 0
    processed = 0
    groups = itertools.groupby(selected_snapshots, key=lambda item: item[0])
    for group_archive_path, group in groups:
        # Open each ZIP once, then convert its selected members in sorted order.
        with ZipFile(group_archive_path) as group_archive:
            for _, info in group:
                processed += 1
                output_path = output_path_for(group_archive_path, info.filename)
                if output_path.exists():
                    skipped += 1
                else:
                    converted_table = conf_to_table(
                        group_archive.read(info), group_archive_path.name, info.filename
                    )
                    write_arrow(converted_table, output_path)
                    written += 1
                if processed % 1000 == 0 or processed == len(selected_snapshots):
                    print(f"Processed {processed:,}/{len(selected_snapshots):,} snapshots")

    conversion_summary = {
        "selected": len(selected_snapshots),
        "written_now": written,
        "already_existed": skipped,
    }
    print(conversion_summary)
    return (conversion_summary,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 4. Validate the generated files

        Read back every selected Arrow file, check the three-column schema and
        finite values, and summarize file size, rows per structure, global
        coordinate ranges, and a few published-coordinate rows.
        """
    )
    return


@app.cell
def _(Counter, np, pa, selected_output_paths):
    minima = np.full(3, np.inf)
    maxima = np.full(3, -np.inf)
    row_counts = Counter()
    total_bytes = 0
    first_rows = None

    for path in selected_output_paths:
        with pa.ipc.open_file(str(path)) as reader:
            validated_table = reader.read_all()
        if validated_table.column_names != ["x", "y", "z"]:
            raise ValueError(
                f"Unexpected columns in {path.name}: {validated_table.column_names}"
            )
        if any(validated_table[name].type != pa.float64() for name in ("x", "y", "z")):
            raise ValueError(f"Coordinate columns are not float64 in {path.name}")
        if len(validated_table) != 1050:
            raise ValueError(f"Expected 1050 rows in {path.name}, got {len(validated_table)}")
        coordinates = np.column_stack(
            [
                validated_table[name].to_numpy(zero_copy_only=False)
                for name in ("x", "y", "z")
            ]
        )
        if not np.isfinite(coordinates).all():
            raise ValueError(f"Non-finite coordinates in {path.name}")
        row_counts[len(validated_table)] += 1
        total_bytes += path.stat().st_size
        minima = np.minimum(minima, coordinates.min(axis=0))
        maxima = np.maximum(maxima, coordinates.max(axis=0))
        if first_rows is None:
            first_file = path.name
            first_metadata = {
                key.decode(): value.decode()
                for key, value in validated_table.schema.metadata.items()
            }
            first_rows = validated_table.slice(0, 5).to_pylist()

    validation_summary = {
        "arrow_files": len(selected_output_paths),
        "rows_per_file": dict(row_counts),
        "total_rows": sum(count * rows for rows, count in row_counts.items()),
        "coordinate_ranges": {
            axis: {"min": float(minima[i]), "max": float(maxima[i])}
            for i, axis in enumerate(("x", "y", "z"))
        },
        "output_size_MiB": round(total_bytes / 2**20, 2),
        "first_file": first_file,
        "first_file_metadata": first_metadata,
        "first_five_rows": first_rows,
    }
    print(validation_summary)
    validation_summary
    return (validation_summary,)


if __name__ == "__main__":
    app.run()
