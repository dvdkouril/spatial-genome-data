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
        """
        # Conte et al. ecDNA trajectories → Arrow

        Convert the raw molecular-dynamics trajectories from **“Phase separation
        of ecDNA condensates establishes in-trans contact domains that boost
        selective MYC regulatory interactions”**
        ([paper DOI](https://doi.org/10.1038/s41467-026-76447-x)), deposited at
        [Zenodo 18623255](https://doi.org/10.5281/zenodo.18623255).

        Each simulation frame is a structure. One Arrow IPC file is written per
        frame, containing the ecDNA polymer beads but not the diffusing binders.
        Spatial coordinates are copied exactly as published, without unwrapping
        the periodic box or converting simulation units.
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

    # None converts every frame in every trajectory. A small integer selects
    # that many frames in sorted trajectory/timestep order for a quick trial.
    MAX_STRUCTURES = None

    SOURCE_URL = (
        "https://zenodo.org/api/records/18623255/files/"
        "raw_simulation_data.zip/content"
    )
    SOURCE_SIZE = 213_171_233
    SOURCE_MD5 = "72f87f9a5d4c32b35ef0d5a1fb7ae4ee"
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    BEADS_PER_RING = 101
    BP_PER_BEAD = 50_000
    MODEL_CHROMOSOME = "ecDNA"

    return (
        BASE_DIR,
        BEADS_PER_RING,
        BP_PER_BEAD,
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        MODEL_CHROMOSOME,
        OUT_DIR,
        SOURCE_MD5,
        SOURCE_SIZE,
        SOURCE_URL,
    )


@app.cell
def _(DATA_DIR, SOURCE_SIZE, mo):
    mo.md(
        f"""
        ## Download the trajectory container

        `raw_simulation_data.zip` is **{SOURCE_SIZE:,} bytes (203 MiB)**. It is
        cached in `{DATA_DIR.name}/`; a complete cached file is reused. Its size
        and MD5 are checked, downloads are atomic, and files over 5 GiB are
        refused. The nested trajectory ZIPs are read in memory, not extracted.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def file_md5(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "md5").hexdigest()

    def download_file(url, destination, expected_size, expected_md5, max_bytes):
        if expected_size > max_bytes:
            raise ValueError(f"Refusing download larger than 5 GiB: {destination}")
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(f"Wrong cached size for {destination}; delete it and rerun")
            if file_md5(destination) != expected_md5:
                raise ValueError(f"Wrong cached MD5 for {destination}; delete it and rerun")
            print(f"Using cached {destination.name} ({expected_size:,} bytes)")
            return "cached"

        temporary = destination.with_suffix(destination.suffix + ".part")
        for attempt in range(1, 4):
            try:
                request = Request(
                    url, headers={"User-Agent": "conte-ecdna-arrow-converter/1.0"}
                )
                with urlopen(request, timeout=180) as response, temporary.open("wb") as out:
                    shutil.copyfileobj(response, out, length=1024**2)
                if temporary.stat().st_size != expected_size:
                    raise IOError(
                        f"Incomplete download: {temporary.stat().st_size:,} "
                        f"of {expected_size:,} bytes"
                    )
                if file_md5(temporary) != expected_md5:
                    raise IOError("Downloaded MD5 does not match the Zenodo record")
                os.replace(temporary, destination)
                print(f"Downloaded {destination.name} ({expected_size:,} bytes)")
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 3:
                    raise
                print(f"Download attempt {attempt} failed; retrying")
                time.sleep(attempt * 2)
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(
    DATA_DIR,
    MAX_DOWNLOAD_BYTES,
    SOURCE_MD5,
    SOURCE_SIZE,
    SOURCE_URL,
    download_file,
):
    archive_path = DATA_DIR / "raw_simulation_data.zip"
    download_status = download_file(
        SOURCE_URL, archive_path, SOURCE_SIZE, SOURCE_MD5, MAX_DOWNLOAD_BYTES
    )
    return archive_path, download_status


@app.cell
def _(mo):
    mo.md(
        """
        ## Read the nested XYZ trajectories

        The companion code deposit defines the layout: the first `101 × n` rows
        of a frame are polymer beads, with one consecutive 101-bead block per
        ring. Any remaining rows are BRD4 binders and are excluded. The parser
        checks the declared particle count, timestep header, four-column rows,
        polymer/binder type ranges, finite coordinates, and a stable polymer
        type sequence across frames. For multi-ring systems it also checks that
        all 101-bead blocks have the same type sequence.

        Production trajectories contain 151 frames. The 30 `_saw` single-ring,
        zero-binder trajectories contain 134 frames. The code discovers counts
        from the files rather than relying on those observations.
        """
    )
    return


