# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "openpyxl"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _(mo):
    mo.md(r"""
    # ec3D structures from Chowdhury et al. (2025)

    Convert the two genomically indexed 3D models in the paper's Source Data
    ZIP to Apache Arrow IPC files for uchimata. The paper is
    [Reconstructing the three-dimensional architecture of extrachromosomal
    DNA with ec3D](https://doi.org/10.1038/s41467-025-67614-7).

    The selected workbook contains **GBM39 ecDNA** and **GBM39HSR** models.
    Each has 251 beads representing 5-kb bins. The other workbooks contain
    matrices or summary statistics; the microscopy table in Supplementary
    Figure 11 has clique/time-point centroids rather than genomic loci.
    """)


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _():
    from pathlib import Path

    ROOT = Path(__file__).resolve().parent
    DATA_DIR = ROOT / "data"
    OUT_DIR = ROOT / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Set to a small integer for a trial run; None converts both models.
    MAX_STRUCTURES = None

    ZIP_NAME = "41467_2025_67614_MOESM16_ESM.zip"
    SOURCE_WORKBOOK_NAME = "Source data Supplementary Figure 14.xlsx"
    ANNOTATION_NAME = "41467_2025_67614_MOESM6_ESM.xlsx"
    RESOLUTION_BP = 5_000
    MODEL_SAMPLES = {
        "GBM39 structures": "GBM39",
        "GBM39HSR structures": "GBM39-HSR",
    }
    return (
        ANNOTATION_NAME,
        DATA_DIR,
        MAX_STRUCTURES,
        MODEL_SAMPLES,
        OUT_DIR,
        RESOLUTION_BP,
        SOURCE_WORKBOOK_NAME,
        ZIP_NAME,
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Download source and bin annotations

    Download the 4.36-MB Source Data ZIP and the 9.7-kB Supplementary Data 4
    workbook. Existing non-empty files are reused. The supplied PMC link is
    tried first; the publisher's static mirror is a fallback because the PMC
    URL may return 404. Supplementary Data 4 is needed for genomic positions.
    """)


@app.cell
def _(ANNOTATION_NAME, DATA_DIR, ZIP_NAME):
    from urllib.request import Request, urlopen

    springer_base = (
        "https://static-content.springer.com/esm/"
        "art%3A10.1038%2Fs41467-025-67614-7/MediaObjects/"
    )

    def download(urls: list[str], destination):
        if destination.is_file() and destination.stat().st_size > 0:
            print(f"Using existing {destination} ({destination.stat().st_size:,} bytes)")
            return destination

        errors = []
        temporary = destination.with_suffix(destination.suffix + ".part")
        for url in urls:
            try:
                request = Request(
                    url,
                    headers={"User-Agent": "uchimata-dataset-converter/1.0"},
                )
                with urlopen(request, timeout=90) as response:
                    length = response.headers.get("Content-Length")
                    if length is not None and int(length) > 5 * 1024**3:
                        raise ValueError(f"Refusing download larger than 5 GB: {length} bytes")
                    with temporary.open("wb") as output:
                        while chunk := response.read(1024 * 1024):
                            output.write(chunk)
                if temporary.stat().st_size == 0:
                    raise ValueError("Downloaded an empty file")
                temporary.replace(destination)
                print(f"Downloaded {destination} from {url}")
                return destination
            except Exception as error:
                errors.append(f"{url}: {error}")
                temporary.unlink(missing_ok=True)
        raise RuntimeError("All downloads failed:\n" + "\n".join(errors))

    source_zip = download(
        [
            f"https://pmc.ncbi.nlm.nih.gov/articles/PMC12830899/bin/{ZIP_NAME}",
            springer_base + ZIP_NAME,
        ],
        DATA_DIR / ZIP_NAME,
    )
    annotation_path = download(
        [springer_base + ANNOTATION_NAME], DATA_DIR / ANNOTATION_NAME
    )
    return annotation_path, source_zip


@app.cell
def _(mo):
    mo.md(r"""
    ## Extract the structure workbook

    The archive has 12 XLSX files. Only Supplementary Figure 14 is needed:
    its two `structures` sheets hold unlabeled X/Y/Z columns. The corresponding
    251-by-251 Hi-C sheets confirm the matrix order, but are not exported.
    """)


@app.cell
def _(DATA_DIR, SOURCE_WORKBOOK_NAME, mo, source_zip):
    from zipfile import ZipFile

    extract_dir = DATA_DIR / "source_data"
    extract_dir.mkdir(exist_ok=True)
    workbook_path = extract_dir / SOURCE_WORKBOOK_NAME

    with ZipFile(source_zip) as archive:
        archive_listing = [
            {"file": info.filename, "uncompressed_bytes": info.file_size}
            for info in archive.infolist()
            if not info.is_dir()
        ]
        if SOURCE_WORKBOOK_NAME not in archive.namelist():
            raise FileNotFoundError(f"{SOURCE_WORKBOOK_NAME} is absent from the ZIP")
        if not workbook_path.exists():
            workbook_path.write_bytes(archive.read(SOURCE_WORKBOOK_NAME))
            print(f"Extracted {workbook_path}")

    mo.vstack(
        [
            mo.md(f"The ZIP contains **{len(archive_listing)} workbooks**."),
            mo.ui.table(archive_listing),
        ]
    )
    return (workbook_path,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Reconstruct the genomic bins

    The coordinate sheets themselves have no chromosome or positions. The
    paper states that these models use **hg38, 5-kb bins**. Supplementary Data
    4 lists the same three ordered, forward chr7 segments for GBM39 and
    GBM39-HSR. Following ec3D's `read_ecDNA_cycle` and `extract_matrix`
    functions, round each segment boundary to the nearest 5 kb and emit bin
    starts in cycle order (reversing a segment if its orientation is `-`).
    This gives **72 + 91 + 88 = 251 bins**, exactly matching each XYZ sheet.

    The first starts are 54,765,000, 55,155,000, and 55,610,000 bp. This is an
    annotation reconstructed from the paper's inputs, not an invented index
    over one uninterrupted interval. Segment junctions are preserved in order.
    """)


