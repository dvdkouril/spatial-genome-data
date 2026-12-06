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
        # *Plasmodium falciparum* genome structures to Arrow

        This notebook converts the three genome-wide models deposited with Ay et al.,
        **“Three-dimensional modeling of the *P. falciparum* genome during the
        erythrocytic cycle reveals a strong connection between genome architecture and
        gene expression”** ([10.1101/gr.169417.113](https://doi.org/10.1101/gr.169417.113)).

        The [project page](https://noble.gs.washington.edu/proj/plasmo3d/) provides
        ring, cross-linked trophozoite, and schizont models inferred from tethered
        conformation capture (Hi-C) data by multidimensional scaling. Each model has
        2,337 beads representing approximately 10 kb windows across the 14 chromosomes
        of the *P. falciparum* 3D7 genome (PlasmoDB v9.0). The output is one Apache
        Arrow IPC file per model, suitable for uchimata.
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

    # Set to 1 or 2 for a quick trial; None converts all three structures.
    MAX_STRUCTURES = None

    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download the coordinate tables

        Only the three 10 kb-window tables are needed (248 kB in total). Downloads go to
        `data/` beside the notebook and existing files are reused. The PDB and gene-level
        files are alternative representations; the window tables are preferable because
        they directly connect every XYZ coordinate to a chromosome and genomic position.
        """
    )
    return


@app.cell
def _():
    BASE_URL = "https://noble.gs.washington.edu/proj/plasmo3d/ourData/10kbWindows-Positions"
    STRUCTURES = (
        {
            "stage": "rings",
            "source_name": "RINGS.3D_coord.txt",
            "url": f"{BASE_URL}/RINGS.3D_coord.txt",
            "expected_bytes": 82_473,
        },
        {
            "stage": "trophozoites_xl",
            "source_name": "TROPHOZOITES-XL.3D_coord.txt",
            "url": f"{BASE_URL}/TROPHOZOITES-XL.3D_coord.txt",
            "expected_bytes": 82_708,
        },
        {
            "stage": "schizonts",
            "source_name": "SCHIZONTS.3D_coord.txt",
            "url": f"{BASE_URL}/SCHIZONTS.3D_coord.txt",
            "expected_bytes": 82_724,
        },
    )
    return STRUCTURES,


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_bytes):
        """Reuse a cached table or atomically download and size-check a new one."""
        if destination.exists():
            return "cached"

        request = Request(url, headers={"User-Agent": "plasmo3d-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            actual_bytes = temporary.stat().st_size
            if actual_bytes != expected_bytes:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_bytes:,} bytes; "
                    f"expected {expected_bytes:,}. The source may have changed."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return download_file, os


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, STRUCTURES, download_file, mo):
    if MAX_STRUCTURES is not None and MAX_STRUCTURES < 0:
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_structures = STRUCTURES if MAX_STRUCTURES is None else STRUCTURES[:MAX_STRUCTURES]

    download_status = []
    for _source in selected_structures:
        destination = DATA_DIR / _source["source_name"]
        status = download_file(_source["url"], destination, _source["expected_bytes"])
        download_status.append(
            {"file": _source["source_name"], "bytes": destination.stat().st_size, "status": status}
        )

    if not download_status:
        print("MAX_STRUCTURES=0: no structures selected.")
    mo.ui.table(download_status)
    return download_status, selected_structures


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert each table to Arrow IPC

        The source columns map directly to `Xcoord → x`, `Ycoord → y`, `Zcoord → z`,
        `chrNo → chr` (as `chr1` … `chr14`), and `midOf10kb → coord`. All numeric values
        are retained exactly as published; in particular, XYZ values are not rescaled.

        **Position caveat:** the source supplies window midpoints, not exact interval
        starts, and some terminal windows are irregular. Thus `coord` contains the
        published midpoint rather than a guessed start position. This is also recorded
        in each Arrow schema's metadata. Coordinates are checked for missing/non-finite
        values and duplicate or out-of-order chromosome positions before writing.
        """
    )
    return


@app.cell
def _(os):
    import numpy as np
    import pyarrow as pa
    import pyarrow.csv
    import pyarrow.ipc

    SOURCE_COLUMNS = ["chrNo", "midOf10kb", "Xcoord", "Ycoord", "Zcoord"]
    COLUMN_TYPES = {
        "chrNo": pa.int64(),
        "midOf10kb": pa.int64(),
        "Xcoord": pa.float64(),
        "Ycoord": pa.float64(),
        "Zcoord": pa.float64(),
    }

    def read_and_convert(source_path, source_url, stage, arrow_path):
        source = pa.csv.read_csv(
            source_path,
            read_options=pa.csv.ReadOptions(use_threads=False),
            parse_options=pa.csv.ParseOptions(delimiter="\t"),
            convert_options=pa.csv.ConvertOptions(column_types=COLUMN_TYPES),
        )
        if source.column_names != SOURCE_COLUMNS:
            raise ValueError(f"Unexpected columns in {source_path}: {source.column_names}")
        if source.num_rows == 0 or any(column.null_count for column in source.columns):
            raise ValueError(f"Empty table or missing values in {source_path}")

        chromosome_numbers = source["chrNo"].to_pylist()
        positions = source["midOf10kb"].to_numpy(zero_copy_only=False)
        if any(number not in range(1, 15) for number in chromosome_numbers):
            raise ValueError(f"Unexpected chromosome number in {source_path}")
        if (positions <= 0).any():
            raise ValueError(f"Non-positive genomic position in {source_path}")
        previous_chromosome = None
        previous_position = None
        seen_chromosomes = set()
        chromosome_blocks_closed = set()
        for chromosome, position in zip(chromosome_numbers, positions, strict=True):
            if chromosome != previous_chromosome:
                if previous_chromosome is not None:
                    chromosome_blocks_closed.add(previous_chromosome)
                if chromosome in chromosome_blocks_closed:
                    raise ValueError(f"Non-contiguous chromosome {chromosome} in {source_path}")
                seen_chromosomes.add(chromosome)
                previous_chromosome = chromosome
                previous_position = position
            else:
                if position <= previous_position:
                    raise ValueError(f"Duplicate or out-of-order position in {source_path}")
                previous_position = position
        if seen_chromosomes != set(range(1, 15)):
            raise ValueError(f"Expected all 14 chromosomes in {source_path}")

        xyz = [source[name].to_numpy(zero_copy_only=False) for name in SOURCE_COLUMNS[2:]]
        if not all(np.isfinite(values).all() for values in xyz):
            raise ValueError(f"Non-finite XYZ coordinate in {source_path}")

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
                b"source_url": source_url.encode(),
                b"stage": stage.encode(),
                b"organism": b"Plasmodium falciparum 3D7",
                b"genome_assembly": b"PlasmoDB v9.0",
                b"resolution_bp": b"10000",
                b"coord_semantics": b"published midOf10kb window midpoint, not an interval start",
                b"coordinate_units": b"not specified in the source table; values unchanged",
            },
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[0], type=pa.float64()),
                pa.array(xyz[1], type=pa.float64()),
                pa.array(xyz[2], type=pa.float64()),
                pa.array([f"chr{number}" for number in chromosome_numbers], type=pa.string()),
                pa.array(positions, type=pa.int64()),
            ],
            schema=schema,
        )

        temporary = arrow_path.with_suffix(arrow_path.suffix + ".tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            os.replace(temporary, arrow_path)
        finally:
            temporary.unlink(missing_ok=True)

        # Read the finished IPC file back so the summary describes the actual output.
        with pa.ipc.open_file(str(arrow_path)) as reader:
            written = reader.read_all()
        if not written.equals(table, check_metadata=True):
            raise ValueError(f"IPC read-back validation failed for {arrow_path}")
        return written

    return read_and_convert,


@app.cell
def _(DATA_DIR, OUT_DIR, mo, read_and_convert, selected_structures):
    output_tables = {}
    summaries = []
    for _source in selected_structures:
        output_path = OUT_DIR / f"{_source['stage']}.arrow"
        table = read_and_convert(
            DATA_DIR / _source["source_name"], _source["url"], _source["stage"], output_path
        )
        output_tables[_source["stage"]] = table
        summary = {
            "file": output_path.name,
            "rows": table.num_rows,
            "chromosomes": len(set(table["chr"].to_pylist())),
            "bytes": output_path.stat().st_size,
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            summary[f"{axis}_range"] = f"[{values.min():.5f}, {values.max():.5f}]"
        summaries.append(summary)
        print(summary)

    if not summaries:
        print("No Arrow files written because no structures were selected.")
    mo.ui.table(summaries)
    return output_tables, summaries


@app.cell
def _(mo, output_tables):
    mo.md("## Inspect a converted model")
    preview = None
    if output_tables:
        first_stage = next(iter(output_tables))
        preview = output_tables[first_stage].slice(0, 5)
        print(f"First five rows of {first_stage}.arrow:")
        print(preview.to_pydict())
    else:
        print("Nothing to preview.")
    preview
    return


if __name__ == "__main__":
    app.run()