@app.cell
def _(BEADS_PER_RING):
    import io
    import re
    from pathlib import PurePosixPath
    from typing import NamedTuple
    from zipfile import ZipFile

    import numpy as np

    class Trajectory(NamedTuple):
        archive: str
        member: str
        rings: int
        replica: int
        saw: bool

        @property
        def beads(self):
            return BEADS_PER_RING * self.rings

        @property
        def group(self):
            return f"n={self.rings}" + ("_saw" if self.saw else "")

    def discover_trajectories(archive_path):
        pattern = re.compile(r"raw_simulation_data/n=(\d+)(_saw)?_dyn_(\d+)\.zip")
        trajectories = []
        with ZipFile(archive_path) as outer:
            for info in outer.infolist():
                match = pattern.fullmatch(info.filename)
                if match is None:
                    continue
                rings, saw, replica = int(match[1]), bool(match[2]), int(match[3])
                with outer.open(info) as nested_bytes:
                    nested_data = nested_bytes.read()
                with ZipFile(io.BytesIO(nested_data)) as nested:
                    members = [x.filename for x in nested.infolist() if x.filename.endswith(".xyz")]
                if len(members) != 1:
                    raise ValueError(f"Expected one XYZ in {info.filename}, found {members}")
                member = members[0]
                bead_match = re.fullmatch(
                    r"din_sistema_N=(\d+)\.xyz", PurePosixPath(member).name
                )
                expected_beads = BEADS_PER_RING * rings
                if bead_match is None or int(bead_match[1]) != expected_beads:
                    raise ValueError(f"Unexpected polymer size in {member}")
                trajectories.append(Trajectory(info.filename, member, rings, replica, saw))
        trajectories.sort(key=lambda x: (x.rings, x.saw, x.replica))
        if not trajectories:
            raise RuntimeError("No nested simulation trajectories found")
        return trajectories

    def iter_frames(nested_data, trajectory):
        """Yield (timestep, total particles, polymer xyz) for every XYZ frame."""
        type_signature = None
        with ZipFile(io.BytesIO(nested_data)) as nested:
            with nested.open(trajectory.member) as binary_stream:
                with io.TextIOWrapper(binary_stream, encoding="ascii") as stream:
                    while True:
                        header = stream.readline()
                        if not header:
                            break
                        if not header.strip():
                            continue
                        try:
                            total_particles = int(header.strip())
                        except ValueError as error:
                            raise ValueError(
                                f"Bad particle count in {trajectory.archive}: {header!r}"
                            ) from error
                        comment = stream.readline().strip()
                        match = re.fullmatch(r"Atoms\. Timestep:\s*(\d+)", comment)
                        if match is None:
                            raise ValueError(f"Bad timestep line: {comment!r}")
                        timestep = int(match[1])
                        if total_particles < trajectory.beads:
                            raise ValueError(f"Too few particles at timestep {timestep}")

                        xyz = np.empty((trajectory.beads, 3), dtype=np.float64)
                        polymer_types = np.empty(trajectory.beads, dtype=np.int16)
                        for index in range(total_particles):
                            line = stream.readline()
                            fields = line.split()
                            if len(fields) != 4:
                                raise ValueError(
                                    f"Bad particle row at timestep {timestep}: {line!r}"
                                )
                            particle_type = int(fields[0])
                            if index < trajectory.beads:
                                if not 1 <= particle_type <= 6:
                                    raise ValueError("Non-polymer type inside leading polymer block")
                                polymer_types[index] = particle_type
                                xyz[index] = [float(value) for value in fields[1:]]
                            elif not 7 <= particle_type <= 11:
                                raise ValueError("Polymer type found in trailing binder block")

                        if not np.isfinite(xyz).all():
                            raise ValueError(f"Non-finite coordinate at timestep {timestep}")
                        blocks = polymer_types.reshape(trajectory.rings, BEADS_PER_RING)
                        if not np.all(blocks == blocks[0]):
                            raise ValueError("Ring type sequences differ within a frame")
                        if type_signature is None:
                            type_signature = polymer_types.copy()
                        elif not np.array_equal(polymer_types, type_signature):
                            raise ValueError("Polymer row/type ordering changes between frames")
                        yield timestep, total_particles, xyz

    return Trajectory, discover_trajectories, iter_frames, np


@app.cell
def _(Trajectory, archive_path, discover_trajectories, mo):
    trajectories = discover_trajectories(archive_path)
    trajectory_groups = {}
    for discovered in trajectories:
        trajectory_groups.setdefault(discovered.group, []).append(discovered.replica)
    discovery_text = ", ".join(
        f"**{group}**: {len(replicas)} trajectories"
        for group, replicas in trajectory_groups.items()
    )
    mo.md(f"Discovered **{len(trajectories)} nested trajectories** — {discovery_text}.")
    return trajectory_groups, trajectories