@app.cell
def _(MODEL_SAMPLES, RESOLUTION_BP, annotation_path):
    from openpyxl import load_workbook

    annotation_wb = load_workbook(annotation_path, read_only=True, data_only=True)
    annotation_ws = annotation_wb.active
    samples = set(MODEL_SAMPLES.values())
    segments_by_sample = {sample: [] for sample in samples}

    for row in annotation_ws.iter_rows(min_row=4, max_col=5, values_only=True):
        if row[0] not in samples:
            continue
        sample, chrom, start, end, orientation = row
        start = round(float(start) / RESOLUTION_BP) * RESOLUTION_BP
        end = round(float(end) / RESOLUTION_BP) * RESOLUTION_BP
        segments_by_sample[sample].append(
            (str(chrom), int(start), int(end), str(orientation))
        )
    annotation_wb.close()

    def make_bins(segments):
        bins = []
        for chrom, start, end, orientation in segments:
            segment_bins = [(chrom, position) for position in range(start, end, RESOLUTION_BP)]
            if orientation == "-":
                segment_bins.reverse()
            elif orientation != "+":
                raise ValueError(f"Unexpected orientation: {orientation}")
            bins.extend(segment_bins)
        return bins

    bins_by_sheet = {
        sheet: make_bins(segments_by_sample[sample])
        for sheet, sample in MODEL_SAMPLES.items()
    }
    annotation_summary = [
        {
            "sample": sample,
            "segments": len(segments_by_sample[sample]),
            "bins_per_segment": [
                (end - start) // RESOLUTION_BP
                for _, start, end, _ in segments_by_sample[sample]
            ],
            "total_bins": len(make_bins(segments_by_sample[sample])),
        }
        for sample in MODEL_SAMPLES.values()
    ]
    print(annotation_summary)
    return annotation_summary, bins_by_sheet


