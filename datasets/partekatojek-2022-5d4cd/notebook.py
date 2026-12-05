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
        # ChromoLooping iPALM models to Arrow

        Convert the 13 final chromatin-loop reconstructions in
        [SFGLab/ChromoLooping `data/3d_models`](https://github.com/SFGLab/ChromoLooping/tree/main/data/3d_models)
        to one Apache Arrow IPC file per structure. They accompany Parteka-Tojek et al.,
        **“Super-resolution visualization of chromatin loop folding in human lymphoblastoid
        cells using interferometric photoactivated localization microscopy”**
        ([10.1038/s41598-022-12568-9](https://doi.org/10.1038/s41598-022-12568-9)).

        Each structure is one iPALM image of the same locus in a GM12878 human cell,
        reconstructed with a travelling-salesman path and cubic-spline interpolation.
        Coordinates are copied unchanged and are in **nanometers**, not PDB ångströms.
        The outputs contain `x`, `y`, `z`, `chr`, and `coord` and can be read by uchimata.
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

    # Set to a small integer for a trial; None converts all 13 final models.
    MAX_STRUCTURES = None

    IMAGE_IDS = (4, 5, 7, 8, 10, 11, 12, 14, 17, 20, 21, 23, 25)
    EXPECTED_BEADS = 3331
    PDB_BYTES = 336_421
    SOURCE_COMMIT = "8dc9945c2ebfbada86c72f8b2c431d37955cf7c6"
    SOURCE_ROOT = (
        "https://raw.githubusercontent.com/SFGLab/ChromoLooping/"
        f"{SOURCE_COMMIT}/data/3d_models"
    )

    CHROMOSOME = "chr14"  # hg19
    BP_PER_BEAD = 10
    FIRST_BEAD_START = 23_016_040
    return (
        BASE_DIR,
        BP_PER_BEAD,
        CHROMOSOME,
        DATA_DIR,
        EXPECTED_BEADS,
        FIRST_BEAD_START,
        IMAGE_IDS,
        MAX_STRUCTURES,
        OUT_DIR,
        PDB_BYTES,
        SOURCE_COMMIT,
        SOURCE_ROOT,
    )


@app.cell
def _(DATA_DIR, IMAGE_IDS, MAX_STRUCTURES, PDB_BYTES, SOURCE_ROOT, mo):
    mo.md(
        f"""
        ## Download the published PDB models

        Each source file is 336,421 bytes and contains one 3,331-bead model. The complete
        download is **4,373,473 bytes (4.37 MB)**. Files are fetched from an immutable
        source commit, saved under `{DATA_DIR.name}/`, and reused when their sizes match.
        `MAX_STRUCTURES={MAX_STRUCTURES!r}` also limits this download, not just conversion.

        The 13 image IDs are `{IMAGE_IDS}`. Raw localization ASCII files and the separate
        `example_image21` pipeline demonstration are not additional final models and are
        not downloaded. Source URL prefix: `{SOURCE_ROOT}`.
        """
    )
    return


@app.cell
def _():
    import os as _os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        """Reuse a complete cached file, or download to a temporary file atomically."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Remove the bad file and rerun."
                )
            return "cached"

        temporary = destination.with_suffix(destination.suffix + ".part")
        request = Request(
            url, headers={"User-Agent": "chromolooping-arrow-converter/1.0"}
        )
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size:,} bytes; "
                    f"expected {expected_size:,}."
                )
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(
    DATA_DIR,
    IMAGE_IDS,
    MAX_STRUCTURES,
    PDB_BYTES,
    SOURCE_ROOT,
    download_file,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    selected_image_ids = (
        IMAGE_IDS if MAX_STRUCTURES is None else IMAGE_IDS[:MAX_STRUCTURES]
    )
    download_status = []
    for _image_id in selected_image_ids:
        _filename = f"image{_image_id}_smooth3331.pdb"
        status = download_file(
            f"{SOURCE_ROOT}/{_filename}", DATA_DIR / _filename, PDB_BYTES
        )
        download_status.append(
            {"file": _filename, "bytes": PDB_BYTES, "status": status}
        )
    download_status
    return download_status, selected_image_ids


@app.cell
def _(BP_PER_BEAD, CHROMOSOME, FIRST_BEAD_START, mo):
    mo.md(
        f"""
        ## Recover the genomic coordinate mapping

        The PDBs themselves only number beads 1–3331. The paper's **Spline Interpolation**
        methods state that every bead represents 10 bp. Figure 3's caption maps bead 1000
        to `chr14:23,026,030` and bead 2331 to `chr14:23,039,340` (hg19). Those two
        landmarks are exactly 1,331 × 10 bp apart and imply the 1-based mapping

        **`coord = 23,016,040 + 10 × (PDB residue sequence number − 1)`**.

        Thus bead 1 starts at `{FIRST_BEAD_START:,}`, and every row gets `{CHROMOSOME}`.
        These are inferred genomic starts for nominal {BP_PER_BEAD}-bp bins, not locus
        measurements stored in the PDB. The 10-bp spacing is interpolation density; the
        paper reports 120–300 bp experimental genomic resolution. Coordinates along the
        spline are retained as published, without rescaling.
        """
    )
    return


@app.cell
def _(BP_PER_BEAD, CHROMOSOME, EXPECTED_BEADS, FIRST_BEAD_START, SOURCE_COMMIT):
    import os as _os

    import numpy as np
    import pyarrow as pa

    def read_pdb(path):
        """Read ATOM records using PDB fixed-width columns; ignore CONECT records."""
        xyz = []
        bead_ids = []
        with path.open("r", encoding="ascii") as stream:
            for line_number, line in enumerate(stream, start=1):
                if not line.startswith(("ATOM  ", "HETATM")):
                    continue
                try:
                    bead_id = int(line[22:26])
                    point = (
                        float(line[30:38]),
                        float(line[38:46]),
                        float(line[46:54]),
                    )
                except ValueError as error:
                    raise ValueError(
                        f"Cannot parse {path.name}, line {line_number}: {line!r}"
                    ) from error
                if line[12:16].strip() != "B" or line[17:20].strip() != "BEA":
                    raise ValueError(f"Unexpected bead records in {path.name}")
                if line[21] != "A":
                    raise ValueError(f"Unexpected chain in {path.name}: {line[21]!r}")
                bead_ids.append(bead_id)
                xyz.append(point)

        expected_ids = list(range(1, EXPECTED_BEADS + 1))
        if bead_ids != expected_ids:
            raise ValueError(
                f"{path.name} must contain one ordered 1–{EXPECTED_BEADS} bead model"
            )
        coordinates = np.asarray(xyz, dtype=np.float64)
        if coordinates.shape != (EXPECTED_BEADS, 3) or not np.isfinite(coordinates).all():
            raise ValueError(f"Invalid coordinate array in {path.name}")
        return coordinates, np.asarray(bead_ids, dtype=np.int64)

    def convert_model(source_path, output_path, source_url):
        coordinates, bead_ids = read_pdb(source_path)
        starts = FIRST_BEAD_START + BP_PER_BEAD * (bead_ids - 1)
        metadata = {
            b"paper_doi": b"10.1038/s41598-022-12568-9",
            b"source_repository": b"https://github.com/SFGLab/ChromoLooping",
            b"source_commit": SOURCE_COMMIT.encode(),
            b"source_file": source_path.name.encode(),
            b"source_url": source_url.encode(),
            b"organism_and_cell_line": b"Homo sapiens; GM12878 lymphoblastoid cells",
            b"method": b"iPALM; TSP reconstruction; cubic-spline interpolation",
            b"coordinate_units": b"nm",
            b"genome_assembly": b"hg19",
            b"genomic_mapping": (
                b"1-based start; coord = 23016040 + 10 * (PDB residue number - 1); "
                b"inferred from paper Methods and Figure 3 caption"
            ),
            b"experimental_genomic_resolution_bp": b"120-300; 10 bp is bead spacing",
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
                pa.array(coordinates[:, axis], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array([CHROMOSOME] * len(coordinates), type=pa.string()),
                pa.array(starts, type=pa.int64()),
            ],
            schema=schema,
        )

        temporary = output_path.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            _os.replace(temporary, output_path)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "structure": source_path.stem,
            "arrow_path": output_path,
            "rows": table.num_rows,
            "bytes": output_path.stat().st_size,
        }

    return convert_model, np, pa, read_pdb


@app.cell
def _(DATA_DIR, OUT_DIR, SOURCE_ROOT, convert_model, selected_image_ids):
    conversions = []
    for _image_id in selected_image_ids:
        _filename = f"image{_image_id}_smooth3331.pdb"
        conversions.append(
            convert_model(
                DATA_DIR / _filename,
                OUT_DIR / f"image{_image_id}_smooth3331.arrow",
                f"{SOURCE_ROOT}/{_filename}",
            )
        )
    conversions
    return (conversions,)


@app.cell
def _(MAX_STRUCTURES, conversions, mo):
    rows = [
        {
            "structure": record["structure"],
            "file": record["arrow_path"].name,
            "rows": record["rows"],
            "bytes": record["bytes"],
        }
        for record in conversions
    ]
    mo.vstack(
        [
            mo.md(
                f"Converted **{len(conversions)}** structures "
                f"(MAX_STRUCTURES={MAX_STRUCTURES!r})."
            ),
            mo.ui.table(rows),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow files

        Read each IPC file back, require the five columns and their types, check all 3,331
        rows and genomic starts, and verify that coordinates are finite. The table reports
        coordinate ranges in nm. As an additional mapping check, bead 1000 must be at
        23,026,030 and bead 2331 at 23,039,340 in every file.
        """
    )
    return


@app.cell
def _(CHROMOSOME, EXPECTED_BEADS, FIRST_BEAD_START, BP_PER_BEAD, conversions, np, pa):
    validation = []
    for record in conversions:
        path = record["arrow_path"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()

        if table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        expected_types = [pa.float64()] * 3 + [pa.string(), pa.int64()]
        if table.schema.types != expected_types:
            raise TypeError(f"Unexpected Arrow types in {path.name}: {table.schema.types}")
        if table.num_rows != EXPECTED_BEADS or table.num_rows != record["rows"]:
            raise ValueError(f"Wrong row count in {path.name}")
        if set(table["chr"].to_pylist()) != {CHROMOSOME}:
            raise ValueError(f"Wrong chromosome in {path.name}")

        starts = table["coord"].to_numpy(zero_copy_only=False)
        expected_starts = FIRST_BEAD_START + BP_PER_BEAD * np.arange(
            EXPECTED_BEADS, dtype=np.int64
        )
        if not np.array_equal(starts, expected_starts):
            raise ValueError(f"Wrong genomic starts in {path.name}")
        if (starts[999], starts[2330]) != (23_026_030, 23_039_340):
            raise ValueError(f"Loop-anchor mapping check failed in {path.name}")

        ranges = {}
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} coordinate in {path.name}")
            ranges[axis] = (float(values.min()), float(values.max()))

        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "columns": ", ".join(table.column_names),
                "x_range_nm": str(ranges["x"]),
                "y_range_nm": str(ranges["y"]),
                "z_range_nm": str(ranges["z"]),
                "coord_range_bp": f"{starts[0]:,}–{starts[-1]:,}",
            }
        )
    validation
    return (validation,)


@app.cell
def _(mo, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** files with "
                f"**{sum(row['rows'] for row in validation):,}** total beads; "
                "`chr` and `coord` are populated in every file."
            ),
            mo.ui.table(validation),
        ]
    )
    return


@app.cell
def _(conversions, mo, pa):
    preview_rows = []
    if conversions:
        _path = conversions[0]["arrow_path"]
        with pa.ipc.open_file(str(_path)) as _reader:
            _table = _reader.read_all()
        for bead_id in (1, 2, 3, 1000, 2331, 3331):
            row = {"bead_id": bead_id}
            row.update(
                {
                    column: _table[column][bead_id - 1].as_py()
                    for column in _table.column_names
                }
            )
            preview_rows.append(row)
    preview = mo.ui.table(preview_rows) if preview_rows else mo.md("No models selected.")
    mo.vstack([mo.md("### Sample rows from the first selected model"), preview])
    return


if __name__ == "__main__":
    app.run()