@app.cell
def _(mo):
    mo.md(
        """
        ## Genomic axis and Arrow schema

        The paper specifies **50 kb per bead**, but neither the raw deposit nor
        the companion code provides an exact per-bead mapping to the composite
        ecDNA's source hg19 fragments. `chr` is therefore the explicit model
        label `ecDNA`; `coord` is an inferred **zero-based model-local** start:
        `bead_index_within_ring × 50,000`, repeated for each ring. It runs from
        0 to 5,000,000 bp. These are not WT/hg19 coordinates and the repeated
        beads on different rings represent separate ecDNA copies.

        Every output has exactly `x`, `y`, `z` (float64), `chr` (string), and
        `coord` (int64). Timestep and source provenance live in Arrow schema
        metadata, avoiding extra data columns. Coordinates remain in LAMMPS
        Lennard-Jones units of σ (the paper estimates σ ≈ 64 nm), wrapped in
        the periodic box as published.
        """
    )
    return


@app.cell
def _(BEADS_PER_RING, BP_PER_BEAD, MODEL_CHROMOSOME, mo, np):
    import pyarrow as pa

    def output_stem(trajectory, timestep):
        saw = "_saw" if trajectory.saw else ""
        return (
            f"n{trajectory.rings}{saw}_dyn_{trajectory.replica:02d}_"
            f"step_{timestep:09d}"
        )

    def model_coords(rings):
        return np.tile(
            np.arange(BEADS_PER_RING, dtype=np.int64) * BP_PER_BEAD, rings
        )

    def write_arrow(path, trajectory, timestep, total_particles, xyz):
        metadata = {
            b"paper_doi": b"10.1038/s41467-026-76447-x",
            b"dataset_doi": b"10.5281/zenodo.18623255",
            b"source_archive": trajectory.archive.encode(),
            b"source_member": trajectory.member.encode(),
            b"timestep": str(timestep).encode(),
            b"ring_count": str(trajectory.rings).encode(),
            b"replica": str(trajectory.replica).encode(),
            b"polymer_bead_count": str(trajectory.beads).encode(),
            b"excluded_binder_count": str(total_particles - trajectory.beads).encode(),
            b"coordinate_units": b"raw LAMMPS lj sigma, periodic-box wrapped; sigma ~64 nm",
            b"genomic_coordinates": b"zero-based ecDNA-model local, 50000 bp/bead; not WT hg19",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, 0], type=pa.float64()),
                pa.array(xyz[:, 1], type=pa.float64()),
                pa.array(xyz[:, 2], type=pa.float64()),
                pa.array([MODEL_CHROMOSOME] * trajectory.beads, type=pa.string()),
                pa.array(model_coords(trajectory.rings), type=pa.int64()),
            ],
            schema=schema,
        )
        temporary = path.with_name(path.name + ".tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    return model_coords, output_stem, pa, write_arrow


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, archive_path, iter_frames, output_stem, pa, trajectories, write_arrow):
    from zipfile import ZipFile as ConversionZipFile

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    conversions = []
    written = existing = 0
    with ConversionZipFile(archive_path) as outer:
        for current_trajectory in trajectories:
            if MAX_STRUCTURES is not None and len(conversions) >= MAX_STRUCTURES:
                break
            with outer.open(current_trajectory.archive) as nested_stream:
                nested_data = nested_stream.read()
            start_count = len(conversions)
            for timestep, total_particles, xyz in iter_frames(nested_data, current_trajectory):
                if MAX_STRUCTURES is not None and len(conversions) >= MAX_STRUCTURES:
                    break
                output_path = OUT_DIR / f"{output_stem(current_trajectory, timestep)}.arrow"
                if output_path.exists():
                    status = "existing"
                    existing += 1
                else:
                    write_arrow(output_path, current_trajectory, timestep, total_particles, xyz)
                    status = "written"
                    written += 1
                conversions.append(
                    {
                        "file": output_path.name,
                        "path": output_path,
                        "group": current_trajectory.group,
                        "trajectory": current_trajectory.archive,
                        "replica": current_trajectory.replica,
                        "rings": current_trajectory.rings,
                        "timestep": timestep,
                        "rows": current_trajectory.beads,
                        "binders_excluded": total_particles - current_trajectory.beads,
                        "status": status,
                    }
                )
            print(f"{current_trajectory.group} replica {current_trajectory.replica}: {len(conversions) - start_count} frames")
    print(f"Selected {len(conversions):,} structures: {written:,} written, {existing:,} reused")
    return conversions, existing, written