@app.cell
def _(annotation_summary, mo):
    mo.vstack(
        [
            mo.md("Annotation check (the bin totals must equal the XYZ row counts):"),
            mo.ui.table(annotation_summary),
        ]
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Convert to Arrow

    Rows are read in published order. X/Y/Z remain float64 and are not scaled
    or centered; their physical units are unspecified in the source. Each bead
    receives its reconstructed `chr` string and genomic bin start (`coord`,
    int64 bp). `MAX_STRUCTURES` limits this loop when set to an integer.
    Files are written with `pyarrow.ipc.new_file`, one file per structure.
    """)


@app.cell
def _(MAX_STRUCTURES, MODEL_SAMPLES, OUT_DIR, bins_by_sheet, workbook_path):
    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc
    from openpyxl import load_workbook as _load_workbook

    structure_wb = _load_workbook(workbook_path, read_only=True, data_only=True)
    selected_sheets = list(MODEL_SAMPLES)
    if MAX_STRUCTURES is not None:
        if not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0:
            raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
        selected_sheets = selected_sheets[:MAX_STRUCTURES]

    results = []
    for sheet in selected_sheets:
        if sheet not in structure_wb.sheetnames:
            raise KeyError(f"Missing expected worksheet: {sheet}")

        coordinate_rows = [
            row[:3]
            for row in structure_wb[sheet].iter_rows(values_only=True)
            if any(value is not None for value in row[:3])
        ]
        xyz = np.asarray(coordinate_rows, dtype=np.float64)
        bins = bins_by_sheet[sheet]
        if xyz.ndim != 2 or xyz.shape[1] != 3:
            raise ValueError(f"{sheet}: expected three numeric columns, got {xyz.shape}")
        if not np.isfinite(xyz).all():
            raise ValueError(f"{sheet}: coordinates contain NaN or infinity")
        if len(xyz) != len(bins):
            raise ValueError(
                f"{sheet}: {len(xyz)} coordinate rows but {len(bins)} annotated bins"
            )

        name = sheet.removesuffix(" structures")
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={
                b"structure": name.encode(),
                b"source": str(workbook_path).encode(),
                b"assembly": b"hg38",
                b"resolution_bp": b"5000",
                b"coordinate_units": b"unspecified",
            },
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, 0], type=pa.float64()),
                pa.array(xyz[:, 1], type=pa.float64()),
                pa.array(xyz[:, 2], type=pa.float64()),
                pa.array([chrom for chrom, _ in bins], type=pa.string()),
                pa.array([start for _, start in bins], type=pa.int64()),
            ],
            schema=schema,
        )

        output_path = OUT_DIR / f"{name}.arrow"
        with output_path.open("wb") as sink:
            with ipc.new_file(sink, table.schema) as writer:
                writer.write_table(table)
        results.append({"name": name, "path": output_path})
        print(f"Wrote {output_path}: {table.num_rows} rows, schema {table.schema.names}")

    structure_wb.close()
    return (results,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Verify the exported files

    Reopen every Arrow IPC file, check its schema and row count, and report
    coordinate ranges plus a short preview. Both files should contain 251
    chr7 beads with starts from 54,765,000 through 56,045,000 bp, spanning
    the three ordered segments. Coordinates are inferred consensus models,
    not direct imaging measurements.
    """)


@app.cell
def _(mo, results):
    import pyarrow as _pa
    import pyarrow.ipc as _ipc

    verification_rows = []
    previews = {}
    for _result in results:
        with _result["path"].open("rb") as _source:
            _table = _ipc.open_file(_source).read_all()
        if _table.schema.names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"Unexpected schema in {_result['path']}: {_table.schema}")
        if _table.num_rows != 251:
            raise ValueError(f"Unexpected row count in {_result['path']}: {_table.num_rows}")

        _row = {
            "file": _result["path"].name,
            "rows": _table.num_rows,
            "chromosomes": ",".join(sorted(set(_table.column("chr").to_pylist()))),
            "first_coord": _table.column("coord")[0].as_py(),
            "last_coord": _table.column("coord")[-1].as_py(),
        }
        for _axis in ("x", "y", "z"):
            _values = _table.column(_axis).to_pylist()
            _row[f"{_axis}_min"] = min(_values)
            _row[f"{_axis}_max"] = max(_values)
        verification_rows.append(_row)
        previews[_result["name"]] = _table.slice(0, 3).to_pylist()

    verification = _pa.Table.from_pylist(verification_rows)
    print(verification)
    for _name, _preview in previews.items():
        print(f"\n{_name}, first three rows:")
        for _preview_row in _preview:
            print(_preview_row)

    mo.vstack(
        [
            mo.md(f"Verified **{len(results)} Arrow files**."),
            mo.ui.table(verification_rows),
        ]
    )


if __name__ == "__main__":
    app.run()
