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
        # Chromatin micelle simulations → Arrow

        Convert the LAMMPS configurations deposited at
        [Zenodo 7977176](https://zenodo.org/record/7977176) for Adam et al.,
        **“Regulation of chromatin microphase separation by adsorbed protein
        complexes”** ([10.7554/eLife.82983](https://doi.org/10.7554/eLife.82983)).
        Each Arrow IPC file contains one 100,000-bead chromatin configuration for
        visualization with uchimata.

        These are generic coarse-grained polymers in LAMMPS Lennard-Jones reduced
        units, not models mapped to a reference genome. Consequently `chr` and
        `coord` cannot be inferred and are omitted.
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

    ARCHIVE_NAME = "eLIfe-82983-code-and-data.zip"
    ARCHIVE_URL = (
        "https://zenodo.org/api/records/7977176/files/"
        "eLIfe-82983-code-and-data.zip/content"
    )
    ARCHIVE_SIZE = 66_073_265
    ARCHIVE_MD5 = "630d295e2ed053cdb8b3ea2ea99b8d9c"

    # None converts all 12 configurations. Set to a small integer for a quick test.
    MAX_STRUCTURES = None
    return (
        ARCHIVE_MD5,
        ARCHIVE_NAME,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        DATA_DIR,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and verify the deposit

        The single 66,073,265-byte ZIP is downloaded atomically into `data/`.
        A complete cached copy is reused. Structure files are read directly from
        the archive, so the approximately 189 MB of uncompressed files need not
        be extracted to disk.
        """
    )
    return


@app.cell
def _(ARCHIVE_MD5, ARCHIVE_NAME, ARCHIVE_SIZE, ARCHIVE_URL, DATA_DIR):
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def md5sum(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            while chunk := stream.read(1024**2):
                digest.update(chunk)
        return digest.hexdigest()

    def download_archive():
        destination = DATA_DIR / ARCHIVE_NAME
        if destination.exists():
            if destination.stat().st_size != ARCHIVE_SIZE:
                raise ValueError(
                    f"Cached {destination} has the wrong size; delete it and rerun."
                )
            if md5sum(destination) != ARCHIVE_MD5:
                raise ValueError(
                    f"Cached {destination} has the wrong MD5; delete it and rerun."
                )
            print(f"Reusing {destination} ({ARCHIVE_SIZE:,} bytes)")
            return destination

        request = Request(
            ARCHIVE_URL, headers={"User-Agent": "elife-82983-arrow-converter/1.0"}
        )
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024**2)
            if temporary.stat().st_size != ARCHIVE_SIZE:
                raise IOError(
                    f"Incomplete download: {temporary.stat().st_size:,} of "
                    f"{ARCHIVE_SIZE:,} bytes"
                )
            if md5sum(temporary) != ARCHIVE_MD5:
                raise IOError("Downloaded archive failed its MD5 check")
            os.replace(temporary, destination)
            print(f"Downloaded {destination} ({ARCHIVE_SIZE:,} bytes)")
            return destination
        finally:
            temporary.unlink(missing_ok=True)

    archive_path = download_archive()
    return (archive_path,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Inventory the coordinate files

        The archive contains **12 configurations**:

        - `system_initial.data`: the initial chain (timestep 0);
        - Figure 5A: three final `write_data` files, for K = 0, 2, and 10
          (timestep 10,010,000);
        - Figure 5C: eight final dump frames, for K = 0, 1, 1.5, 2, 3, 4, 5,
          and 10. These text files have no timestep header.

        The simulation input identifies atom types 1 and 2 as inactive and active
        chromatin, respectively, and type 3 as protein-complex particles. Only
        types 1 and 2 are converted. Sorting them by atom ID restores the single
        polymer's bead order; the source files themselves are not modified.
        """
    )
    return


@app.cell
def _(ARCHIVE_NAME, archive_path):
    from itertools import islice
    from pathlib import PurePosixPath
    from textwrap import shorten
    from zipfile import ZipFile

    import numpy as np
    import pyarrow as pa

    def discover_structures(path):
        discovered = []
        with ZipFile(path) as archive:
            for member in archive.namelist():
                source = PurePosixPath(member)
                condition = None
                kind = None
                if source.match("*/Figure5_data/FIG-5A/K=*/system_after_final.data"):
                    kind = "fig5a"
                    condition = source.parent.name.removeprefix("K=")
                elif source.match("*/Figure5_data/FIG-5C/K=*/last_frame_lammps.txt"):
                    kind = "fig5c"
                    condition = source.parent.name.removeprefix("K=")
                elif source.match("*/Program_code/LAMMPS_code/system_initial.data"):
                    kind = "initial"
                else:
                    continue

                if kind == "initial":
                    name = "initial"
                    order = (0, 0.0)
                else:
                    safe_condition = condition.replace(".", "p")
                    name = f"{kind}_K{safe_condition}"
                    order = (1 if kind == "fig5a" else 2, float(condition))
                discovered.append(
                    {
                        "name": name,
                        "kind": kind,
                        "K": condition,
                        "member": member,
                        "order": order,
                    }
                )

        discovered.sort(key=lambda item: item["order"])
        if len(discovered) != 12:
            raise ValueError(f"Expected 12 configurations, found {len(discovered)}")
        names = [item["name"] for item in discovered]
        if len(names) != len(set(names)):
            raise ValueError("Output names are not unique")
        return discovered

    def read_lammps_atoms(path, structure):
        """Return atom ID, atom type, x, y, z for one ZIP member."""
        member = structure["member"]
        with ZipFile(path) as archive, archive.open(member) as raw:
            if structure["kind"] == "fig5c":
                # Dump columns: id mol type x y z ix iy iz cluster.
                values = np.loadtxt(raw, usecols=(0, 2, 3, 4, 5), ndmin=2)
                timestep = None
            else:
                # Data Atoms # full: id mol type charge x y z nx ny nz.
                from io import TextIOWrapper

                with TextIOWrapper(raw, encoding="utf-8") as stream:
                    atom_count = None
                    timestep = None
                    for line in stream:
                        if "timestep =" in line:
                            timestep = int(line.rsplit("=", 1)[1])
                        if line.strip().endswith(" atoms"):
                            atom_count = int(line.split()[0])
                        if line.startswith("Atoms"):
                            break
                    if atom_count is None:
                        raise ValueError(f"No atom count in {member}")
                    nonempty_lines = (line for line in stream if line.strip())
                    values = np.loadtxt(
                        islice(nonempty_lines, atom_count),
                        usecols=(0, 2, 4, 5, 6),
                        max_rows=atom_count,
                        ndmin=2,
                    )

        if values.size == 0 or values.shape[1] != 5:
            raise ValueError(f"Could not read atoms from {member}")
        if not np.isfinite(values).all():
            raise ValueError(f"Non-finite atom value in {member}")

        ids = values[:, 0].astype(np.int64)
        atom_types = values[:, 1].astype(np.int64)
        if not np.array_equal(values[:, 0], ids) or not np.array_equal(
            values[:, 1], atom_types
        ):
            raise ValueError(f"Non-integer atom ID or type in {member}")
        if len(np.unique(ids)) != len(ids):
            raise ValueError(f"Duplicate atom IDs in {member}")
        if not set(atom_types).issubset({1, 2, 3}):
            raise ValueError(f"Unexpected atom types in {member}")

        chromatin = np.isin(atom_types, (1, 2))
        order = np.argsort(ids[chromatin], kind="stable")
        chromatin_ids = ids[chromatin][order]
        coordinates = np.ascontiguousarray(values[chromatin][order, 2:5])
        if not np.array_equal(chromatin_ids, np.arange(1, 100_001)):
            raise ValueError(f"Expected chromatin atom IDs 1..100000 in {member}")
        return coordinates, len(values), int((~chromatin).sum()), timestep

    def convert_structure(path, out_dir, structure):
        coordinates, total, excluded, timestep = read_lammps_atoms(path, structure)
        metadata = {
            b"paper_doi": b"10.7554/eLife.82983",
            b"dataset_doi": b"10.5281/zenodo.7977176",
            b"source_archive": ARCHIVE_NAME.encode(),
            b"source_member": structure["member"].encode(),
            b"coordinate_units": b"LAMMPS Lennard-Jones reduced units",
            b"selection": b"atom types 1 and 2, sorted by atom ID",
            b"total_particle_count": str(total).encode(),
            b"excluded_protein_complex_particles": str(excluded).encode(),
            b"condition_K": (structure["K"] or "initial").encode(),
            b"source_timestep": (
                str(timestep).encode() if timestep is not None else b"not recorded in dump"
            ),
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [pa.array(coordinates[:, axis], type=pa.float64()) for axis in range(3)],
            schema=schema,
        )

        destination = out_dir / f"{structure['name']}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Wrote {destination.name}: {table.num_rows:,} chromatin beads")
        return {
            "file": destination.name,
            "source": shorten(structure["member"], width=76, placeholder="…"),
            "K": structure["K"] or "initial",
            "timestep": timestep if timestep is not None else "not recorded",
            "all_particles": total,
            "chromatin_rows": table.num_rows,
            "excluded_protein_particles": excluded,
            "path": destination,
        }

    return convert_structure, discover_structures, np, pa


@app.cell
def _(archive_path, discover_structures, mo):
    structures = discover_structures(archive_path)
    mo.vstack(
        [
            mo.md(f"Discovered **{len(structures)}** coordinate-bearing configurations."),
            mo.ui.table(
                [
                    {"output": f"{item['name']}.arrow", "K": item["K"] or "initial"}
                    for item in structures
                ]
            ),
        ]
    )
    return (structures,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert to Arrow IPC

        Coordinates are copied as published, without rescaling or unwrapping. Every
        file has exactly three non-null `float64` columns (`x`, `y`, `z`). Provenance,
        K, source timestep when available, and particle-selection details are stored
        as Arrow schema metadata rather than extra bead columns.
        """
    )
    return


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, archive_path, convert_structure, structures):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_structures = (
        structures if MAX_STRUCTURES is None else structures[:MAX_STRUCTURES]
    )
    conversions = [
        convert_structure(archive_path, OUT_DIR, structure)
        for structure in selected_structures
    ]
    return conversions, selected_structures


@app.cell
def _(MAX_STRUCTURES, conversions, mo, structures):
    mo.vstack(
        [
            mo.md(
                f"Converted **{len(conversions)} of {len(structures)}** structures "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
            ),
            mo.ui.table(
                [
                    {key: str(value) for key, value in record.items() if key != "path"}
                    for record in conversions
                ]
            ),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the results

        Read every output back through Arrow IPC, verify its schema and row count,
        and report coordinate ranges. The first three rows of the first selected
        structure are also shown as a spot check.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    validation = []
    preview = []
    for index, record in enumerate(conversions):
        with pa.ipc.open_file(record["path"]) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z"]:
            raise ValueError(f"Unexpected columns in {record['file']}")
        if table.num_rows != record["chromatin_rows"]:
            raise ValueError(f"Row count mismatch in {record['file']}")
        ranges = {}
        for column in ("x", "y", "z"):
            if table.schema.field(column).type != pa.float64():
                raise TypeError(f"{record['file']}: {column} is not float64")
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{record['file']}: non-finite {column} coordinates")
            ranges[column] = (float(values.min()), float(values.max()))
        validation.append(
            {
                "file": record["file"],
                "rows": table.num_rows,
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
            }
        )
        if index == 0:
            preview = [
                {"bead_order": row_index, **row}
                for row_index, row in enumerate(table.slice(0, 3).to_pylist(), start=1)
            ]
    return preview, validation


@app.cell
def _(conversions, mo, preview, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** files containing "
                f"**{sum(row['rows'] for row in validation):,}** chromatin beads in total."
            ),
            mo.ui.table(validation),
            mo.md("First three rows of the first selected output:" if preview else "No structures selected."),
            mo.ui.table(preview),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
