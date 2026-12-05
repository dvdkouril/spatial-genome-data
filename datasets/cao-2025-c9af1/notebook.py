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
        # Cao et al. (2025): motorized chromosome models to Arrow

        Convert the two static 1,500-bead conformations in
        [CaOaC/Mitosis](https://github.com/CaOaC/Mitosis), accompanying
        **“Motorized chromosome models of mitotic chromosome folding”**
        ([DOI: 10.1038/s41467-025-66025-y](https://doi.org/10.1038/s41467-025-66025-y)),
        to Apache Arrow IPC files for uchimata.

        These are species-agnostic, coarse-grained simulations, not reconstructions of a
        reference genome. The paper assigns **20 kb of chromatin to each bead**. Thus bead
        IDs provide relative simulated-chain positions, but there is no real chromosome name
        or assembly offset to put in `chr`.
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

    # Set to 1 for a quick trial, or None to convert both deposited structures.
    MAX_STRUCTURES = None
    BEAD_SIZE_BP = 20_000
    COMMIT = "fef4f22576fb17732a8c4cd2e44f9767a2b23e39"
    STRUCTURES = (
        {
            "name": "interphase",
            "filename": "input_interphase.txt",
            "bytes": 55_331,
            "model": "steady state without motor driving",
        },
        {
            "name": "mitotic_chromosome",
            "filename": "mitotic_chromosome.txt",
            "bytes": 54_587,
            "model": "steady state with condensin I and II motors",
        },
    )
    return BASE_DIR, BEAD_SIZE_BP, COMMIT, DATA_DIR, MAX_STRUCTURES, OUT_DIR, STRUCTURES


@app.cell
def _(MAX_STRUCTURES, STRUCTURES, mo):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_structures = (
        STRUCTURES if MAX_STRUCTURES is None else STRUCTURES[:MAX_STRUCTURES]
    )
    mo.md(
        f"""
        ## Download the source conformations

        The selected files are downloaded from immutable commit URLs into `data/` beside
        this notebook. Both files together are **109,918 bytes (about 107 KiB)**. Existing
        files with the expected byte counts are reused. No code, movies, or simulation output
        needs to be downloaded.

        The repository README also links a public Google Drive folder for representative
        trajectories. That folder listed no files when this notebook was prepared, and the
        repository itself contains no `.dump` or `.data` trajectories, so the two checked-in
        static conformations are the complete available conversion set. This run selected
        **{len(selected_structures)} of {len(STRUCTURES)}** structures
        (`MAX_STRUCTURES={MAX_STRUCTURES!r}`).
        """
    )
    return (selected_structures,)


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        """Download atomically, or skip a complete file already in data/."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and rerun this cell."
                )
            return "cached"

        request = Request(url, headers={"User-Agent": "cao-2025-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size:,} bytes; "
                    f"expected {expected_size:,}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(COMMIT, DATA_DIR, download_file, selected_structures):
    downloads = []
    source_paths = {}
    for structure in selected_structures:
        filename = structure["filename"]
        url = (
            f"https://raw.githubusercontent.com/CaOaC/Mitosis/{COMMIT}/"
            f"InputFile/{filename}"
        )
        destination = DATA_DIR / filename
        status = download_file(url, destination, structure["bytes"])
        source_paths[structure["name"]] = destination
        downloads.append(
            {"structure": structure["name"], "file": filename, "status": status}
        )
        print(f"{status}: {destination}")
    downloads
    return downloads, source_paths


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse beads and infer relative genomic starts

        Each source row has eight whitespace-separated columns:

        1. sequential, 1-based bead ID;
        2. atom type (all rows are type 1);
        3–5. `x`, `y`, `z` in reduced simulation units (`σ = 1`);
        6–8. periodic-image counts.

        The parser checks the row shape, sequential IDs, finite coordinates, and zero image
        counts. Both deposited files have zero image counts, so their coordinates can be
        copied **unchanged**, without periodic unwrapping, recentering, or unit conversion.
        The source program uses a 150σ cubic box, but no box transformation is needed here.

        `coord` is the inferred **relative** start position `(bead_id - 1) × 20,000` bp,
        giving 0 through 29,980,000 for these 1,500-bead (30 Mb) chains. It is not a mapped
        position on a real genome. `chr` is omitted because the source supplies no chromosome
        identity or genome assembly.
        """
    )
    return


@app.cell
def _(BEAD_SIZE_BP):
    import numpy as np
    import pyarrow as pa

    def read_structure(path):
        values = np.loadtxt(path, dtype=np.float64, ndmin=2)
        if values.ndim != 2 or values.shape[1] != 8 or values.shape[0] == 0:
            raise ValueError(f"{path.name}: expected a non-empty table with eight columns")

        bead_ids_float = values[:, 0]
        bead_ids = bead_ids_float.astype(np.int64)
        expected_ids = np.arange(1, values.shape[0] + 1, dtype=np.int64)
        if not np.array_equal(bead_ids_float, expected_ids):
            raise ValueError(f"{path.name}: bead IDs must be sequential and 1-based")
        if not np.array_equal(values[:, 1], np.ones(values.shape[0])):
            raise ValueError(f"{path.name}: unexpected atom type")
        if not np.array_equal(values[:, 5:8], np.zeros((values.shape[0], 3))):
            raise ValueError(
                f"{path.name}: nonzero periodic-image counts require explicit unwrapping"
            )

        coordinates = values[:, 2:5]
        if not np.isfinite(coordinates).all():
            raise ValueError(f"{path.name}: non-finite coordinates")
        coord = (bead_ids - 1) * BEAD_SIZE_BP
        return bead_ids, coordinates, coord

    def convert_structure(structure, source_path, source_url, out_dir):
        bead_ids, coordinates, coord = read_structure(source_path)
        metadata = {
            b"paper_doi": b"10.1038/s41467-025-66025-y",
            b"dataset": b"https://github.com/CaOaC/Mitosis",
            b"source_url": source_url.encode(),
            b"model": structure["model"].encode(),
            b"coordinate_units": b"reduced simulation units; sigma = 1",
            b"coordinate_transform": b"none; published x/y/z copied unchanged",
            b"bead_resolution_bp": str(BEAD_SIZE_BP).encode(),
            b"genomic_coordinate_note": (
                b"relative simulated-chain position; coord=(bead_id-1)*20000; "
                b"no real chromosome or assembly supplied"
            ),
            b"first_bead_id": str(int(bead_ids[0])).encode(),
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [pa.array(coordinates[:, axis], type=pa.float64()) for axis in range(3)]
            + [pa.array(coord, type=pa.int64())],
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
        return {
            "structure": structure["name"],
            "source": source_path.name,
            "arrow_file": destination,
            "rows": table.num_rows,
            "first_coord": int(coord[0]),
            "last_coord": int(coord[-1]),
        }

    return convert_structure, np, pa, read_structure


@app.cell
def _(COMMIT, OUT_DIR, convert_structure, selected_structures, source_paths):
    conversions = []
    for _structure in selected_structures:
        source_url = (
            f"https://raw.githubusercontent.com/CaOaC/Mitosis/{COMMIT}/"
            f"InputFile/{_structure['filename']}"
        )
        conversion_record = convert_structure(
            _structure, source_paths[_structure["name"]], source_url, OUT_DIR
        )
        conversions.append(conversion_record)
        print(
            f"wrote {conversion_record['arrow_file']} "
            f"({conversion_record['rows']:,} beads)"
        )
    conversions
    return (conversions,)


@app.cell
def _(conversions, mo):
    mo.vstack(
        [
            mo.md(f"Converted **{len(conversions)}** static conformations to Arrow IPC."),
            mo.ui.table(
                [
                    {key: str(value) for key, value in record.items()}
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
        ## Validate the Arrow output

        Read each result back with `pyarrow.ipc.open_file`, verify the required column types
        and relative genomic starts, and report row counts and coordinate ranges. The output
        columns are exactly `x`, `y`, `z`, `coord`; schema metadata records provenance,
        reduced units, and the inferred-coordinate convention.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    validation = []
    previews = {}
    for _record in conversions:
        path = _record["arrow_file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()

        if table.column_names != ["x", "y", "z", "coord"]:
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        for column in ("x", "y", "z"):
            if table.schema.field(column).type != pa.float64():
                raise TypeError(f"{path.name}: {column} is not float64")
        if table.schema.field("coord").type != pa.int64():
            raise TypeError(f"{path.name}: coord is not int64")
        if table.num_rows != _record["rows"] or table.num_rows != 1500:
            raise ValueError(f"{path.name}: unexpected row count {table.num_rows}")

        expected_coord = np.arange(table.num_rows, dtype=np.int64) * 20_000
        actual_coord = table["coord"].to_numpy(zero_copy_only=False)
        if not np.array_equal(actual_coord, expected_coord):
            raise ValueError(f"{path.name}: coord does not match bead order at 20 kb/bead")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} coordinates")
            ranges[column] = (float(values.min()), float(values.max()))

        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "coord_range": (int(actual_coord[0]), int(actual_coord[-1])),
            }
        )
        previews[path.name] = table.slice(0, 3).to_pylist()
    return previews, validation


@app.cell
def _(mo, previews, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** files and "
                f"**{sum(row['rows'] for row in validation):,}** beads in total. "
                "The final table previews the first three beads of each structure."
            ),
            mo.ui.table(validation),
            mo.md("### First three rows"),
            mo.ui.table(
                [
                    {"file": filename, "row": index, **row}
                    for filename, rows in previews.items()
                    for index, row in enumerate(rows)
                ]
            ),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
