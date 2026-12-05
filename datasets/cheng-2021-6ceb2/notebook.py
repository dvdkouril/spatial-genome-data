# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "scipy"]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    mo.md(
        r"""
        # Cheng et al. (2021): X-chromosome traces to Arrow

        Convert the single-copy active-X (Xa) and inactive-X (Xi) chromatin traces
        accompanying **“TAD-like single-cell domain structures exist on both active and
        inactive X chromosomes and persist under epigenetic perturbations”**
        ([10.1186/s13059-021-02523-8](https://doi.org/10.1186/s13059-021-02523-8)).
        The structures come from the authors'
        [GenomeBiology2021 data page](https://campuspress.yale.edu/wanglab/GenomeBiology2021).

        Each MATLAB struct is one single-chromosome-copy observation, not a modeled
        ensemble. Each output `out/<condition>_<Xa|Xi>_<model>.arrow` contains one such
        trace, with 28 rows and original coordinates in **micrometers**.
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

    # None converts all structures. Set this to a small integer for a quick trial.
    MAX_STRUCTURES = None

    ARCHIVE_NAME = "CodesAndDataPackage.zip"
    EXPECTED_BYTES = 3_110_332
    # The Zenodo API publishes this MD5; SHA-256 was calculated from that same archive.
    EXPECTED_MD5 = "ceacad72deea141ceca50fd387482fb5"
    EXPECTED_SHA256 = "10593bdfaad7fbb0b54f66d9f118a66fafb39c289b41b937b604e30e7c41f485"
    SOURCE_URLS = (
        # This archived copy is byte-identical to the file linked by the lab page.
        "https://zenodo.org/api/records/5548147/files/CodesAndDataPackage.zip/content",
        "http://192.99.37.111/downloads/ChrXSingleCellDomains/CodesAndDataPackage.zip",
    )

    # Genomic regions are stated in the paper's Probe design and synthesis section.
    # The remaining seven condition folders use the main target region.
    N_BEADS = 28
    BP_PER_BEAD = 30_000
    MAIN_REGION_START = 76_800_000
    REGION_STARTS = {
        "IMR90_Control_NewClosedTAD": 8_280_000,
        "IMR90_Control_NewOpenTAD": 100_040_000,
    }
    EXPECTED_CONDITIONS = frozenset(
        {
            "5Aza",
            "amanitin",
            "DMOG",
            "GSK126",
            "IMR90_Control",
            "IMR90_Control_NewClosedTAD",
            "IMR90_Control_NewOpenTAD",
            "RPE1_Control",
            "TSA_NaBu",
        }
    )
    return (
        ARCHIVE_NAME,
        BASE_DIR,
        BP_PER_BEAD,
        DATA_DIR,
        EXPECTED_BYTES,
        EXPECTED_CONDITIONS,
        EXPECTED_MD5,
        EXPECTED_SHA256,
        MAIN_REGION_START,
        MAX_STRUCTURES,
        N_BEADS,
        OUT_DIR,
        REGION_STARTS,
        SOURCE_URLS,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download the authors' package

        Download only the 3,110,332-byte `CodesAndDataPackage.zip` into `data/`.
        The primary URL is the paper's [Zenodo record 5548147](https://doi.org/10.5281/zenodo.5548147);
        the original lab-page URL is a fallback. Both have the same expected content.
        A cached file with the expected size and SHA-256 is reused. Size and checksum
        checks reject incomplete or changed downloads before any MATLAB file is read.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_NAME,
    DATA_DIR,
    EXPECTED_BYTES,
    EXPECTED_MD5,
    EXPECTED_SHA256,
    SOURCE_URLS,
):
    import hashlib
    import os
    from urllib.request import Request, urlopen

    def checksum(path, algorithm):
        digest = hashlib.new(algorithm)
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024**2), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def download_package():
        destination = DATA_DIR / ARCHIVE_NAME
        if (
            destination.is_file()
            and destination.stat().st_size == EXPECTED_BYTES
            and checksum(destination, "sha256") == EXPECTED_SHA256
        ):
            print(f"Using cached {destination.name} ({EXPECTED_BYTES:,} bytes)")
            return destination

        temporary = destination.with_suffix(".zip.part")
        errors = []
        try:
            for url in SOURCE_URLS:
                try:
                    request = Request(
                        url, headers={"User-Agent": "cheng-2021-arrow-converter/1.0"}
                    )
                    with urlopen(request, timeout=90) as response:
                        declared_size = response.headers.get("Content-Length")
                        if declared_size is not None and int(declared_size) != EXPECTED_BYTES:
                            raise ValueError(
                                f"Server reports {declared_size} bytes, expected {EXPECTED_BYTES}"
                            )
                        with temporary.open("wb") as output:
                            total = 0
                            while chunk := response.read(1024**2):
                                total += len(chunk)
                                if total > EXPECTED_BYTES:
                                    raise ValueError("Download exceeds the expected file size")
                                output.write(chunk)
                    if temporary.stat().st_size != EXPECTED_BYTES:
                        raise ValueError(
                            f"Downloaded {temporary.stat().st_size:,} of {EXPECTED_BYTES:,} bytes"
                        )
                    if checksum(temporary, "md5") != EXPECTED_MD5:
                        raise ValueError("MD5 differs from the Zenodo record")
                    if checksum(temporary, "sha256") != EXPECTED_SHA256:
                        raise ValueError("SHA-256 differs from the inspected archive")
                    os.replace(temporary, destination)
                    print(f"Downloaded {destination.name} from {url}")
                    return destination
                except Exception as error:
                    errors.append(f"{url}: {type(error).__name__}: {error}")
                    print(f"Download failed; trying the next source: {errors[-1]}")
        finally:
            temporary.unlink(missing_ok=True)
        raise RuntimeError("Could not download the source package:\n" + "\n".join(errors))

    archive_path = download_package()
    return archive_path, checksum


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the MATLAB struct arrays

        No extraction to disk is needed. Each of the 18 `TracingData/*/AllX[ai]Chr.mat`
        members is read directly from the ZIP with SciPy. The folder supplies the
        condition, the filename supplies Xa or Xi, and each struct-array element is one
        structure. Each element has length-28 `x`, `y`, `z`, and `r` fields; unrelated
        fluorescence/QC fields in some files are not needed.

        The conversion retains **every** struct, including traces with fewer detected
        loci than the thresholds used for some analyses in the paper.
        """
    )
    return


