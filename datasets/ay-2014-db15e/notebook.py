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
        # Ay et al. (2014): *P. falciparum* genome models to Arrow

        Convert the three published coordinate tables accompanying
        **“Three-dimensional modeling of the *P. falciparum* genome during the
        erythrocytic cycle reveals a strong connection between genome architecture
        and gene expression”** ([DOI: 10.1101/gr.169417.113](https://doi.org/10.1101/gr.169417.113))
        into Apache Arrow IPC files for uchimata.

        The models represent *Plasmodium falciparum* strain 3D7 (PlasmoDB v9.0)
        at the ring, cross-linked trophozoite, and schizont stages. They were inferred
        from tethered conformation capture/Hi-C contact maps at 10-kb resolution.
        Source: the authors' [project page](https://noble.gs.washington.edu/proj/plasmo3d/).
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

    # Set to an integer to convert only the first N stages; None converts all three.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(MAX_STRUCTURES, mo):
    SOURCE_BASE_URL = (
        "https://noble.gs.washington.edu/proj/plasmo3d/ourData/"
        "10kbWindows-Positions"
    )
    STRUCTURES = (
        {
            "name": "RINGS",
            "stage": "ring",
            "filename": "RINGS.3D_coord.txt",
            "url": f"{SOURCE_BASE_URL}/RINGS.3D_coord.txt",
            "expected_bytes": 82_473,
        },
        {
            "name": "TROPHOZOITES-XL",
            "stage": "cross-linked trophozoite",
            "filename": "TROPHOZOITES-XL.3D_coord.txt",
            "url": f"{SOURCE_BASE_URL}/TROPHOZOITES-XL.3D_coord.txt",
            "expected_bytes": 82_708,
        },
        {
            "name": "SCHIZONTS",
            "stage": "schizont",
            "filename": "SCHIZONTS.3D_coord.txt",
            "url": f"{SOURCE_BASE_URL}/SCHIZONTS.3D_coord.txt",
            "expected_bytes": 82_724,
        },
    )
    BIN_SIZE_BP = 10_000
    EXPECTED_ROWS = 2_337

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a nonnegative integer")
    selected_structures = (
        STRUCTURES if MAX_STRUCTURES is None else STRUCTURES[:MAX_STRUCTURES]
    )

    mo.md(
        f"""
        ## Download the coordinate tables

        Only the three small text tables are needed (247,905 bytes total). Existing
        complete files in `data/` are reused. Set `MAX_STRUCTURES` above to limit the
        download and conversion while testing; it is currently `{MAX_STRUCTURES!r}`.

        The matching PDB files are not downloaded: their `NOD`/`EDG` pseudoatoms are
        visualization records and do not provide the explicit genomic positions found
        in these tables. The paper describes optimizing populations of 100 structures
        per stage, but the project page exposes one coordinate table per stage; those
        three deposited tables are what this notebook converts.
        """
    )
    return BIN_SIZE_BP, EXPECTED_ROWS, selected_structures


@app.cell
def _():
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        """Download atomically, or reuse an existing file of the expected size."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and rerun this cell."
                )
            return "cached"

        request = Request(
            url, headers={"User-Agent": "ay-2014-arrow-converter/1.0"}
        )
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as sink:
                shutil.copyfileobj(response, sink)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size:,} bytes; "
                    f"expected {expected_size:,}."
                )
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(DATA_DIR, download_file, mo, selected_structures):
    download_status = []
    for _source in selected_structures:
        status = download_file(
            _source["url"],
            DATA_DIR / _source["filename"],
            _source["expected_bytes"],
        )
        download_status.append(
            {
                "file": _source["filename"],
                "bytes": _source["expected_bytes"],
                "status": status,
            }
        )
        print(f"{status}: data/{_source['filename']}")

    mo.ui.table(download_status)
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Map genomic bins and coordinates

        Each table has 2,337 rows and tab-delimited fields `chrNo`, `midOf10kb`,
        `Xcoord`, `Ycoord`, and `Zcoord`. Rows are retained in source order, and the
        columns become:

        * `Xcoord`, `Ycoord`, `Zcoord` → `x`, `y`, `z` (`float64`), copied without
          scaling. The coordinate units are not documented in the source tables.
        * `chrNo` → `chr` (`string`), formatted as `chr1` through `chr14`.
        * `midOf10kb` → `coord` (`int64`), the **zero-based genomic bin start** in bp.
          Regular midpoints are 5,000, 15,000, …, so their starts are 0, 10,000, ….
          The conversion is `floor(midOf10kb / 10,000) * 10,000`; this also recovers
          the nominal start when a chromosome's final bin is shorter than 10 kb.
          The source's exact terminal-bin midpoint is not retained as an extra column.

        Thus each bead is a genomic window, rather than a single base. Exact terminal
        window lengths and spatial units should be obtained from the authors if needed
        for downstream quantitative analysis.
        """
    )
    return


@app.cell
def _(BIN_SIZE_BP, EXPECTED_ROWS):
    import csv
    import math

    import pyarrow as pa

    def read_structure(path, source):
        chromosomes = []
        starts = []
        coordinates = {"x": [], "y": [], "z": []}
        source_columns = {"x": "Xcoord", "y": "Ycoord", "z": "Zcoord"}
        expected_header = ["chrNo", "midOf10kb", "Xcoord", "Ycoord", "Zcoord"]

        with path.open("r", encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\t")
            if reader.fieldnames != expected_header:
                raise ValueError(
                    f"Unexpected header in {path}: {reader.fieldnames!r}; "
                    f"expected {expected_header!r}"
                )
            for line_number, row in enumerate(reader, start=2):
                try:
                    chromosome_number = int(row["chrNo"])
                    midpoint = int(row["midOf10kb"])
                    xyz = {
                        axis: float(row[column])
                        for axis, column in source_columns.items()
                    }
                except (TypeError, ValueError) as error:
                    raise ValueError(f"Cannot parse {path}:{line_number}: {row}") from error

                if not 1 <= chromosome_number <= 14:
                    raise ValueError(
                        f"Unexpected chromosome {chromosome_number} at {path}:{line_number}"
                    )
                if midpoint < 0 or not all(math.isfinite(value) for value in xyz.values()):
                    raise ValueError(f"Invalid position or coordinate at {path}:{line_number}")

                chromosomes.append(f"chr{chromosome_number}")
                starts.append((midpoint // BIN_SIZE_BP) * BIN_SIZE_BP)
                for axis, value in xyz.items():
                    coordinates[axis].append(value)

        if len(starts) != EXPECTED_ROWS:
            raise ValueError(
                f"{path} has {len(starts)} data rows; expected {EXPECTED_ROWS}"
            )

        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={
                b"paper_doi": b"10.1101/gr.169417.113",
                b"source_url": source["url"].encode("utf-8"),
                b"organism": b"Plasmodium falciparum 3D7",
                b"reference_genome": b"PlasmoDB v9.0",
                b"stage": source["stage"].encode("utf-8"),
                b"nominal_resolution_bp": str(BIN_SIZE_BP).encode("ascii"),
                b"coord_convention": (
                    b"zero-based 10-kb bin start; floor(source midpoint / 10000) * 10000"
                ),
                b"xyz_convention": b"published coordinates, unscaled; source units undocumented",
            },
        )
        return pa.Table.from_arrays(
            [
                pa.array(coordinates["x"], type=pa.float64()),
                pa.array(coordinates["y"], type=pa.float64()),
                pa.array(coordinates["z"], type=pa.float64()),
                pa.array(chromosomes, type=pa.string()),
                pa.array(starts, type=pa.int64()),
            ],
            schema=schema,
        )

    return pa, read_structure


@app.cell
def _(DATA_DIR, OUT_DIR, pa, read_structure, selected_structures):
    converted_tables = {}
    output_summaries = []

    for _source in selected_structures:
        table = read_structure(DATA_DIR / _source["filename"], _source)
        output_path = OUT_DIR / f"{_source['name']}.arrow"
        temporary = output_path.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(output_path)
        finally:
            temporary.unlink(missing_ok=True)

        converted_tables[_source["name"]] = table
        _summary = {
            "structure": _source["name"],
            "stage": _source["stage"],
            "output": f"out/{output_path.name}",
            "rows": table.num_rows,
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            _summary[f"{axis}_range"] = f"[{values.min():.5f}, {values.max():.5f}]"
        output_summaries.append(_summary)

    return converted_tables, output_summaries


@app.cell
def _(mo, output_summaries):
    mo.md("## Converted structures")
    mo.vstack(
        [
            mo.md(
                "Each output is a single Arrow IPC file with the non-nullable schema "
                "`x: float64, y: float64, z: float64, chr: string, coord: int64`."
            ),
            mo.ui.table(output_summaries),
        ]
    )
    return


@app.cell
def _(OUT_DIR, converted_tables, mo, output_summaries, pa):
    verification = []
    for _summary in output_summaries:
        name = _summary["structure"]
        with pa.ipc.open_file(str(OUT_DIR / f"{name}.arrow")) as reader:
            loaded = reader.read_all()
        assert loaded.schema == converted_tables[name].schema
        assert loaded.to_pydict() == converted_tables[name].to_pydict()
        line = (
            f"{name}: {loaded.num_rows} rows; "
            f"x {_summary['x_range']}, y {_summary['y_range']}, z {_summary['z_range']}"
        )
        verification.append({"structure": name, "read_back": "ok"})
        print(line)

    mo.vstack(
        [
            mo.md("## Read-back verification and example rows"),
            mo.md("All files above were reopened from disk and matched the converted tables."),
            mo.ui.table(verification),
            mo.ui.table(
                next(iter(converted_tables.values())).slice(0, 5).to_pylist()
            )
            if converted_tables
            else mo.md("No structures selected."),
        ]
    )
    return (verification,)


if __name__ == "__main__":
    app.run()
