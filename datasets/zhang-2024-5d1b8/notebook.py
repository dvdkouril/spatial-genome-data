# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "remotezip"]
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
        # Zhang et al. (2024): nucleosome-array particles to Arrow

        Convert the 223 fitted atomic models in
        [figshare 25658517](https://doi.org/10.6084/m9.figshare.25658517), accompanying
        **“Angle between DNA linker and nucleosome core particle regulates array
        compaction revealed by individual-particle cryo-electron tomography”**
        ([paper DOI](https://doi.org/10.1038/s41467-024-48305-1)).

        These are individual-particle cryo-ET models of in-vitro mono-, di-, tri-, and
        tetranucleosome arrays. Each particle becomes one Arrow IPC file containing one
        point per DNA base pair. Histone atoms are not part of the DNA trace and are
        omitted.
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

    # None converts all 223 particles. Set to a small non-negative integer for a trial.
    # Earlier outputs are not deleted; selected outputs are replaced atomically.
    MAX_STRUCTURES = None

    OUTER_URL = "https://ndownloader.figshare.com/files/45770289"
    OUTER_SIZE = 7_374_942_722
    PDB_MEMBER = (
        "SupFig12-223_Particles/"
        "SupFig12-223_Paticle_Model_PDBs.zip"  # "Paticle" is the source's spelling
    )
    PDB_ARCHIVE_NAME = "SupFig12-223_Paticle_Model_PDBs.zip"
    PDB_ARCHIVE_SIZE = 190_213_407
    EXPECTED_PARTICLES = 223

    return (
        BASE_DIR,
        DATA_DIR,
        EXPECTED_PARTICLES,
        MAX_STRUCTURES,
        OUTER_SIZE,
        OUTER_URL,
        OUT_DIR,
        PDB_ARCHIVE_NAME,
        PDB_ARCHIVE_SIZE,
        PDB_MEMBER,
    )


@app.cell
def _(DATA_DIR, OUTER_SIZE, PDB_ARCHIVE_SIZE, mo):
    mo.md(
        f"""
        ## Fetch only the nested coordinate archive

        `SupFig12-223_Particles.zip` is **{OUTER_SIZE / 1e9:.2f} GB**, too large to
        download as one file under this project's limits. Its ZIP64 central directory
        and members support HTTP range requests. `remotezip` reads that directory and
        retrieves only the deflated PDB member: **181.3 MB transferred**, producing
        `{DATA_DIR.name}/SupFig12-223_Paticle_Model_PDBs.zip`
        (**{PDB_ARCHIVE_SIZE / 1e6:.1f} MB**). The outer archive itself, raw tilt series,
        density maps, and EMDB reports are not downloaded.

        The cached nested archive is reused when its size matches. ZIP CRC checks below
        validate every member; downloads and replacements are atomic.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    import time

    from remotezip import RemoteZip

    def fetch_nested_archive(url, member_name, destination, expected_size):
        """Range-download one nested ZIP member, or reuse a size-checked cache."""
        if expected_size > 5_000_000_000:
            raise ValueError("Refusing to download a file larger than 5 GB")
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has the wrong size; delete it and rerun."
                )
            return "cached"

        temporary = destination.with_name(destination.name + ".part")
        for attempt in range(3):
            try:
                with RemoteZip(url) as outer:
                    info = outer.getinfo(member_name)
                    if info.file_size != expected_size:
                        raise ValueError(
                            f"Remote member is {info.file_size:,} bytes, "
                            f"expected {expected_size:,}"
                        )
                    with outer.open(info) as source, temporary.open("wb") as target:
                        shutil.copyfileobj(source, target, length=1024 * 1024)
                if temporary.stat().st_size != expected_size:
                    raise OSError(f"Incomplete nested archive: {temporary}")
                os.replace(temporary, destination)
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        raise AssertionError("unreachable")

    return fetch_nested_archive, os


@app.cell
def _(
    DATA_DIR,
    OUTER_URL,
    PDB_ARCHIVE_NAME,
    PDB_ARCHIVE_SIZE,
    PDB_MEMBER,
    fetch_nested_archive,
):
    pdb_archive_path = DATA_DIR / PDB_ARCHIVE_NAME
    archive_status = fetch_nested_archive(
        OUTER_URL, PDB_MEMBER, pdb_archive_path, PDB_ARCHIVE_SIZE
    )
    print(f"{archive_status}: {pdb_archive_path.name}")
    return (pdb_archive_path,)


@app.cell
def _(EXPECTED_PARTICLES, MAX_STRUCTURES, pdb_archive_path):
    import re
    import zipfile

    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    with zipfile.ZipFile(pdb_archive_path) as _archive:
        bad_member = _archive.testzip()
        if bad_member is not None:
            raise ValueError(f"CRC check failed for {bad_member}; delete the cached ZIP")
        sources = []
        for info in _archive.infolist():
            match = re.fullmatch(
                r"SupFig12-223-Paticle_FittingModel_PDBs/"
                r"Particle_(\d{3})_model\.pdb",
                info.filename,
            )
            if match:
                sources.append(
                    {
                        "model_id": int(match.group(1)),
                        "member": info.filename,
                        "source_bytes": info.file_size,
                    }
                )

    sources.sort(key=lambda source: source["model_id"])
    if [source["model_id"] for source in sources] != list(
        range(1, EXPECTED_PARTICLES + 1)
    ):
        raise ValueError(f"Expected Particle_001 through Particle_{EXPECTED_PARTICLES:03d}")
    selected_sources = (
        sources if MAX_STRUCTURES is None else sources[:MAX_STRUCTURES]
    )
    print(
        f"Validated {len(sources)} PDBs; selected {len(selected_sources)} "
        f"({sum(s['source_bytes'] for s in sources):,} uncompressed PDB bytes)"
    )
    return selected_sources, sources, zipfile


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Reduce atomic DNA models to base-pair traces

        Every PDB uses chain `X`, so `TER` records—not chain IDs—separate molecules.
        The parser identifies the two segments whose residues are DNA (`DA`, `DC`,
        `DG`, `DT`, including `5`/`3` terminal suffixes). It checks that:

        - both strands have the same number of residues and contiguous source residue
          numbers;
        - each residue has exactly one C1′ atom;
        - the second strand is the reverse complement of the first; and
        - all selected coordinates are finite.

        For base pair *i*, `x,y,z` is the midpoint of C1′ on forward-strand residue
        *i* and C1′ on the corresponding residue of the reversed second strand. This
        is a transparent DNA-bead approximation, not a fitted helical axis. The two
        published C1′ coordinates are averaged without rescaling or rigid-body
        alignment; units remain PDB **ångströms**.

        `model_id` is the particle number. `bp_index` is the **1-based construct-local
        DNA index**, retained to make row order explicit. It is deliberately not named
        `coord`: these engineered 601-positioning-sequence constructs have no source
        chromosome, genome assembly, or genomic offset. Both `chr` and `coord` are
        therefore omitted rather than populated with misleading genomic positions.
        """
    )
    return


@app.cell
def _(os, zipfile):
    import io

    import numpy as np
    import pyarrow as pa

    DNA_BASES = {"DA", "DC", "DG", "DT"}
    COMPLEMENT = {"DA": "DT", "DT": "DA", "DC": "DG", "DG": "DC"}
    ARRAY_TYPES = {
        456: "mononucleosome",
        632: "dinucleosome",
        818: "trinucleosome",
        1004: "tetranucleosome",
        1008: "tetranucleosome",
    }

    def read_base_pair_midpoints(archive, member):
        """Read one PDB member and return base-pair midpoints and source metadata."""
        segments = []
        segment = []
        current_residue = None
        model_records = 0

        with archive.open(member) as raw, io.TextIOWrapper(raw, encoding="ascii") as lines:
            for line_number, line in enumerate(lines, start=1):
                if line.startswith("MODEL "):
                    model_records += 1
                if line.startswith("ATOM  "):
                    residue_name = line[17:20].strip()
                    residue_key = (line[21], line[22:27], residue_name)
                    if residue_key != current_residue:
                        segment.append(
                            {
                                "base": residue_name[:2],
                                "residue_number": int(line[22:26]),
                                "insertion_code": line[26],
                                "c1_atoms": [],
                            }
                        )
                        current_residue = residue_key
                    if line[12:16].strip() == "C1'":
                        try:
                            xyz = [
                                float(line[start:end])
                                for start, end in ((30, 38), (38, 46), (46, 54))
                            ]
                        except ValueError as error:
                            raise ValueError(
                                f"Bad C1' coordinates at {member}:{line_number}"
                            ) from error
                        segment[-1]["c1_atoms"].append(xyz)
                elif line.startswith("TER"):
                    if segment:
                        segments.append(segment)
                    segment = []
                    current_residue = None
        if segment:
            segments.append(segment)
        if model_records > 1:
            raise ValueError(f"Expected one PDB model in {member}")

        dna = [
            candidate
            for candidate in segments
            if candidate and all(r["base"] in DNA_BASES for r in candidate)
        ]
        if len(dna) != 2:
            raise ValueError(f"Expected two TER-delimited DNA strands in {member}; got {len(dna)}")
        forward, reverse = dna
        if len(forward) != len(reverse) or not forward:
            raise ValueError(f"DNA strands have different lengths in {member}")

        base_pairs = len(forward)
        for strand_index, strand in enumerate(dna):
            expected_numbers = list(
                range(1 + strand_index * base_pairs, 1 + (strand_index + 1) * base_pairs)
            )
            actual_numbers = [residue["residue_number"] for residue in strand]
            if actual_numbers != expected_numbers or any(
                residue["insertion_code"] != " " for residue in strand
            ):
                raise ValueError(f"Non-contiguous or inserted DNA residues in {member}")
            for residue in strand:
                if len(residue["c1_atoms"]) != 1:
                    raise ValueError(
                        f"Expected one C1' atom for {member} residue "
                        f"{residue['residue_number']}"
                    )

        for index, (left, right) in enumerate(zip(forward, reversed(reverse)), start=1):
            if COMPLEMENT[left["base"]] != right["base"]:
                raise ValueError(f"Non-complementary base pair {index} in {member}")

        forward_xyz = np.asarray(
            [residue["c1_atoms"][0] for residue in forward], dtype=np.float64
        )
        reverse_xyz = np.asarray(
            [residue["c1_atoms"][0] for residue in reversed(reverse)], dtype=np.float64
        )
        midpoints = (forward_xyz + reverse_xyz) / 2.0
        if midpoints.shape != (base_pairs, 3) or not np.isfinite(midpoints).all():
            raise ValueError(f"Invalid base-pair coordinates in {member}")
        return midpoints, ARRAY_TYPES.get(base_pairs, "unclassified")

    def convert_particle(archive, source, destination):
        coordinates, array_type = read_base_pair_midpoints(archive, source["member"])
        base_pairs = coordinates.shape[0]
        model_id = source["model_id"]
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("model_id", pa.int64(), nullable=False),
                pa.field("bp_index", pa.int64(), nullable=False),
            ],
            metadata={
                b"paper_doi": b"10.1038/s41467-024-48305-1",
                b"dataset_doi": b"10.6084/m9.figshare.25658517",
                b"source_member": source["member"].encode(),
                b"particle_id": str(model_id).encode(),
                b"array_type": array_type.encode(),
                b"coordinate_units": b"angstrom",
                b"coordinate_reduction": (
                    b"midpoint of complementary DNA C1' atoms; second strand reversed"
                ),
                b"bp_index": b"1-based construct-local source DNA index; not a genomic coordinate",
                b"chr_and_coord": b"omitted: no genome assembly, chromosome, or genomic offset",
            },
        )
        table = pa.Table.from_arrays(
            [pa.array(coordinates[:, axis], type=pa.float64()) for axis in range(3)]
            + [
                pa.array(np.full(base_pairs, model_id, dtype=np.int64), type=pa.int64()),
                pa.array(np.arange(1, base_pairs + 1, dtype=np.int64), type=pa.int64()),
            ],
            schema=schema,
        )

        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "model_id": model_id,
            "path": destination,
            "rows": base_pairs,
            "array_type": array_type,
        }

    return ARRAY_TYPES, convert_particle, np, pa