@app.cell
def _(mo):
    mo.md(
        """
        ## Validate the results

        Read every selected Arrow file back, require the exact five-column
        schema, and check row count, timestep metadata, model coordinates,
        chromosome labels, and finite values. Then report file counts, rows,
        and spatial ranges by simulation group, plus a few actual rows.
        """
    )
    return


@app.cell
def _(BEADS_PER_RING, BP_PER_BEAD, MODEL_CHROMOSOME, conversions, model_coords, np, pa):
    validation = []
    preview_rows = []
    for record in conversions:
        arrow_path = record["path"]
        with pa.ipc.open_file(str(arrow_path)) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"{arrow_path.name}: wrong columns {table.column_names}")
        expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
        if table.schema.types != expected_types:
            raise TypeError(f"{arrow_path.name}: wrong column types {table.schema.types}")
        if table.num_rows != record["rings"] * BEADS_PER_RING:
            raise ValueError(f"{arrow_path.name}: wrong row count")
        if table.schema.metadata[b"timestep"] != str(record["timestep"]).encode():
            raise ValueError(f"{arrow_path.name}: timestep metadata mismatch")
        if set(table["chr"].to_pylist()) != {MODEL_CHROMOSOME}:
            raise ValueError(f"{arrow_path.name}: wrong chromosome labels")
        expected_coord = model_coords(record["rings"])
        if not np.array_equal(table["coord"].to_numpy(), expected_coord):
            raise ValueError(f"{arrow_path.name}: wrong model-local genomic coordinates")

        checked = dict(record)
        for axis in "xyz":
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{arrow_path.name}: non-finite {axis} coordinates")
            checked[f"{axis}_range"] = (float(values.min()), float(values.max()))
        validation.append(checked)
        if len(preview_rows) < 5:
            preview_rows.extend(table.slice(0, 5 - len(preview_rows)).to_pylist())

    group_summaries = []
    for group in sorted({record["group"] for record in validation}):
        records = [record for record in validation if record["group"] == group]
        summary = {
            "group": group,
            "files": len(records),
            "trajectories": len({record["trajectory"] for record in records}),
            "rows_per_file": ", ".join(str(x) for x in sorted({r["rows"] for r in records})),
            "total_polymer_rows": sum(record["rows"] for record in records),
            "first_timestep": min(record["timestep"] for record in records),
            "last_timestep": max(record["timestep"] for record in records),
        }
        for axis in "xyz":
            summary[f"{axis}_range"] = (
                min(record[f"{axis}_range"][0] for record in records),
                max(record[f"{axis}_range"][1] for record in records),
            )
        group_summaries.append(summary)

    global_ranges = {
        axis: (
            min(record[f"{axis}_range"][0] for record in validation),
            max(record[f"{axis}_range"][1] for record in validation),
        )
        for axis in "xyz"
    } if validation else {}

    print(f"Validated {len(validation):,} Arrow files and {sum(r['rows'] for r in validation):,} polymer rows")
    print(f"Global coordinate ranges: {global_ranges}")
    for summary in group_summaries:
        print(summary)
    print("First rows:", preview_rows)
    return global_ranges, group_summaries, preview_rows, validation


@app.cell
def _(MAX_STRUCTURES, global_ranges, group_summaries, mo, preview_rows, validation):
    lines = [
        f"Validated **{len(validation):,} Arrow files** containing "
        f"**{sum(record['rows'] for record in validation):,} polymer beads** "
        f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`).",
        "",
        "| Group | Files | Trajectories represented | Rows/file | Timesteps represented | x range | y range | z range |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for group_summary in group_summaries:
        ranges = [
            f"{group_summary[f'{axis}_range'][0]:.4g} … {group_summary[f'{axis}_range'][1]:.4g}"
            for axis in "xyz"
        ]
        lines.append(
            f"| {group_summary['group']} | {group_summary['files']:,} | {group_summary['trajectories']} | "
            f"{group_summary['rows_per_file']} | {group_summary['first_timestep']:,}–{group_summary['last_timestep']:,} | "
            + " | ".join(ranges)
            + " |"
        )
    if global_ranges:
        lines.extend(["", f"Global spatial ranges: `{global_ranges}`"])
    else:
        lines.extend(["", "No structures selected; choose a positive limit or `None`."])

    summary_view = mo.vstack(
        [
            mo.md("\n".join(lines)),
            mo.md("**First five rows** (spatial units are raw simulation σ; coordinates are model-local bp):"),
            mo.ui.table(preview_rows),
        ]
    )
    summary_view
    return (summary_view,)


if __name__ == "__main__":
    app.run()