@app.cell
def _(
    EXPECTED_CONDITIONS,
    MAIN_REGION_START,
    N_BEADS,
    REGION_STARTS,
    archive_path,
):
    import io
    import re
    from zipfile import ZipFile

    import numpy as np
    from scipy.io import loadmat

    member_pattern = re.compile(
        r"CodesAndDataPackage/TracingData/([^/]+)/All(Xa|Xi)Chr\.mat$"
    )

    def model_vector(model, field):
        values = np.asarray(model[field]).reshape(-1)
        if values.shape != (N_BEADS,):
            raise ValueError(f"Expected {N_BEADS} values for {field}, got {values.shape}")
        return values

    sources = []
    with ZipFile(archive_path) as package:
        for member in sorted(package.namelist()):
            match = member_pattern.fullmatch(member)
            if match is None:
                continue
            condition, state = match.groups()
            variable = f"All{state}Chr"
            models = loadmat(io.BytesIO(package.read(member)), squeeze_me=False)[variable]
            if models.size == 0:
                raise ValueError(f"No structures in {member}")

            for model_index, model in enumerate(models.flat, start=1):
                coordinates = {
                    source_axis: np.asarray(
                        model_vector(model, source_axis), dtype=np.float64
                    )
                    for source_axis in "xyz"
                }
                source_r = model_vector(model, "r")
                if not np.isin(source_r, (0, 1)).all():
                    raise ValueError(f"Unexpected r values in {member}, model {model_index}")
                source_detected = source_r == 1
                for source_axis, source_values in coordinates.items():
                    if not np.isfinite(source_values).all():
                        raise ValueError(
                            f"Non-finite {source_axis} in {member}, model {model_index}"
                        )
                    if (source_values[~source_detected] != 0).any():
                        raise ValueError(
                            f"Undetected {source_axis} placeholders are not zero in {member}, "
                            f"model {model_index}"
                        )

            region_start = REGION_STARTS.get(condition, MAIN_REGION_START)
            sources.append(
                {
                    "condition": condition,
                    "state": state,
                    "member": member,
                    "variable": variable,
                    "models": models,
                    "region_start": region_start,
                }
            )

    conditions = {source["condition"] for source in sources}
    if conditions != EXPECTED_CONDITIONS or len(sources) != 18:
        raise ValueError(
            f"Expected 18 MATLAB files from nine conditions; found {len(sources)} files "
            f"and conditions {sorted(conditions)}"
        )

    return model_vector, np, sources


