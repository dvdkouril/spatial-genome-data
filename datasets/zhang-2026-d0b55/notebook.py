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
        # Zhang et al. (2026): chromatin compression snapshots to Arrow

        Convert the chromatin snapshots in [Zenodo 10.5281/zenodo.17557600](https://doi.org/10.5281/zenodo.17557600),
        accompanying **“How human-derived brain organoids are built differently from
        brain organoids derived from genetically-close relatives: a multi-scale
        hypothesis”** ([paper DOI](https://doi.org/10.1039/d5sm01116g)).
        Each Apache Arrow IPC output is one source snapshot and can be read by uchimata.

        These are generic coarse-grained Rouse-chain models motivated by human and other
        great-ape brain organoids, not reconstructed reference-genome structures. Coordinates
        are copied unchanged in simulation length units. Methods III B of the paper maps one
        such unit to **1 µm** for the nucleus model; no rescaling is applied here.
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

    # Set to a small positive integer for a trial; None converts all 221 snapshots.
    MAX_STRUCTURES = None
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int)
        or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR, Path


@app.cell
def _(DATA_DIR, mo):
    ARCHIVE_NAME = "Chromatin_compression.zip"
    DOWNLOADS = {
        ARCHIVE_NAME: (
            "https://zenodo.org/api/records/17557600/files/Chromatin_compression.zip/content",
            552_639_749,
            "a738251a3622b28e3693d1fd836983c5",
        ),
        "Compress.f90": (
            "https://zenodo.org/api/records/17557600/files/Compress.f90/content",
            18_972,
            "9d09de88d0f3b2726acbab7a10c7ad0e",
        ),
    }
    mo.md(
        f"""
        ## Download the chromatin archive and its source code

        The archive is **552,639,749 bytes** (about 527 MiB) and the small Fortran program
        documents the particle layout. Both go into `{DATA_DIR.name}/`; existing files with
        the expected size and Zenodo MD5 checksum are reused. The 3.50 GB tissue/cell archive
        and the separate 3D vertex-model source archive are not needed for chromatin chains.
        """
    )
    return ARCHIVE_NAME, DOWNLOADS


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def calculate_md5(path):
        digest = hashlib.md5(usedforsecurity=False)
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()

    def check_cached_file(path, expected_size, expected_md5):
        actual_size = path.stat().st_size
        if actual_size != expected_size:
            raise ValueError(
                f"Cached {path} has {actual_size} bytes; expected {expected_size}. "
                "Delete it and run this cell again."
            )
        actual_md5 = calculate_md5(path)
        if actual_md5 != expected_md5:
            raise ValueError(
                f"Cached {path} has MD5 {actual_md5}; expected {expected_md5}. "
                "Delete it and run this cell again."
            )

    def download_file(url, destination, expected_size, expected_md5):
        """Download atomically, or reuse a checksum-verified file in data/."""
        if destination.exists():
            check_cached_file(destination, expected_size, expected_md5)
            return "cached"

        request = Request(url, headers={"User-Agent": "zhang-2026-arrow-converter/1.0"})
        temporary = destination.with_name(destination.name + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            check_cached_file(temporary, expected_size, expected_md5)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return download_file


@app.cell
def _(DATA_DIR, DOWNLOADS, download_file):
    download_status = []
    for filename, (url, expected_size, expected_md5) in DOWNLOADS.items():
        status = download_file(url, DATA_DIR / filename, expected_size, expected_md5)
        download_status.append(
            {"file": filename, "bytes": expected_size, "status": status}
        )
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Interpret the Fortran snapshots

        `Compress.f90` declares `NC = 5000` chromatin monomers and `N_S = 5000 * 2`
        lamina-shell monomers. It writes `X(I), Y(I), Z(I)` in particle order using Fortran
        unformatted sequential output. Each 32-byte record therefore contains a little-endian
        uint32 marker (24), three float64 coordinates, and another uint32 marker (24).
        There are 15,000 records per snapshot. **Only records 1–5,000 are chromatin**; the
        remaining 10,000 shell records are checked for framing but excluded from Arrow.

        Output columns are `x`, `y`, `z` (float64, unchanged) and `bead_id` (int64), where
        `bead_id` is the 1-based source record number within the chromatin chain. `chr` and
        `coord` are deliberately omitted: neither the archive nor paper supplies chromosomes,
        an assembly, genomic start positions, or a bead-to-bp mapping. `bead_id` is not a
        genomic coordinate. Path parameters and provenance are retained as Arrow schema metadata.
        """
    )
    return


@app.cell
def _(ARCHIVE_NAME, DATA_DIR):
    import re
    from pathlib import PurePosixPath
    from zipfile import ZipFile

    import numpy as np
    import pyarrow as pa

    source_code = (DATA_DIR / "Compress.f90").read_text(encoding="utf-8")
    required_source_fragments = (
        "integer,parameter :: NC=5000",
        "integer,parameter :: N_S=5000*2",
        "Write(2000)X(I),Y(I),Z(I)",
        'Open(unit=2000,file=filename6,form="unformatted")',
    )
    missing = [text for text in required_source_fragments if text not in source_code]
    if missing:
        raise ValueError(f"Unexpected Compress.f90 contents; missing {missing}")

    CHROMATIN_BEADS = 5_000
    SHELL_PARTICLES = 10_000
    TOTAL_PARTICLES = CHROMATIN_BEADS + SHELL_PARTICLES
    RECORD_BYTES = 32
    RECORD_DTYPE = np.dtype(
        [
            ("leading_marker", "<u4"),
            ("x", "<f8"),
            ("y", "<f8"),
            ("z", "<f8"),
            ("trailing_marker", "<u4"),
        ]
    )
    if RECORD_DTYPE.itemsize != RECORD_BYTES:
        raise AssertionError("Unexpected NumPy record layout")

    def describe_snapshot(info):
        """Parse a coordinate member and give it a collision-free output name."""
        if info.is_dir():
            return None
        member = PurePosixPath(info.filename)
        basename = member.name
        if basename.startswith("Shell_Polymer_Equb_"):
            stage = "initial"
        elif basename.startswith("Last_Frame_"):
            stage = "final"
        else:
            return None

        if len(member.parts) == 1:
            match = re.fullmatch(r"Shell_Polymer_Equb_(\d+)\.dat", basename)
            if match is None:
                raise ValueError(f"Unexpected root snapshot name: {member}")
            nl = None
            nc = None
            ensemble = int(match.group(1))
            structure = f"archive_root_Ens{ensemble:02d}_{stage}"
        else:
            if len(member.parts) != 4:
                raise ValueError(f"Unexpected snapshot path: {member}")
            nl_match = re.fullmatch(r"NL_(\d+)", member.parts[0])
            nc_match = re.fullmatch(r"NC_(\d+)", member.parts[1])
            ensemble_match = re.fullmatch(r"Ens_(\d+)", member.parts[2])
            if not all((nl_match, nc_match, ensemble_match)):
                raise ValueError(f"Cannot parse snapshot parameters: {member}")
            nl = int(nl_match.group(1))
            nc = int(nc_match.group(1))
            ensemble = int(ensemble_match.group(1))
            expected_basename = (
                f"Shell_Polymer_Equb_{ensemble}.dat"
                if stage == "initial"
                else f"Last_Frame_{nl}_{nc}_{ensemble}.dat"
            )
            if basename != expected_basename:
                raise ValueError(
                    f"Snapshot filename/path parameters disagree: {member}; "
                    f"expected {expected_basename}"
                )
            structure = f"NL{nl}_NC{nc}_Ens{ensemble:02d}_{stage}"

        if info.file_size != TOTAL_PARTICLES * RECORD_BYTES:
            raise ValueError(
                f"{member} has {info.file_size} bytes; "
                f"expected {TOTAL_PARTICLES * RECORD_BYTES}"
            )
        return {
            "source_member": str(member),
            "source_crc32": f"{info.CRC:08x}",
            "stage": stage,
            "nl": nl,
            "nc": nc,
            "ensemble": ensemble,
            "structure": structure,
        }

    def discover_snapshots(archive_path):
        with ZipFile(archive_path) as archive:
            snapshots = [
                description
                for info in archive.infolist()
                if (description := describe_snapshot(info)) is not None
            ]
        snapshots.sort(
            key=lambda item: (
                item["nl"] is None,
                item["nl"] or 0,
                item["nc"] or 0,
                item["ensemble"],
                0 if item["stage"] == "initial" else 1,
            )
        )
        names = [item["structure"] for item in snapshots]
        if len(names) != len(set(names)):
            raise ValueError("Snapshot output names are not unique")
        return snapshots

    def read_snapshot_records(payload, member_name):
        """Validate all records and return only the chromatin coordinates."""
        expected_bytes = TOTAL_PARTICLES * RECORD_BYTES
        if len(payload) != expected_bytes:
            raise ValueError(
                f"{member_name}: read {len(payload)} bytes, expected {expected_bytes}"
            )
        records = np.frombuffer(payload, dtype=RECORD_DTYPE, count=TOTAL_PARTICLES)
        if not np.all(records["leading_marker"] == 24) or not np.all(
            records["trailing_marker"] == 24
        ):
            raise ValueError(f"{member_name}: invalid Fortran record markers")
        xyz = np.empty((CHROMATIN_BEADS, 3), dtype=np.float64)
        for axis, column in enumerate(("x", "y", "z")):
            xyz[:, axis] = records[column][:CHROMATIN_BEADS]
        if not np.isfinite(xyz).all():
            raise ValueError(f"{member_name}: non-finite chromatin coordinate")
        return xyz

    return (
        CHROMATIN_BEADS,
        SHELL_PARTICLES,
        TOTAL_PARTICLES,
        ZipFile,
        discover_snapshots,
        np,
        pa,
        read_snapshot_records,
    )


@app.cell
def _(ARCHIVE_NAME, DATA_DIR, MAX_STRUCTURES, ZipFile, discover_snapshots, mo):
    snapshots = discover_snapshots(DATA_DIR / ARCHIVE_NAME)
    stage_counts = {
        stage: sum(item["stage"] == stage for item in snapshots)
        for stage in ("initial", "final")
    }
    if stage_counts != {"initial": 111, "final": 110}:
        raise ValueError(f"Unexpected archive snapshot inventory: {stage_counts}")
    selected_snapshots = (
        snapshots if MAX_STRUCTURES is None else snapshots[:MAX_STRUCTURES]
    )
    unique_coordinate_payloads = len({item["source_crc32"] for item in snapshots})
    initial_payloads = len(
        {item["source_crc32"] for item in snapshots if item["stage"] == "initial"}
    )
    mo.md(
        f"""
        ## Select snapshots

        Found **{len(snapshots)}** source snapshots: **{stage_counts['initial']} initial**
        (110 run copies plus one archive-root copy) and **{stage_counts['final']} final**.
        They span `NL=400`, `NC=2400…2500` in steps of 10, and ten ensembles.
        This run selects **{len(selected_snapshots)}** snapshots
        (`MAX_STRUCTURES={MAX_STRUCTURES!r}`).

        ZIP CRC32 values show **{unique_coordinate_payloads} distinct coordinate payloads**:
        the 111 initial files represent only **{initial_payloads}** ensembles because the same
        initial ensemble is reused at every `NC`, and the root file repeats ensemble 1.
        Conversion deliberately keeps every source path so run provenance is not lost;
        it does not silently deduplicate initial snapshots.
        """
    )
    return selected_snapshots, snapshots


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert to Arrow IPC

        Each selected member is read directly from the ZIP, without extracting the 1.79 GB
        archive. `ZipFile` verifies member CRCs while reading. The 5,000 chromatin coordinates
        become one `out/<run-and-frame>.arrow` file, written atomically with
        `pyarrow.ipc.new_file`. Root/run, `NL`, `NC`, ensemble, frame, source member, and unit
        information are stored in schema metadata.
        """
    )
    return


@app.cell
def _(CHROMATIN_BEADS, OUT_DIR, SHELL_PARTICLES, TOTAL_PARTICLES, ZipFile, np, pa, read_snapshot_records):
    def convert_snapshots(archive_path, out_dir, selected_snapshots):
        conversions = []
        with ZipFile(archive_path) as archive:
            for snapshot in selected_snapshots:
                member = snapshot["source_member"]
                # read() reaches EOF, which also makes ZipFile check the stored CRC32.
                xyz = read_snapshot_records(archive.read(member), member)
                if archive.getinfo(member).CRC != int(snapshot["source_crc32"], 16):
                    raise ValueError(f"CRC metadata mismatch for {member}")

                metadata = {
                    b"paper_doi": b"10.1039/d5sm01116g",
                    b"dataset_doi": b"10.5281/zenodo.17557600",
                    b"source_archive": archive_path.name.encode(),
                    b"source_member": member.encode(),
                    b"source_crc32": snapshot["source_crc32"].encode(),
                    b"stage": snapshot["stage"].encode(),
                    b"NL_linkage_count": str(snapshot["nl"]).encode(),
                    b"NC_crosslinker_count": str(snapshot["nc"]).encode(),
                    b"ensemble": str(snapshot["ensemble"]).encode(),
                    b"coordinate_units": (
                        b"simulation length units; paper Methods III B maps 1 unit to 1 micrometre"
                    ),
                    b"source_particle_count": str(TOTAL_PARTICLES).encode(),
                    b"chromatin_bead_count": str(CHROMATIN_BEADS).encode(),
                    b"excluded_shell_particle_count": str(SHELL_PARTICLES).encode(),
                    b"bead_id": (
                        b"1-based chromatin source record number; not a genomic coordinate"
                    ),
                }
                schema = pa.schema(
                    [
                        pa.field("x", pa.float64(), nullable=False),
                        pa.field("y", pa.float64(), nullable=False),
                        pa.field("z", pa.float64(), nullable=False),
                        pa.field("bead_id", pa.int64(), nullable=False),
                    ],
                    metadata=metadata,
                )
                table = pa.Table.from_arrays(
                    [
                        pa.array(xyz[:, axis], type=pa.float64())
                        for axis in range(3)
                    ]
                    + [
                        pa.array(
                            np.arange(1, CHROMATIN_BEADS + 1, dtype=np.int64),
                            type=pa.int64(),
                        )
                    ],
                    schema=schema,
                )

                destination = out_dir / f"{snapshot['structure']}.arrow"
                temporary = destination.with_name(destination.name + ".tmp")
                try:
                    with pa.ipc.new_file(temporary, table.schema) as writer:
                        writer.write_table(table)
                    temporary.replace(destination)
                finally:
                    temporary.unlink(missing_ok=True)
                conversions.append(snapshot | {"arrow_file": str(destination)})
        return conversions

    return (convert_snapshots,)


@app.cell
def _(ARCHIVE_NAME, DATA_DIR, OUT_DIR, convert_snapshots, mo, selected_snapshots):
    conversions = convert_snapshots(DATA_DIR / ARCHIVE_NAME, OUT_DIR, selected_snapshots)
    mo.md(f"Converted **{len(conversions)}** snapshots to Arrow IPC files.")
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate against the source

        Read every Arrow file back and compare **all 15,000 coordinate values** (5,000 beads
        times three axes) exactly with the source doubles. Also check the schema, sequential
        `bead_id`, source metadata, finite values, and coordinate ranges. This verifies both
        the Fortran framing and the exclusion of the 10,000 trailing shell particles.
        """
    )
    return


@app.cell
def _(ARCHIVE_NAME, CHROMATIN_BEADS, DATA_DIR, Path, ZipFile, conversions, np, pa, read_snapshot_records):
    validation = []
    expected_columns = ["x", "y", "z", "bead_id"]
    with ZipFile(DATA_DIR / ARCHIVE_NAME) as archive:
        for record in conversions:
            path = Path(record["arrow_file"])
            with pa.ipc.open_file(path) as reader:
                table = reader.read_all()
            if table.column_names != expected_columns:
                raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
            if table.num_rows != CHROMATIN_BEADS:
                raise ValueError(f"{path.name}: expected {CHROMATIN_BEADS} rows")
            for column in ("x", "y", "z"):
                if table.schema.field(column).type != pa.float64():
                    raise TypeError(f"{path.name}: {column} is not float64")
            if table.schema.field("bead_id").type != pa.int64():
                raise TypeError(f"{path.name}: bead_id is not int64")
            bead_ids = table["bead_id"].to_numpy(zero_copy_only=False)
            if not np.array_equal(
                bead_ids, np.arange(1, CHROMATIN_BEADS + 1, dtype=np.int64)
            ):
                raise ValueError(f"{path.name}: bead_id is not sequential and 1-based")
            if table.schema.metadata[b"source_member"].decode() != record["source_member"]:
                raise ValueError(f"{path.name}: source member metadata mismatch")
            if table.schema.metadata[b"source_crc32"] != record["source_crc32"].encode():
                raise ValueError(f"{path.name}: source CRC metadata mismatch")

            expected_xyz = read_snapshot_records(
                archive.read(record["source_member"]), record["source_member"]
            )
            row = {
                "file": path.name,
                "stage": record["stage"],
                "NL": record["nl"],
                "NC": record["nc"],
                "ensemble": record["ensemble"],
                "rows": table.num_rows,
                "bytes": path.stat().st_size,
            }
            for axis, column in enumerate(("x", "y", "z")):
                actual = table[column].to_numpy(zero_copy_only=False)
                if not np.isfinite(actual).all():
                    raise ValueError(f"{path.name}: non-finite {column} values")
                if not np.array_equal(actual, expected_xyz[:, axis]):
                    raise ValueError(f"{path.name}: {column} differs from source")
                row[f"{column}_min"] = float(actual.min())
                row[f"{column}_max"] = float(actual.max())
            validation.append(row)
    validation
    return (validation,)


@app.cell
def _(conversions, mo, validation):
    coordinate_ranges = {
        axis: (
            min(row[f"{axis}_min"] for row in validation),
            max(row[f"{axis}_max"] for row in validation),
        )
        for axis in ("x", "y", "z")
    }
    range_text = "; ".join(
        f"**{axis}** [{limits[0]:.6g}, {limits[1]:.6g}]"
        for axis, limits in coordinate_ranges.items()
    )
    stage_summary = ", ".join(
        f"{stage}: {sum(row['stage'] == stage for row in validation)}"
        for stage in ("initial", "final")
    )
    mo.vstack(
        [
            mo.md(
                f"""
                ### Validation summary

                Validated **{len(validation)}** files ({stage_summary}), each with 5,000 rows
                and `x, y, z, bead_id`; **{sum(row['rows'] for row in validation):,} rows total**.
                `chr` and `coord` are absent by design. Across the selected outputs: {range_text}
                (simulation length units).
                """
            ),
            mo.ui.table(validation),
        ]
    )
    return (coordinate_ranges,)


@app.cell
def _(Path, conversions, mo, pa):
    example_path = Path(conversions[0]["arrow_file"])
    with pa.ipc.open_file(example_path) as preview_reader:
        preview_rows = preview_reader.read_all().slice(0, 5).to_pylist()
    mo.vstack(
        [
            mo.md(f"### First five rows of `{example_path.name}`"),
            mo.ui.table(preview_rows),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