@app.cell
def _(OUT_DIR, convert_particle, pdb_archive_path, selected_sources, zipfile):
    written = []
    with zipfile.ZipFile(pdb_archive_path) as _archive:
        for index, source in enumerate(selected_sources, start=1):
            destination = OUT_DIR / f"particle_{source['model_id']:03d}.arrow"
            written.append(convert_particle(_archive, source, destination))
            if index % 25 == 0 or index == len(selected_sources):
                print(f"Converted {index}/{len(selected_sources)} selected particles")
    return (written,)


@app.cell
def _(ARRAY_TYPES, mo, written):
    from collections import Counter

    observed_lengths = Counter(record["rows"] for record in written)
    length_text = ", ".join(
        f"{length} bp: {observed_lengths[length]}"
        for length in sorted(observed_lengths)
    )
    expected_types = set(ARRAY_TYPES.values())
    if any(record["array_type"] not in expected_types for record in written):
        raise ValueError("A selected particle has an unexpected DNA length")
    mo.md(
        f"""
        ## Write and verify Arrow IPC files

        Each selected particle is written with `pyarrow.ipc.new_file` as
        `out/particle_NNN.arrow`. Columns are non-null `x`, `y`, `z` (float64),
        `model_id` (int64), and `bp_index` (int64). Provenance and the coordinate
        reduction are stored in Arrow schema metadata.

        This run selected **{len(written)} particles**. Observed DNA lengths:
        **{length_text or 'none'}**. The published methods give nominal construct lengths
        456, 632, 818, and 1008 bp. The archive itself additionally contains 67
        tetranucleosome models with **1004 bp**; these are retained as published, not
        padded or reindexed to the nominal 1008-bp design.

        The next cell reopens every selected output and checks its schema, row count,
        sequential `bp_index`, constant `model_id`, and finite coordinates.
        """
    )
    return