@app.cell
def _(N_BEADS, mo, np, sources):
    # Summaries are computed separately so the display never includes MATLAB arrays.
    source_inventory = []
    for source in sources:
        counts = [
            int((np.asarray(model["r"]).reshape(-1) == 1).sum())
            for model in source["models"].flat
        ]
        source_inventory.append(
            {
                "condition": source["condition"],
                "state": source["state"],
                "structures": int(source["models"].size),
                "region_start_hg18": source["region_start"],
                "detected_min": min(counts),
                "detected_max": max(counts),
                "rows": int(source["models"].size) * N_BEADS,
            }
        )
    total_structures = sum(row["structures"] for row in source_inventory)
    mo.vstack(
        [
            mo.md(
                f"Found **{len(source_inventory)} MATLAB files** containing "
                f"**{total_structures:,} structures**."
            ),
            mo.ui.table(source_inventory),
        ]
    )
    return source_inventory, total_structures


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Assign genomic positions and handle missing detections

        The paper defines each 840 kb region as **28 consecutive 30 kb segments**.
        Thus row `i` (zero-based) receives `coord = region_start + 30_000 * i`, and all
        rows receive `chr = "chrX"`. Coordinates are reference **hg18**, as stated by the
        paper. The two special folders use the closed/open regions below; every other
        folder uses the main region:

        | Condition folder | hg18 region |
        |---|---|
        | Main region (seven folders) | chrX:76,800,000–77,640,000 |
        | `IMR90_Control_NewClosedTAD` | chrX:8,280,000–9,120,000 |
        | `IMR90_Control_NewOpenTAD` | chrX:100,040,000–100,880,000 |

        Source `r = 1` marks a detected locus. For `r = 0`, the source x/y/z values are
        zero-filled placeholders, not observations at the origin. We write null x/y/z
        for those rows while preserving the original `r` (`uint8`) and all 28 genomic
        positions. Detected x/y/z values are copied unchanged in micrometers.
        """
    )
    return


@app.cell
def _(BP_PER_BEAD, N_BEADS, OUT_DIR, model_vector, np, sources):
    import os as _os

    import pyarrow as pa

    def write_structure(source, model_index):
        """Write one 1-based source model index as one Arrow IPC file."""
        model = source["models"].flat[model_index - 1]
        r = np.asarray(model_vector(model, "r"), dtype=np.uint8)
        detected = r == 1
        region_start = source["region_start"]
        coords_g = region_start + np.arange(N_BEADS, dtype=np.int64) * BP_PER_BEAD
        condition = source["condition"]
        state = source["state"]
        name = f"{condition}_{state}_{model_index:04d}"
        region_end = region_start + N_BEADS * BP_PER_BEAD

        metadata = {
            b"paper_doi": b"10.1186/s13059-021-02523-8",
            b"dataset_doi": b"10.5281/zenodo.5548147",
            b"source_page": b"https://campuspress.yale.edu/wanglab/GenomeBiology2021",
            b"source_member": source["member"].encode(),
            b"source_variable": source["variable"].encode(),
            b"model_index_1based": str(model_index).encode(),
            b"condition": condition.encode(),
            b"chromosome_state": (
                b"active X (Xa)" if state == "Xa" else b"inactive X (Xi)"
            ),
            b"coordinate_units": b"micrometers",
            b"assembly": b"hg18",
            b"region": f"chrX:{region_start}-{region_end}".encode(),
            b"bead_resolution_bp": str(BP_PER_BEAD).encode(),
            b"coord_definition": b"start of each consecutive 30-kb target segment, hg18",
            b"missing_coordinates": b"r=0: null x/y/z; source zero placeholders omitted",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64()),
                pa.field("y", pa.float64()),
                pa.field("z", pa.float64()),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("r", pa.uint8(), nullable=False),
            ],
            metadata=metadata,
        )
        coordinate_columns = [
            pa.array(
                np.asarray(model_vector(model, axis), dtype=np.float64),
                type=pa.float64(),
                mask=~detected,
            )
            for axis in "xyz"
        ]
        table = pa.Table.from_arrays(
            coordinate_columns
            + [
                pa.array(["chrX"] * N_BEADS, type=pa.string()),
                pa.array(coords_g, type=pa.int64()),
                pa.array(r, type=pa.uint8()),
            ],
            schema=schema,
        )

        destination = OUT_DIR / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "path": destination,
            "condition": condition,
            "state": state,
            "model_index": model_index,
            "detected": int(detected.sum()),
            "missing": int((~detected).sum()),
            "region_start": region_start,
        }

    selected = [
        (source, model_index)
        for source in sources
        for model_index in range(1, source["models"].size + 1)
    ]
    return pa, selected, write_structure


@app.cell
def _(MAX_STRUCTURES, mo, selected):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_structures = (
        selected if MAX_STRUCTURES is None else selected[:MAX_STRUCTURES]
    )
    print(
        f"Selected {len(selected_structures):,} of {len(selected):,} structures "
        f"(MAX_STRUCTURES={MAX_STRUCTURES!r})"
    )
    return (selected_structures,)


@app.cell
def _(selected_structures, write_structure):
    conversions = [
        write_structure(source, model_index)
        for source, model_index in selected_structures
    ]
    print(f"Wrote {len(conversions):,} Arrow IPC files")
    return (conversions,)


@app.cell
def _(BP_PER_BEAD, N_BEADS, conversions, mo, np, pa):
    ## Read every result back and verify the complete conversion.
    validation = []
    global_min = np.full(3, np.inf)
    global_max = np.full(3, -np.inf)
    for record in conversions:
        path = record["path"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z", "chr", "coord", "r"]:
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        if table.num_rows != N_BEADS:
            raise ValueError(f"Expected {N_BEADS} rows in {path.name}")
        expected_types = {
            "x": pa.float64(),
            "y": pa.float64(),
            "z": pa.float64(),
            "chr": pa.string(),
            "coord": pa.int64(),
            "r": pa.uint8(),
        }
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")

        r = table["r"].to_numpy(zero_copy_only=False)
        detected = r == 1
        if not np.isin(r, (0, 1)).all() or int(detected.sum()) != record["detected"]:
            raise ValueError(f"Detection flags changed in {path.name}")
        if table["chr"].to_pylist() != ["chrX"] * N_BEADS:
            raise ValueError(f"Unexpected chromosome in {path.name}")
        expected_coord = record["region_start"] + np.arange(N_BEADS) * BP_PER_BEAD
        if not np.array_equal(table["coord"].to_numpy(zero_copy_only=False), expected_coord):
            raise ValueError(f"Unexpected genomic positions in {path.name}")

        for axis_index, axis in enumerate("xyz"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if table[axis].null_count != record["missing"]:
                raise ValueError(f"Incorrect null count for {axis} in {path.name}")
            observed = values[detected]
            if not np.isfinite(observed).all():
                raise ValueError(f"Non-finite observed {axis} in {path.name}")
            global_min[axis_index] = min(global_min[axis_index], observed.min())
            global_max[axis_index] = max(global_max[axis_index], observed.max())

        validation.append(
            {
                "condition": record["condition"],
                "state": record["state"],
                "structures": 1,
                "rows": table.num_rows,
                "observed": int(detected.sum()),
                "missing": int((~detected).sum()),
            }
        )

    if conversions:
        validation_by_source = [
            {
                "condition": condition,
                "state": state,
                "structures": sum(
                    row["structures"]
                    for row in validation
                    if row["condition"] == condition and row["state"] == state
                ),
                "rows": sum(
                    row["rows"]
                    for row in validation
                    if row["condition"] == condition and row["state"] == state
                ),
                "observed": sum(
                    row["observed"]
                    for row in validation
                    if row["condition"] == condition and row["state"] == state
                ),
                "missing_nulls": sum(
                    row["missing"]
                    for row in validation
                    if row["condition"] == condition and row["state"] == state
                ),
            }
            for condition, state in dict.fromkeys(
                (row["condition"], row["state"]) for row in validation
            )
        ]
        total_rows = sum(row["rows"] for row in validation)
        total_observed = sum(row["observed"] for row in validation)
        total_missing = sum(row["missing"] for row in validation)
        result_summary = mo.vstack(
            [
                mo.md(
                    f"""
                    ## Validation

                    Read back **{len(conversions):,} Arrow files** with **{total_rows:,} rows**.
                    They contain **{total_observed:,} observed loci** and
                    **{total_missing:,} null loci** (`r = 0`).

                    Observed coordinate ranges (micrometers):

                    - x: **{global_min[0]:.6f} … {global_max[0]:.6f}**
                    - y: **{global_min[1]:.6f} … {global_max[1]:.6f}**
                    - z: **{global_min[2]:.6f} … {global_max[2]:.6f}**

                    `chr` and `coord` are filled for all rows. The table summarizes files
                    selected in this run; it is followed by example rows from the first output.
                    """
                ),
                mo.ui.table(validation_by_source),
                mo.ui.table(
                    pa.ipc.open_file(str(conversions[0]["path"])).read_all()
                    .slice(0, 6)
                    .to_pylist()
                ),
            ]
        )
        print(
            f"Validated {len(conversions):,} files, {total_rows:,} rows; "
            f"{total_observed:,} observed and {total_missing:,} missing loci"
        )
        print(f"Observed global minima: {global_min}")
        print(f"Observed global maxima: {global_max}")
        print("Example output:", conversions[0]["path"].name)
        print(pa.ipc.open_file(str(conversions[0]["path"])).read_all().slice(0, 6))
    else:
        validation_by_source = []
        result_summary = mo.md("No structures selected; no Arrow files were written.")
    result_summary
    return validation, validation_by_source


if __name__ == "__main__":
    app.run()
