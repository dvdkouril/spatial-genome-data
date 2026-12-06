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
        # Meng et al. (2021): NucDynamics genome models to Arrow

        Convert [TheMengLab/Nuc_3D_structure_Cell1](https://github.com/TheMengLab/Nuc_3D_structure_Cell1),
        accompanying **“Si-C is a method for inferring super-resolution intact genome
        structure from single-cell Hi-C data”**
        ([10.1038/s41467-021-24662-z](https://doi.org/10.1038/s41467-021-24662-z)).
        Despite the paper's title, this particular deposit contains the **NucDynamics**
        comparison models, not the Si-C models. The paper's Data Availability statement
        distinguishes the two repositories.

        The 160 models represent intact genomes of G1-phase haploid mouse ES cell 1:
        20 replicas at each of 10, 20, 40, 80, 160, 320, 640, and 1280 kb resolution.
        Each PDB file becomes one Arrow IPC file that uchimata can read.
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

    # Use None for all 160. The selection is replica-major and resolution-descending,
    # so MAX_STRUCTURES = 8 converts one small-to-large example at every resolution.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    SOURCE_COMMIT = "6a1fb6f556c3641be8e4e19ee2c11d84fafbbc69"
    ARCHIVE_NAME = f"Nuc_3D_structure_Cell1-{SOURCE_COMMIT}.zip"
    ARCHIVE_PATH = DATA_DIR / ARCHIVE_NAME
    ARCHIVE_URL = (
        "https://codeload.github.com/TheMengLab/Nuc_3D_structure_Cell1/"
        f"zip/{SOURCE_COMMIT}"
    )
    EXPECTED_ARCHIVE_BYTES = 180_568_091
    EXPECTED_PDB_BYTES = 934_078_960

    mo.md(
        f"""
        ## Download the source archive

        Download the repository at immutable commit `{SOURCE_COMMIT[:12]}` into
        `{DATA_DIR.name}/`. The ZIP is **{EXPECTED_ARCHIVE_BYTES:,} bytes** (172.2 MiB);
        its 160 PDB members occupy **{EXPECTED_PDB_BYTES:,} bytes** (890.7 MiB)
        uncompressed. Existing complete downloads are reused. Reading members directly
        from the ZIP avoids both 160 raw-file requests and a second uncompressed copy.
        """
    )
    return (
        ARCHIVE_NAME,
        ARCHIVE_PATH,
        ARCHIVE_URL,
        EXPECTED_ARCHIVE_BYTES,
        EXPECTED_PDB_BYTES,
        SOURCE_COMMIT,
    )


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_archive(url, destination, expected_size):
        """Download atomically, or reuse a cached archive of the expected size."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and run this cell again."
                )
            return "cached"

        request = Request(
            url, headers={"User-Agent": "meng-2021-arrow-converter/1.0"}
        )
        temporary = destination.with_suffix(".zip.part")
        try:
            with urlopen(request, timeout=90) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded archive has {actual_size:,} bytes; expected "
                    f"{expected_size:,}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_archive,)


@app.cell
def _(ARCHIVE_PATH, ARCHIVE_URL, EXPECTED_ARCHIVE_BYTES, download_archive):
    download_status = download_archive(
        ARCHIVE_URL, ARCHIVE_PATH, EXPECTED_ARCHIVE_BYTES
    )
    print(f"{download_status}: {ARCHIVE_PATH.name}")
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Inventory the PDB structures

        The pinned archive is expected to contain exactly one replica 1–20 for every
        resolution. Structures are ordered by replica and then from coarse to fine
        resolution; this makes a small `MAX_STRUCTURES` trial cover different model
        sizes instead of converting only the first directory.
        """
    )
    return


@app.cell
def _():
    import re
    import zipfile
    from pathlib import PurePosixPath

    RESOLUTIONS_KB = (10, 20, 40, 80, 160, 320, 640, 1280)

    def discover_structures(archive_path):
        member_pattern = re.compile(
            r"^[^/]+/(?P<resolution>[0-9]+)kb/conf_replica(?P<replica>[0-9]+)\.pdb$"
        )
        structures = []
        with zipfile.ZipFile(archive_path) as archive:
            bad_crc = archive.testzip()
            if bad_crc is not None:
                raise ValueError(f"Archive CRC check failed at {bad_crc}; re-download it")
            for info in archive.infolist():
                if info.is_dir():
                    continue
                match = member_pattern.fullmatch(info.filename)
                if match is None:
                    raise ValueError(f"Unexpected source member: {info.filename}")
                resolution = int(match.group("resolution"))
                replica = int(match.group("replica"))
                if resolution not in RESOLUTIONS_KB or not 1 <= replica <= 20:
                    raise ValueError(f"Unexpected structure path: {info.filename}")
                relative_path = str(PurePosixPath(*PurePosixPath(info.filename).parts[-2:]))
                structures.append(
                    {
                        "name": f"cell1_{resolution}kb_replica{replica:02d}",
                        "member": info.filename,
                        "source": relative_path,
                        "resolution_kb": resolution,
                        "replica": replica,
                        "source_bytes": info.file_size,
                    }
                )

        expected = {
            (resolution, replica)
            for resolution in RESOLUTIONS_KB
            for replica in range(1, 21)
        }
        observed = {(row["resolution_kb"], row["replica"]) for row in structures}
        if len(structures) != 160 or observed != expected:
            missing = sorted(expected - observed)
            extra = sorted(observed - expected)
            raise ValueError(
                f"Expected 160 unique structures, found {len(structures)}; "
                f"missing={missing}, extra={extra}"
            )
        structures.sort(key=lambda row: (row["replica"], -row["resolution_kb"]))
        return structures

    return RESOLUTIONS_KB, discover_structures


@app.cell
def _(ARCHIVE_PATH, EXPECTED_PDB_BYTES, discover_structures):
    structures = discover_structures(ARCHIVE_PATH)
    if sum(row["source_bytes"] for row in structures) != EXPECTED_PDB_BYTES:
        raise ValueError("PDB member sizes do not match the inspected source archive")
    print(f"Found {len(structures)} PDB structures")
    return (structures,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Interpret the nonstandard PDB records

        * Standard PDB columns supply `x`, `y`, and `z`, unchanged apart from conversion
          to float64. Their units are not documented (in particular, they are not assumed
          to be Angstroms).
        * Chain IDs encode chromosomes by order: **a–s → chr1–chr19**, **t → chrX**, and
          **u → chrY**. This mapping is inferred from chain lengths/order; neither the
          repository nor the linked paper specifies an assembly.
        * The nonstandard final integer is copied to `coord`, the genomic bin start in bp.
          It is authoritative: PDB residue numbers do not consistently encode genomic
          position. Empty bins are not introduced where the source has gaps.
        * Atom serials above 99,999 overflow the five-character PDB serial field and shift
          subsequent columns by one byte. The parser measures this overflow instead of
          blindly using fixed offsets, which matters for the 10 and 20 kb models.
        * Every published bead is retained, including one chain-u/chrY bead at `coord = 0`
          per model. It appears to be a placeholder and is often a large spatial outlier;
          downstream display code may filter it if desired.

        Resolution, replica, provenance, mapping caveats, and placeholder status are also
        stored as Arrow schema metadata.
        """
    )
    return


@app.cell
def _():
    import math
    import pyarrow as pa

    CHAIN_TO_CHR = {
        **{chr(ord("a") + index): f"chr{index + 1}" for index in range(19)},
        "t": "chrX",
        "u": "chrY",
    }

    def pdb_member_to_table(archive_path, structure, source_commit):
        """Read one PDB member, including its overflowing atom serial fields."""
        import zipfile

        x_values, y_values, z_values = [], [], []
        chromosomes, coordinates = [], []
        model_count = 0
        endmdl_count = 0
        serial_count = 0
        last_coordinate = {}
        resolution_bp = structure["resolution_kb"] * 1000

        with zipfile.ZipFile(archive_path) as archive, archive.open(
            structure["member"]
        ) as source:
            for line in source:
                if line.startswith(b"MODEL"):
                    model_count += 1
                    continue
                if line.startswith(b"ENDMDL"):
                    endmdl_count += 1
                    continue
                if not line.startswith(b"HETATM"):
                    continue

                serial_token = line[6:].split(None, 1)[0]
                if not serial_token.isdigit():
                    raise ValueError(f"Bad atom serial in {structure['source']}: {line!r}")
                serial = int(serial_token)
                serial_count += 1
                if serial != serial_count:
                    raise ValueError(
                        f"Non-sequential atom serial {serial} in {structure['source']}"
                    )
                # Five digits fit columns 7–11. Larger serials shift the rest of
                # this nonstandard PDB line right by the number of excess digits.
                offset = max(0, len(serial_token) - 5)
                if line[17 + offset : 20 + offset] != b"chr":
                    raise ValueError(f"Unexpected residue in {structure['source']}: {line!r}")
                chain = line[21 + offset : 22 + offset].decode("ascii")
                if chain not in CHAIN_TO_CHR:
                    raise ValueError(f"Unknown chain {chain!r} in {structure['source']}")

                xyz = tuple(
                    float(line[start + offset : start + offset + 8])
                    for start in (30, 38, 46)
                )
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"Non-finite coordinate in {structure['source']}")
                coordinate = int(line[78 + offset : 90 + offset])
                if coordinate < 0 or coordinate % resolution_bp != 0:
                    raise ValueError(
                        f"Invalid bin start {coordinate} for {resolution_bp}-bp bins "
                        f"in {structure['source']}"
                    )
                if coordinate <= last_coordinate.get(chain, -1):
                    raise ValueError(
                        f"Coordinates are not strictly increasing within chain {chain} "
                        f"in {structure['source']}"
                    )
                last_coordinate[chain] = coordinate

                x_values.append(xyz[0])
                y_values.append(xyz[1])
                z_values.append(xyz[2])
                chromosomes.append(CHAIN_TO_CHR[chain])
                coordinates.append(coordinate)

        if model_count != 1 or endmdl_count != 1 or serial_count == 0:
            raise ValueError(
                f"Expected one nonempty MODEL in {structure['source']}; got "
                f"MODEL={model_count}, ENDMDL={endmdl_count}, atoms={serial_count}"
            )
        if set(chromosomes) != set(CHAIN_TO_CHR.values()):
            raise ValueError(f"Missing chromosome chain in {structure['source']}")
        if chromosomes.count("chrY") != 1 or coordinates[-1] != 0:
            raise ValueError(f"Unexpected chrY placeholder in {structure['source']}")
        if len(last_coordinate) != 21:
            raise ValueError(f"Expected 21 chains in {structure['source']}")

        metadata = {
            b"paper_doi": b"10.1038/s41467-021-24662-z",
            b"dataset_url": (
                b"https://github.com/TheMengLab/Nuc_3D_structure_Cell1"
            ),
            b"source_commit": source_commit.encode(),
            b"source_member": structure["source"].encode(),
            b"method": b"NucDynamics",
            b"cell": b"G1-phase haploid mouse ES cell 1",
            b"resolution_bp": str(resolution_bp).encode(),
            b"replica": str(structure["replica"]).encode(),
            b"genome_assembly": b"not specified in source repository or linked paper",
            b"chromosome_mapping": (
                b"inferred: PDB chains a-s to chr1-chr19, t to chrX, u to chrY"
            ),
            b"coord": b"trailing PDB integer; genomic bin start in bp; gaps retained",
            b"coordinate_units": b"unspecified; values copied unchanged from PDB",
            b"chrY_placeholder": b"one bead at coord 0 retained as published",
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
        return pa.Table.from_arrays(
            [
                pa.array(x_values, type=pa.float64()),
                pa.array(y_values, type=pa.float64()),
                pa.array(z_values, type=pa.float64()),
                pa.array(chromosomes, type=pa.string()),
                pa.array(coordinates, type=pa.int64()),
            ],
            schema=schema,
        )

    def convert_structure(archive_path, out_dir, structure, source_commit):
        table = pdb_member_to_table(archive_path, structure, source_commit)
        destination = out_dir / f"{structure['name']}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            **structure,
            "rows": table.num_rows,
            "arrow_file": destination,
            "arrow_bytes": destination.stat().st_size,
        }

    return CHAIN_TO_CHR, convert_structure, pa, pdb_member_to_table


@app.cell
def _(MAX_STRUCTURES, mo, structures):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_structures = (
        structures if MAX_STRUCTURES is None else structures[:MAX_STRUCTURES]
    )
    mo.md(
        f"Selected **{len(selected_structures)}** of **{len(structures)}** structures "
        f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
    )
    return (selected_structures,)


@app.cell
def _(
    ARCHIVE_PATH,
    OUT_DIR,
    SOURCE_COMMIT,
    convert_structure,
    selected_structures,
):
    conversions = []
    for index, structure in enumerate(selected_structures, start=1):
        print(
            f"[{index}/{len(selected_structures)}] {structure['source']} "
            f"({structure['source_bytes']:,} PDB bytes)"
        )
        conversions.append(
            convert_structure(ARCHIVE_PATH, OUT_DIR, structure, SOURCE_COMMIT)
        )
    print(f"Wrote {len(conversions)} Arrow files to {OUT_DIR}")
    return (conversions,)


@app.cell
def _(conversions, mo):
    mo.ui.table(
        [
            {
                "file": row["arrow_file"].name,
                "source": row["source"],
                "rows": row["rows"],
                "PDB bytes": row["source_bytes"],
                "Arrow bytes": row["arrow_bytes"],
            }
            for row in conversions
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow files

        Read every result back with Arrow IPC, require the five expected columns and
        types, and check row counts, non-null values, finite XYZ coordinates, and source
        metadata. The table below also reports coordinate and genomic-position ranges.
        """
    )
    return


@app.cell
def _(conversions, pa):
    import numpy as np

    validation = []
    for record in conversions:
        path = record["arrow_file"]
        with pa.ipc.open_file(path) as _reader:
            table = _reader.read_all()
        if table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"{path.name}: wrong columns {table.column_names}")
        expected_types = [pa.float64()] * 3 + [pa.string(), pa.int64()]
        if table.schema.types != expected_types:
            raise TypeError(f"{path.name}: wrong column types {table.schema.types}")
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count changed during Arrow round-trip")
        if any(table[column].null_count for column in table.column_names):
            raise ValueError(f"{path.name}: unexpected null value")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} values")
            ranges[column] = (float(values.min()), float(values.max()))
        metadata = table.schema.metadata
        if metadata[b"resolution_bp"] != str(record["resolution_kb"] * 1000).encode():
            raise ValueError(f"{path.name}: resolution metadata mismatch")
        if metadata[b"replica"] != str(record["replica"]).encode():
            raise ValueError(f"{path.name}: replica metadata mismatch")
        if metadata[b"source_member"] != record["source"].encode():
            raise ValueError(f"{path.name}: source metadata mismatch")

        coordinates = table["coord"].to_numpy(zero_copy_only=False)
        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "chromosomes": len(set(table["chr"].to_pylist())),
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "coord_range": (int(coordinates.min()), int(coordinates.max())),
            }
        )

    overall = {
        "structures": len(validation),
        "rows": sum(row["rows"] for row in validation),
        "Arrow bytes": sum(record["arrow_bytes"] for record in conversions),
        **{
            f"{axis}_{bound}": (
                min(row[f"{axis}_range"][0] for row in validation)
                if bound == "min"
                else max(row[f"{axis}_range"][1] for row in validation)
            )
            for axis in ("x", "y", "z")
            for bound in ("min", "max")
        },
    }
    return np, overall, validation


@app.cell
def _(mo, overall, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{overall['structures']}** Arrow files with "
                f"**{overall['rows']:,} rows** and **{overall['Arrow bytes']:,} bytes** "
                "in total. Coordinate bounds include the retained chrY placeholder."
            ),
            mo.ui.table([overall]),
            mo.ui.table(validation),
        ]
    )
    return


@app.cell
def _(conversions, mo, pa):
    if conversions:
        with pa.ipc.open_file(conversions[0]["arrow_file"]) as _reader:
            preview_rows = _reader.read_all().slice(0, 5).to_pylist()
        preview = mo.vstack(
            [mo.md("### First five beads of the first converted structure"),
             mo.ui.table(preview_rows)]
        )
    else:
        preview = mo.md("No structures selected.")
    preview
    return (preview_rows,) if conversions else ()


if __name__ == "__main__":
    app.run()
