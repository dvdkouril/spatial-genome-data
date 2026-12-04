# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "numpy", "openpyxl", "pyarrow"]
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
        # Wang et al. (2025): Tensor-FLAMINGO structures to Arrow

        Convert the coordinate models in [Supplementary Data 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC11986053/bin/41467_2025_58674_MOESM4_ESM.xlsx)
        accompanying **“Tensor-FLAMINGO unravels the complexity of single-cell spatial
        architectures of genomes at high-resolution”**
        ([10.1038/s41467-025-58674-w](https://doi.org/10.1038/s41467-025-58674-w)).
        Each model becomes one Apache Arrow IPC file for uchimata. Coordinates are copied
        without rescaling or rotating them.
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

    # Set to a small positive integer for a trial; None converts all 33 structures.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    WORKBOOK_NAME = "41467_2025_58674_MOESM4_ESM.xlsx"
    WORKBOOK_PATH = DATA_DIR / WORKBOOK_NAME
    # The supplied PMC /articles/PMC.../bin/ alias returned 404 during preparation.
    # This is the identical file on Nature's static supplementary-material host.
    DOWNLOAD_URL = (
        "https://static-content.springer.com/esm/"
        "art%3A10.1038%2Fs41467-025-58674-w/"
        "MediaObjects/41467_2025_58674_MOESM4_ESM.xlsx"
    )
    EXPECTED_SIZE = 43_265_818
    EXPECTED_SHA256 = "223570133324b1fc4526ac1e31354778638586b44aca49bb8284eab84b909b15"

    mo.md(
        f"""
        ## Download the workbook

        Download **{WORKBOOK_NAME}** ({EXPECTED_SIZE / 1e6:.1f} MB) into `data/`.
        An existing file is reused only after its byte count and SHA-256 match. The download
        is atomic and no other supplementary files are needed.
        """
    )
    return DOWNLOAD_URL, EXPECTED_SHA256, EXPECTED_SIZE, WORKBOOK_NAME, WORKBOOK_PATH


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_workbook(url, destination, expected_size, expected_sha256):
        def check_complete_file(path):
            if path.stat().st_size != expected_size:
                raise ValueError(f"{path} does not have the expected {expected_size:,} bytes")
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != expected_sha256:
                raise ValueError(f"{path} has an unexpected SHA-256; delete it and retry")

        if destination.exists():
            check_complete_file(destination)
            return "cached"

        request = Request(url, headers={"User-Agent": "wang-2025-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            check_complete_file(temporary)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_workbook,)


@app.cell
def _(DOWNLOAD_URL, EXPECTED_SHA256, EXPECTED_SIZE, WORKBOOK_PATH, download_workbook):
    download_status = download_workbook(
        DOWNLOAD_URL, WORKBOOK_PATH, EXPECTED_SIZE, EXPECTED_SHA256
    )
    print(f"Workbook: {download_status} ({WORKBOOK_PATH})")
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Locate and interpret coordinate blocks

        Only **Figure1** and **Figure3** contain XYZ models. Figure1 has 14 side-by-side
        `Bin, x, y, z` blocks for GM12878 Dip-C chromosome 21 at 10 kb resolution. Figure3
        has 19 `x, y, z` blocks at 30 kb resolution, described by the paper as K562
        predictions in the chr21:29,372,390–31,322,257 STORM benchmark region. Other sheets
        contain summary statistics, contact calls, interactions, or methylation values.

        The authors' [`generate_matrix` function](https://github.com/wangjr03/Tensor-FLAMINGO/blob/main/tFlamingorLite/R/tflamingo.utils.R)
        defines `id = floor(position / resolution) + 1`. Thus Figure1's bins are one-based and
        its genomic starts are **`(Bin - 1) * 10000`**, not `Bin * 10000`. The raw bin is also
        retained. Figure3 has no bin column; its 63 rows cannot be placed unambiguously on the
        approximately 2 Mb interval, so `coord` is omitted and zero-based `bead_index` records
        worksheet order only. Both sheets' chromosome is `chr21`.
        """
    )
    return


@app.cell
def _():
    import re

    import openpyxl
    from openpyxl.utils import get_column_letter

    SHEET_LAYOUTS = {
        "Figure1": {
            "fields": ("Bin", "x", "y", "z"),
            "resolution_bp": 10_000,
            "experiment": "GM12878 Dip-C",
        },
        "Figure3": {
            "fields": ("x", "y", "z"),
            "resolution_bp": 30_000,
            "experiment": "K562 snHi-C / STORM benchmark",
        },
    }

    def discover_structures(path):
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        discovered = []
        try:
            for sheet_name, layout in SHEET_LAYOUTS.items():
                worksheet = workbook[sheet_name]
                heading_rows = list(
                    worksheet.iter_rows(min_row=1, max_row=4, values_only=True)
                )
                title = heading_rows[0][0]
                labels = heading_rows[2]
                headings = heading_rows[3]
                fields = layout["fields"]
                block_number = 0
                for offset, label in enumerate(labels):
                    if label is None or not str(label).strip():
                        continue
                    actual_headings = tuple(headings[offset : offset + len(fields)])
                    if actual_headings != fields:
                        raise ValueError(
                            f"{sheet_name} column {offset + 1}: expected {fields}, "
                            f"found {actual_headings}"
                        )
                    block_number += 1
                    label = str(label).strip()
                    safe_label = re.sub(r"[^A-Za-z0-9_-]+", "_", label).strip("_")
                    end_column = offset + len(fields)
                    discovered.append(
                        {
                            "name": f"{sheet_name.lower()}_{block_number:02d}_{safe_label}",
                            "sheet": sheet_name,
                            "title": str(title),
                            "model_id": label,
                            "block_number": block_number,
                            "offset": offset,
                            "source_columns": (
                                f"{get_column_letter(offset + 1)}:"
                                f"{get_column_letter(end_column)}"
                            ),
                            **layout,
                        }
                    )
        finally:
            workbook.close()
        return discovered

    return SHEET_LAYOUTS, discover_structures


@app.cell
def _(MAX_STRUCTURES, WORKBOOK_PATH, discover_structures):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    structures = discover_structures(WORKBOOK_PATH)
    counts = {sheet: sum(s["sheet"] == sheet for s in structures) for sheet in SHEET_LAYOUTS}
    if counts != {"Figure1": 14, "Figure3": 19}:
        raise ValueError(f"Unexpected coordinate-block counts: {counts}")
    names = [structure["name"] for structure in structures]
    if len(names) != len(set(names)):
        raise ValueError("Structure output names are not unique")

    selected_structures = (
        structures if MAX_STRUCTURES is None else structures[:MAX_STRUCTURES]
    )
    print(f"Discovered {len(structures)} structures; selected {len(selected_structures)}")
    return selected_structures, structures


@app.cell
def _(WORKBOOK_PATH, selected_structures):
    import math

    import openpyxl as _openpyxl

    def read_structure_rows(path, selected):
        """Read selected sheets once, rejecting incomplete or non-numeric XYZ rows."""
        workbook = _openpyxl.load_workbook(path, read_only=True, data_only=True)
        populated = []
        try:
            for sheet_name in dict.fromkeys(s["sheet"] for s in selected):
                sheet_structures = [s for s in selected if s["sheet"] == sheet_name]
                worksheet = workbook[sheet_name]
                last_column = max(
                    s["offset"] + len(s["fields"]) for s in sheet_structures
                )
                source_rows = list(
                    worksheet.iter_rows(
                        min_row=5, max_col=last_column, values_only=True
                    )
                )
                for structure in sheet_structures:
                    offset = structure["offset"]
                    width = len(structure["fields"])
                    records = []
                    for excel_row, source_row in enumerate(source_rows, start=5):
                        values = source_row[offset : offset + width]
                        blank = [
                            value is None
                            or (isinstance(value, str) and not value.strip())
                            for value in values
                        ]
                        if all(blank):
                            continue
                        if any(blank):
                            raise ValueError(
                                f"{structure['name']}, Excel row {excel_row}: incomplete row"
                            )
                        try:
                            numeric = [float(value) for value in values]
                        except (TypeError, ValueError) as error:
                            raise ValueError(
                                f"{structure['name']}, Excel row {excel_row}: non-numeric row"
                            ) from error
                        if not all(math.isfinite(value) for value in numeric):
                            raise ValueError(
                                f"{structure['name']}, Excel row {excel_row}: non-finite value"
                            )
                        if structure["sheet"] == "Figure1":
                            source_bin = numeric[0]
                            if source_bin < 1 or not source_bin.is_integer():
                                raise ValueError(
                                    f"{structure['name']}, Excel row {excel_row}: invalid Bin"
                                )
                            source_bin = int(source_bin)
                            records.append(
                                {
                                    "source_bin": source_bin,
                                    "coord": (source_bin - 1)
                                    * structure["resolution_bp"],
                                    "x": numeric[1],
                                    "y": numeric[2],
                                    "z": numeric[3],
                                }
                            )
                        else:
                            records.append(
                                {
                                    "bead_index": len(records),
                                    "x": numeric[0],
                                    "y": numeric[1],
                                    "z": numeric[2],
                                }
                            )
                    if not records:
                        raise ValueError(f"{structure['name']}: no coordinate rows")
                    populated.append({**structure, "records": records})
        finally:
            workbook.close()
        return populated

    populated_structures = read_structure_rows(WORKBOOK_PATH, selected_structures)
    return (populated_structures,)


@app.cell
def _(OUT_DIR, WORKBOOK_NAME, populated_structures):
    import pyarrow as pa

    def make_arrow_table(structure):
        records = structure["records"]
        arrays = [
            pa.array([record[axis] for record in records], type=pa.float64())
            for axis in ("x", "y", "z")
        ]
        fields = [
            pa.field(axis, pa.float64(), nullable=False) for axis in ("x", "y", "z")
        ]
        arrays.append(pa.array(["chr21"] * len(records), type=pa.string()))
        fields.append(pa.field("chr", pa.string(), nullable=False))

        if structure["sheet"] == "Figure1":
            arrays.append(
                pa.array([record["coord"] for record in records], type=pa.int64())
            )
            fields.append(pa.field("coord", pa.int64(), nullable=False))
            arrays.append(
                pa.array([record["source_bin"] for record in records], type=pa.int64())
            )
            fields.append(pa.field("source_bin", pa.int64(), nullable=False))
            coordinate_mapping = (
                "coord=(source_bin-1)*10000; source_bin is the workbook's one-based Bin"
            )
        else:
            arrays.append(
                pa.array([record["bead_index"] for record in records], type=pa.int64())
            )
            fields.append(pa.field("bead_index", pa.int64(), nullable=False))
            coordinate_mapping = (
                "coord omitted: no bin IDs; bead_index is zero-based worksheet order only"
            )

        metadata = {
            "paper_doi": "10.1038/s41467-025-58674-w",
            "source_file": WORKBOOK_NAME,
            "source_sheet": structure["sheet"],
            "source_title": structure["title"],
            "source_columns": structure["source_columns"],
            "model_id": structure["model_id"],
            "block_number": str(structure["block_number"]),
            "organism": "Homo sapiens",
            "experiment": structure["experiment"],
            "resolution_bp": str(structure["resolution_bp"]),
            "coordinate_units": "unspecified; copied unchanged from the workbook",
            "genomic_coordinates": coordinate_mapping,
        }
        if structure["sheet"] == "Figure3":
            metadata["paper_region"] = "chr21:29372390-31322257"
        schema = pa.schema(fields, metadata={k.encode(): v.encode() for k, v in metadata.items()})
        return pa.Table.from_arrays(arrays, schema=schema)

    def write_structure(structure, out_dir):
        table = make_arrow_table(structure)
        destination = out_dir / f"{structure['name']}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "name": structure["name"],
            "sheet": structure["sheet"],
            "model_id": structure["model_id"],
            "path": destination,
            "rows": table.num_rows,
            "resolution_bp": structure["resolution_bp"],
        }

    conversions = [write_structure(structure, OUT_DIR) for structure in populated_structures]
    for _conversion in conversions:
        print(f"Wrote {_conversion['path'].name}: {_conversion['rows']:,} rows")
    return conversions, make_arrow_table, pa, write_structure


@app.cell
def _(MAX_STRUCTURES, conversions, mo, structures):
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(structures)}** structures and wrote "
                f"**{len(conversions)}** Arrow files (`MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
            ),
            mo.ui.table(
                [
                    {
                        "file": f"{record['name']}.arrow",
                        "worksheet": record["sheet"],
                        "model_id": record["model_id"],
                        "rows": record["rows"],
                        "resolution_bp": record["resolution_bp"],
                    }
                    for record in conversions
                ]
            ),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Validate outputs

        Read each IPC file back, verify required Arrow types and genomic mapping, reject
        non-finite coordinates, and report row counts and observed XYZ ranges. The preview
        includes the first rows from the first converted model on each represented sheet.
        """
    )
    return


@app.cell
def _(conversions, pa):
    import numpy as np

    validation = []
    previews = []
    seen_sheets = set()
    for _conversion in conversions:
        conversion = _conversion
        with pa.ipc.open_file(conversion["path"]) as reader:
            table = reader.read_all()
        if table.num_rows != conversion["rows"]:
            raise ValueError(f"{conversion['name']}: row count changed after writing")
        for column in ("x", "y", "z"):
            if table.schema.field(column).type != pa.float64():
                raise TypeError(f"{conversion['name']}: {column} is not float64")
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{conversion['name']}: non-finite {column} values")
        if table.schema.field("chr").type != pa.string():
            raise TypeError(f"{conversion['name']}: chr is not string")
        if set(table["chr"].to_pylist()) != {"chr21"}:
            raise ValueError(f"{conversion['name']}: unexpected chromosome")

        if conversion["sheet"] == "Figure1":
            if table.schema.field("coord").type != pa.int64():
                raise TypeError(f"{conversion['name']}: coord is not int64")
            expected_coord = [
                (source_bin - 1) * 10_000 for source_bin in table["source_bin"].to_pylist()
            ]
            if table["coord"].to_pylist() != expected_coord:
                raise ValueError(f"{conversion['name']}: incorrect bin-to-bp conversion")
            coord_summary = f"{min(expected_coord):,}–{max(expected_coord):,} bp"
        else:
            if "coord" in table.column_names:
                raise ValueError(f"{conversion['name']}: coord must be absent for Figure3")
            if table["bead_index"].to_pylist() != list(range(table.num_rows)):
                raise ValueError(f"{conversion['name']}: bead_index does not preserve row order")
            coord_summary = "not available"

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            ranges[column] = (float(values.min()), float(values.max()))
        validation.append(
            {
                "file": conversion["path"].name,
                "rows": table.num_rows,
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "coord_range": coord_summary,
            }
        )
        if conversion["sheet"] not in seen_sheets:
            previews.extend(
                {"file": conversion["path"].name, **row}
                for row in table.slice(0, 3).to_pylist()
            )
            seen_sheets.add(conversion["sheet"])

    for row in validation:
        print(
            f"{row['file']}: rows={row['rows']:,}, "
            f"x={row['x_range']}, y={row['y_range']}, z={row['z_range']}, "
            f"coord={row['coord_range']}"
        )
    return np, previews, validation


@app.cell
def _(mo, previews, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow files containing "
                f"**{sum(row['rows'] for row in validation):,}** beads in total."
            ),
            mo.ui.table(validation),
            mo.md("### First three rows from each represented worksheet"),
            mo.ui.table(previews),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