@app.cell
def _(np, pa, written):
    output_stats = []
    previews = {}
    for record in written:
        with pa.ipc.open_file(str(record["path"])) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z", "model_id", "bp_index"]:
            raise ValueError(f"Wrong columns in {record['path']}")
        if table.schema.types != [
            pa.float64(),
            pa.float64(),
            pa.float64(),
            pa.int64(),
            pa.int64(),
        ]:
            raise ValueError(f"Wrong Arrow types in {record['path']}")
        null_count = sum(column.null_count for column in table.columns)
        if table.num_rows != record["rows"] or null_count != 0:
            raise ValueError(f"Wrong row/null count in {record['path']}")
        xyz = np.column_stack(
            [table[name].to_numpy(zero_copy_only=False) for name in ("x", "y", "z")]
        )
        indices = table["bp_index"].to_numpy(zero_copy_only=False)
        model_ids = table["model_id"].to_numpy(zero_copy_only=False)
        if not np.isfinite(xyz).all():
            raise ValueError(f"Non-finite output coordinates in {record['path']}")
        if not np.array_equal(indices, np.arange(1, record["rows"] + 1)):
            raise ValueError(f"Non-sequential bp_index in {record['path']}")
        if not np.all(model_ids == record["model_id"]):
            raise ValueError(f"Wrong model_id in {record['path']}")
        output_stats.append(
            {
                **record,
                "x_range": (float(xyz[:, 0].min()), float(xyz[:, 0].max())),
                "y_range": (float(xyz[:, 1].min()), float(xyz[:, 1].max())),
                "z_range": (float(xyz[:, 2].min()), float(xyz[:, 2].max())),
                "output_bytes": record["path"].stat().st_size,
            }
        )
        if record is written[0] or record is written[-1]:
            previews[record["model_id"]] = table.slice(0, 5).to_pylist()
    print(f"Reopened and validated {len(output_stats)} Arrow files")
    return output_stats, previews


