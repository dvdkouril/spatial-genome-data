# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        """
        # Three-colour 3D-FISH configurations → Arrow

        Convert the raw imaging coordinate tables for Jerković *et al.*,
        **A scaffolding element rewires local 3D chromatin architecture during
        differentiation**, *Nature Communications* (2026),
        [10.1038/s41467-026-77603-z](https://doi.org/10.1038/s41467-026-77603-z).
        The supplied data are the nine CSVs under
        [`Figures/Figure_4/Raw_data` and `Figures/ExtDataFigure_7/Raw_data`](https://github.com/cavallifly/Jerkovic_et_al_NatCommun_2026/tree/main/Figures).

        These are not polymer-chain genome models. Every complete source row is
        one observed **Prom–EnhA–EnhB triangle** at the mouse *Zfp608* locus.
        Each complete triangle becomes one three-row Arrow IPC structure. Image,
        nucleus and focus identifiers keep the observations traceable. The full
        raw-input download is only about 1.02 MiB.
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

    # Number of complete triangles to convert, across CSVs in the order below.
    # Set to a nonnegative integer for a quick trial; None converts all 3,408.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    # The paper Methods explicitly locate the promoter/A/B targets on mm10 chr18.
    CHROMOSOME = "chr18"
    SOURCE_ROOT = (
        "https://raw.githubusercontent.com/cavallifly/"
        "Jerkovic_et_al_NatCommun_2026/main/Figures/"
    )
    # Paths are relative to SOURCE_ROOT; sizes were read from the GitHub tree.
    SOURCE_FILES = (
        ("Figure_4/Raw_data/NPC_wt_rep1_merge.csv", 51_887),
        ("Figure_4/Raw_data/NPC_WT_rep3_merge.csv", 158_705),
        ("Figure_4/Raw_data/NPC_dA_rep1_merge.csv", 124_679),
        ("Figure_4/Raw_data/NPC_dA_rep2_merge.csv", 54_585),
        ("Figure_4/Raw_data/NPC_dA_rep3_merge.csv", 203_008),
        ("ExtDataFigure_7/Raw_data/ESC_WT_Rep1_merge_25Fields.csv", 45_733),
        ("ExtDataFigure_7/Raw_data/ESC_WT_Rep2_merge_38Fields.csv", 111_811),
        ("ExtDataFigure_7/Raw_data/NPC_WT_Rep1_merge_21Fields.csv", 129_761),
        ("ExtDataFigure_7/Raw_data/NPC_WT_Rep2_merge_34Fields.csv", 194_463),
    )
    return (
        CHROMOSOME,
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_FILES,
        SOURCE_ROOT,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download the raw CSVs

        Files are cached at the corresponding paths below `data/` and skipped
        when their checked sizes match. Partial downloads use a `.part` suffix.
        All nine small raw tables are fetched even for a limited trial;
        `MAX_STRUCTURES` is applied to complete triangles during conversion.
        """
    )
    return


@app.cell
def _(DATA_DIR, MAX_DOWNLOAD_BYTES, SOURCE_FILES, SOURCE_ROOT):
    import os
    import urllib.request

    expected_total = sum(size for _, size in SOURCE_FILES)
    print(
        f"Raw inputs: {len(SOURCE_FILES)} tables, "
        f"{expected_total / 1024**2:.2f} MiB"
    )

    def download_csv(relative_path, expected_size):
        if expected_size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing a single file larger than 5 GiB: {relative_path}")
        url = SOURCE_ROOT + relative_path
        destination = DATA_DIR / relative_path
        if destination.exists() and destination.stat().st_size == expected_size:
            print(f"Cached: {relative_path} ({expected_size:,} bytes)")
            return destination, relative_path, url
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_suffix(destination.suffix + ".part")
        request = urllib.request.Request(
            url, headers={"User-Agent": "jerkovic-fish-arrow-converter/1.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                with partial.open("wb") as sink:
                    transferred = 0
                    while chunk := response.read(1024**2):
                        transferred += len(chunk)
                        if transferred > MAX_DOWNLOAD_BYTES:
                            raise ValueError(f"Download exceeded 5 GiB: {relative_path}")
                        sink.write(chunk)
            actual_size = partial.stat().st_size
            if actual_size != expected_size:
                raise OSError(
                    f"Size changed or incomplete download for {relative_path}: "
                    f"{actual_size:,} bytes, expected {expected_size:,}"
                )
            os.replace(partial, destination)
            print(f"Downloaded: {relative_path} ({actual_size:,} bytes)")
        finally:
            partial.unlink(missing_ok=True)
        return destination, relative_path, url

    downloaded_sources = [
        download_csv(relative_path, expected_size)
        for relative_path, expected_size in SOURCE_FILES
    ]
    return (downloaded_sources,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Expand and scale the three-locus observations

        All tables have 21 semicolon-delimited columns and the same nine fields
        `xFC1`…`zFC3`. The authors' readme and Procrustes scripts establish
        **FC1 = Prom, FC2 = EnhA, FC3 = EnhB** and scale x/y by **40 nm** and z
        by **140 nm**. Thus the CSV pixel/slice coordinates become physical nm;
        no alignment, centring or outlier repair is applied. Rows with any
        missing/non-finite coordinate among the nine fields are omitted as
        incomplete triangles.

        Each complete source row becomes exactly one Arrow file with three rows
        in Prom/EnhA/EnhB order. `observation_id` is
        `<source CSV>:<1-based data row>` and is also encoded in the filename.
        A nucleus can have multiple triangles, represented by distinct files.
        """
    )
    return


@app.cell
def _(CHROMOSOME):
    import csv
    import math as _math

    import pyarrow as pa

    COORDINATE_FIELDS = tuple(
        f"{axis}FC{focus}" for focus in (1, 2, 3) for axis in ("x", "y", "z")
    )
    LOCUS_NAMES = ("Prom", "EnhA", "EnhB")

    def finite_number(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        return number if _math.isfinite(number) else None

    def optional_integer(value):
        number = finite_number(value)
        if number is None or not number.is_integer():
            return None
        return int(number)

    def convert_replicate(
        source_path, relative_path, source_url, output_dir, structure_limit
    ):
        columns = {
            name: []
            for name in (
                "x", "y", "z", "chr", "observation_id", "locus", "image_id",
                "dapi_id", "focus_id", "source_row",
            )
        }
        raw_rows = 0
        complete_triads = 0
        complete_nuclei = set()
        complete_fields = set()

        with source_path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source, delimiter=";")
            required = set(COORDINATE_FIELDS) | {
                "image_ID", "DAPI_ID", "ID_FC1", "ID_FC2", "ID_FC3"
            }
            if reader.fieldnames is None or not required.issubset(reader.fieldnames):
                raise ValueError(f"Unexpected or missing header in {source_path}")

            for source_row, row in enumerate(reader, start=1):
                raw_rows += 1
                values = [finite_number(row[field]) for field in COORDINATE_FIELDS]
                if any(value is None for value in values):
                    continue
                complete_triads += 1
                complete_nuclei.add((row["image_ID"], row["DAPI_ID"]))
                complete_fields.add(row["image_ID"])
                observation_id = f"{source_path.name}:{source_row}"
                for offset, locus in enumerate(LOCUS_NAMES):
                    focus = offset + 1
                    x, y, z = values[offset * 3:(offset + 1) * 3]
                    columns["x"].append(x * 40.0)
                    columns["y"].append(y * 40.0)
                    columns["z"].append(z * 140.0)
                    columns["chr"].append(CHROMOSOME)
                    columns["observation_id"].append(observation_id)
                    columns["locus"].append(locus)
                    columns["image_id"].append(row["image_ID"] or None)
                    columns["dapi_id"].append(row["DAPI_ID"] or None)
                    columns["focus_id"].append(optional_integer(row[f"ID_FC{focus}"]))
                    columns["source_row"].append(source_row)

        metadata = {
            b"coordinate_units": b"nm",
            b"paper_doi": b"10.1038/s41467-026-77603-z",
            b"genome_assembly": b"mm10; exact FISH probe starts are unavailable",
            b"source_url": source_url.encode(),
            b"source_path": relative_path.encode(),
            b"layout": b"One observed Prom, EnhA, EnhB triangle; three rows",
            b"scaling": b"x and y multiplied by 40; z multiplied by 140",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("observation_id", pa.string(), nullable=False),
                pa.field("locus", pa.string(), nullable=False),
                pa.field("image_id", pa.string()),
                pa.field("dapi_id", pa.string()),
                pa.field("focus_id", pa.int64()),
                pa.field("source_row", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array(columns["x"], type=pa.float64()),
                pa.array(columns["y"], type=pa.float64()),
                pa.array(columns["z"], type=pa.float64()),
                pa.array(columns["chr"], type=pa.string()),
                pa.array(columns["observation_id"], type=pa.string()),
                pa.array(columns["locus"], type=pa.string()),
                pa.array(columns["image_id"], type=pa.string()),
                pa.array(columns["dapi_id"], type=pa.string()),
                pa.array(columns["focus_id"], type=pa.int64()),
                pa.array(columns["source_row"], type=pa.int64()),
            ],
            schema=schema,
        )
        selected_triads = (
            complete_triads
            if structure_limit is None
            else min(complete_triads, structure_limit)
        )
        output_prefix = relative_path.replace("/Raw_data/", "__").replace("/", "__")
        output_prefix = output_prefix.removesuffix(".csv")
        destinations = []
        for triad_index in range(selected_triads):
            triad = table.slice(3 * triad_index, 3)
            source_row = triad["source_row"][0].as_py()
            destination = output_dir / (
                f"{output_prefix}__row_{source_row:06d}.arrow"
            )
            temporary = destination.with_suffix(".arrow.tmp")
            try:
                with temporary.open("wb") as sink:
                    with pa.ipc.new_file(sink, triad.schema) as writer:
                        writer.write_table(triad)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
            destinations.append(destination)

        stats = {
            "group": output_prefix,
            "source": relative_path,
            "raw_rows": raw_rows,
            "available_triads": complete_triads,
            "converted_triads": selected_triads,
            "skipped": raw_rows - complete_triads,
            "fields": len(complete_fields),
            "nuclei": len(complete_nuclei),
            "rows": 3 * selected_triads,
        }
        print(
            f"{output_prefix}: wrote {selected_triads:,} of {complete_triads:,} "
            f"complete triangles; skipped {raw_rows - complete_triads:,} "
            "incomplete source rows"
        )
        return destinations, stats

    return convert_replicate, pa


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, convert_replicate, downloaded_sources):
    if MAX_STRUCTURES is not None and MAX_STRUCTURES < 0:
        raise ValueError("MAX_STRUCTURES must be None or a nonnegative integer")
    remaining = MAX_STRUCTURES
    conversions = []
    for source_path, relative_path, source_url in downloaded_sources:
        if remaining == 0:
            break
        paths, stats = convert_replicate(
            source_path, relative_path, source_url, OUT_DIR, remaining
        )
        conversions.append((paths, stats))
        if remaining is not None:
            remaining -= len(paths)
    written_files = [path for paths, _ in conversions for path in paths]
    return conversions, written_files


@app.cell
def _(mo):
    mo.md(
        """
        ## Read the Arrow files back and validate them

        The check below reopens every IPC file, verifies its coordinate types,
        finite values, three-row structure and Prom/EnhA/EnhB order, and reports
        counts and ranges per source table. The paper identifies the locus as
        mm10 **chr18**, so `chr` is filled. Exact FISH-probe start positions are
        not in the tables or Methods, so `coord` is deliberately absent rather
        than approximated from deletion intervals.
        """
    )
    return


@app.cell
def _(CHROMOSOME, conversions, mo, pa, written_files):
    import math

    import numpy as np

    verification = []
    global_minima = {axis: math.inf for axis in "xyz"}
    global_maxima = {axis: -math.inf for axis in "xyz"}

    for replicate_paths, source_stats in conversions:
        record = dict(source_stats)
        for path_index, path in enumerate(replicate_paths):
            with pa.ipc.open_file(str(path)) as reader:
                table = reader.read_all()
            assert table.num_rows == 3
            assert all(
                table.schema.field(axis).type == pa.float64() for axis in "xyz"
            )
            assert table.schema.field("chr").type == pa.string()
            assert "coord" not in table.column_names
            assert table["chr"].to_pylist() == [CHROMOSOME] * 3
            assert table["locus"].to_pylist() == ["Prom", "EnhA", "EnhB"]
            assert len(set(table["observation_id"].to_pylist())) == 1
            assert table["observation_id"][0].as_py().endswith(
                f":{table['source_row'][0].as_py()}"
            )
            for axis in "xyz":
                values = table[axis].to_numpy(zero_copy_only=False)
                assert values.dtype == np.float64 and np.isfinite(values).all()
                minimum, maximum = float(values.min()), float(values.max())
                range_key = f"{axis}_range_values"
                if path_index == 0:
                    record[range_key] = [minimum, maximum]
                else:
                    record[range_key][0] = min(record[range_key][0], minimum)
                    record[range_key][1] = max(record[range_key][1], maximum)
                global_minima[axis] = min(global_minima[axis], minimum)
                global_maxima[axis] = max(global_maxima[axis], maximum)
        for axis in "xyz":
            minimum, maximum = record.pop(f"{axis}_range_values")
            record[f"{axis}_range"] = f"{minimum:.1f}–{maximum:.1f}"
        verification.append(record)
        print(
            f"{record['group']}: {len(replicate_paths):,} structures, {record['rows']:,} rows; "
            + ", ".join(
                f"{axis}={record[f'{axis}_range']} nm" for axis in "xyz"
            )
        )

    if written_files:
        print("\nSchema of the first output:")
        with pa.ipc.open_file(str(written_files[0])) as reader:
            first_table = reader.read_all()
        print(first_table.schema)
        print("\nFirst output (one complete three-locus structure):")
        for row in first_table.to_pylist():
            print(row)

    if verification:
        columns = (
            "group", "raw_rows", "available_triads", "converted_triads", "rows",
            "skipped", "fields", "nuclei", "x_range", "y_range", "z_range",
        )
        lines = [
            f"**{len(written_files):,} Arrow structures**, each with exactly 3 rows; "
            f"{sum(row['rows'] for row in verification):,} coordinate rows total.  ",
            "Ranges below are in nm. `raw_rows`, `available_triads`, `skipped`, "
            "`fields` and `nuclei` describe the whole source table, including any "
            "structures not selected by `MAX_STRUCTURES`.",
            "",
            "| " + " | ".join(columns) + " |",
            "|" + "|".join("---" for _ in columns) + "|",
        ]
        lines.extend(
            "| " + " | ".join(str(record[column]) for column in columns) + " |"
            for record in verification
        )
        lines.extend(
            [
                "",
                "Global coordinate ranges: "
                + "; ".join(
                    f"**{axis} {global_minima[axis]:.1f}–{global_maxima[axis]:.1f} nm**"
                    for axis in "xyz"
                )
                + ".",
            ]
        )
        summary = mo.md("\n".join(lines))
    else:
        summary = mo.md(
            "No structures selected. Set `MAX_STRUCTURES = None` or a positive integer."
        )
    summary
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Interpretation and caveats

        - One Arrow file is one imaged triangle, **not** one continuous chromosome.
          Different files can come from the same image field or nucleus.
        - These are raw imaging coordinates, not the 2D PCA coordinates in the
          separate `Aligned_data/*AfterAPC.csv` files.
        - The 40/40/140 nm values describe imaging voxel sampling, not genomic
          resolution. The paper Methods support `chr = "chr18"` (mm10), but do
          not give exact probe starts, so no `coord` values are invented.
        - Eight complete source rows in the Extended Data Figure 7 tables have
          anomalously large, integer-looking coordinates (for example `734125`
          among ordinary values near `734.1`). They are preserved exactly as
          published and inflate the reported maxima. Review whether decimal
          points were lost before using those eight observations quantitatively;
          this notebook does not guess corrections or filter them silently.
        - See the authors' [`ProcrusteAnalysis_NPC_WT.R`](https://github.com/cavallifly/Jerkovic_et_al_NatCommun_2026/blob/main/Figures/Figure_4/Aligned_data/Scripts/ProcrusteAnalysis_NPC_WT.R)
          for the coordinate scaling and locus mapping used here.
        """
    )
    return


if __name__ == "__main__":
    app.run()