@app.cell
def _(mo, output_stats, previews):
    if output_stats:
        total_rows = sum(record["rows"] for record in output_stats)
        total_bytes = sum(record["output_bytes"] for record in output_stats)
        ranges = {
            axis: (
                min(record[f"{axis}_range"][0] for record in output_stats),
                max(record[f"{axis}_range"][1] for record in output_stats),
            )
            for axis in ("x", "y", "z")
        }
        range_text = "; ".join(
            f"{axis} [{bounds[0]:.3f}, {bounds[1]:.3f}] Å"
            for axis, bounds in ranges.items()
        )
        summary = mo.md(
            f"""
            ### Verified output summary

            **{len(output_stats)} structures**, **{total_rows:,} base-pair rows**, and
            **{total_bytes / 1e6:.2f} MB** of uncompressed Arrow IPC data.
            Global coordinate ranges: {range_text}. `chr` and genomic `coord` are absent
            by design. Below are the first five rows of the first and last selected models.
            """
        )
        tables = [
            mo.vstack([mo.md(f"`particle_{model_id:03d}.arrow`"), mo.ui.table(rows)])
            for model_id, rows in previews.items()
        ]
        _ = mo.vstack([summary, *tables])
    else:
        _ = mo.md("No structures selected; there are no output rows to preview.")
    return


if __name__ == "__main__":
    app.run()
