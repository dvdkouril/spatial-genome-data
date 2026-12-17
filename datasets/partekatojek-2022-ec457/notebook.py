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
        # iPALM chromatin-loop models → Arrow

        Convert the PDB models accompanying Parteka-Tojek et al. (2022),
        **“Super-resolution visualization of chromatin loop folding in human
        lymphoblastoid cells using interferometric photoactivated localization
        microscopy”** ([DOI: 10.1038/s41598-022-12568-9](https://doi.org/10.1038/s41598-022-12568-9)).

        Each Arrow IPC file contains one PDB trace: 13 final 3,331-bead models and
        three processing examples for image21. Coordinates are copied unchanged.
        All traces image the same GM12878 target region on chr14, but no bead-level
        genomic positions are supplied.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path
    from urllib.request import Request, urlopen
    from zipfile import ZipFile, is_zipfile

    import numpy as np
    import pyarrow as pa

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # None converts all 16 PDB traces. Set to a small integer for a trial run.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    return (
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        Path,
        Request,
        ZipFile,
        is_zipfile,
        np,
        pa,
        urlopen,
    )


@app.cell
def _(DATA_DIR, MAX_DOWNLOAD_BYTES, mo):
    ARCHIVE_NAME = "41598_2022_12568_MOESM2_ESM.zip"
    ARCHIVE_PATH = DATA_DIR / ARCHIVE_NAME
    EXPECTED_ARCHIVE_BYTES = 15_759_975
    DOWNLOAD_URLS = (
        # The dataset link supplied for this extraction.
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC9122977/bin/41598_2022_12568_MOESM2_ESM.zip",
        # The publisher's copy of the same supplementary archive. This also works
        # when PMC answers an automated request with a CAPTCHA HTML page.
        "https://static-content.springer.com/esm/art%3A10.1038%2Fs41598-022-12568-9/MediaObjects/41598_2022_12568_MOESM2_ESM.zip",
    )
    if EXPECTED_ARCHIVE_BYTES > MAX_DOWNLOAD_BYTES:
        raise ValueError("The expected archive exceeds the 5 GiB download limit")

    mo.md(
        f"""
        ## Download the supplementary archive

        Download `{ARCHIVE_NAME}` (**{EXPECTED_ARCHIVE_BYTES / 1024**2:.1f} MiB**)
        into `{DATA_DIR.name}/`, reusing a valid existing archive. The supplied PMC
        URL is tried first, followed by Nature's static-content mirror. Downloads
        are atomic, ZIP-validated, and capped at 5 GiB. No other supplement is needed.
        """
    )
    return ARCHIVE_NAME, ARCHIVE_PATH, DOWNLOAD_URLS, EXPECTED_ARCHIVE_BYTES


@app.cell
def _(
    ARCHIVE_PATH,
    DOWNLOAD_URLS,
    EXPECTED_ARCHIVE_BYTES,
    MAX_DOWNLOAD_BYTES,
    Request,
    is_zipfile,
    urlopen,
):
    def download_archive():
        if ARCHIVE_PATH.exists():
            if (
                ARCHIVE_PATH.stat().st_size == EXPECTED_ARCHIVE_BYTES
                and is_zipfile(ARCHIVE_PATH)
            ):
                print(f"Using cached {ARCHIVE_PATH.name} ({EXPECTED_ARCHIVE_BYTES:,} bytes)")
                return ARCHIVE_PATH
            print(f"Replacing invalid or incomplete cached file: {ARCHIVE_PATH.name}")
            ARCHIVE_PATH.unlink()

        temporary = ARCHIVE_PATH.with_suffix(".zip.part")
        errors = []
        for url in DOWNLOAD_URLS:
            try:
                request = Request(
                    url,
                    headers={
                        "User-Agent": "partekatojek-2022-arrow-converter/1.0",
                        "Accept": "application/zip, application/octet-stream, */*",
                    },
                )
                with urlopen(request, timeout=120) as response:
                    content_length = response.headers.get("Content-Length")
                    if content_length and int(content_length) > MAX_DOWNLOAD_BYTES:
                        raise ValueError("remote file exceeds the 5 GiB limit")
                    with temporary.open("wb") as output:
                        downloaded = 0
                        while chunk := response.read(1024**2):
                            downloaded += len(chunk)
                            if downloaded > MAX_DOWNLOAD_BYTES:
                                raise ValueError("download exceeded the 5 GiB limit")
                            output.write(chunk)

                if not is_zipfile(temporary):
                    raise ValueError("response is not a ZIP archive (possibly a CAPTCHA page)")
                actual_size = temporary.stat().st_size
                if actual_size != EXPECTED_ARCHIVE_BYTES:
                    raise ValueError(
                        f"unexpected archive size: {actual_size:,}; "
                        f"expected {EXPECTED_ARCHIVE_BYTES:,} bytes"
                    )
                temporary.replace(ARCHIVE_PATH)
                print(f"Downloaded {ARCHIVE_PATH.name} from {url}")
                return ARCHIVE_PATH
            except Exception as error:
                errors.append(f"{url}: {error}")
                print(f"Source failed ({error}); trying the next source")
            finally:
                temporary.unlink(missing_ok=True)

        raise RuntimeError("Could not download the supplement:\n" + "\n".join(errors))

    archive_path = download_archive()
    return archive_path, download_archive


@app.cell
def _(Path, ZipFile, archive_path):
    import re

    def pdb_sort_key(member_name):
        # Final models first, in numeric image order, followed by image21 examples.
        is_example = "/data/example_image21/" in member_name
        match = re.search(r"image(\d+)", Path(member_name).name)
        image_number = int(match.group(1)) if match else -1
        return (is_example, image_number, member_name)

    with ZipFile(archive_path) as _archive:
        archive_files = [info for info in _archive.infolist() if not info.is_dir()]
        pdb_members = sorted(
            [
                info.filename
                for info in archive_files
                if info.filename.lower().endswith(".pdb")
            ],
            key=pdb_sort_key,
        )
        uncompressed_bytes = sum(info.file_size for info in archive_files)

    if len(pdb_members) != 16:
        raise ValueError(f"Expected 16 PDB structures, found {len(pdb_members)}")
    print(
        f"Archive: {len(archive_files)} files, {uncompressed_bytes:,} bytes uncompressed; "
        f"found {len(pdb_members)} PDB traces"
    )
    return pdb_members,


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read bead coordinates and write Arrow IPC

        The files use synthetic PDB `ATOM` records: fixed-width columns 31–38,
        39–46, and 47–54 contain X, Y, and Z. `CONECT` records merely describe the
        displayed connectivity and are not needed in the Arrow outputs. PDBs are
        read directly from the ZIP without extracting the other supplement files.

        Each output has `x`, `y`, `z` (float64) and `chr` (string). The paper maps
        every image to the same hg19 **chr14:23.016–23.049 Mb** target, so `chr` is
        `chr14` throughout. `coord` is deliberately absent: atom/residue numbers are
        TSP/geometric trace order or spline sample order, not genomic base pairs.

        Included source code says X/Y are converted from pixels using **133 nm per
        pixel**, while Z is already in **nm**. Thus the numeric PDB coordinates are
        nanometres despite the PDB format's usual ångström convention. No scaling is
        applied here. Provenance, target, and units are also stored as schema metadata.
        """
    )
    return


@app.cell
def _(ARCHIVE_NAME, OUT_DIR, np, pa):
    def read_pdb_coordinates(archive, member_name):
        coordinates = []
        text = archive.read(member_name).decode("ascii")
        for line_number, line in enumerate(text.splitlines(), start=1):
            if line.startswith("MODEL"):
                raise ValueError(f"Unexpected multi-model PDB: {member_name}")
            if not line.startswith(("ATOM  ", "HETATM")):
                continue
            try:
                xyz = (
                    float(line[30:38]),
                    float(line[38:46]),
                    float(line[46:54]),
                )
            except ValueError as error:
                raise ValueError(
                    f"Cannot parse coordinates in {member_name}, line {line_number}"
                ) from error
            if not np.isfinite(xyz).all():
                raise ValueError(
                    f"Non-finite coordinates in {member_name}, line {line_number}"
                )
            coordinates.append(xyz)

        if not coordinates:
            raise ValueError(f"No ATOM/HETATM coordinates in {member_name}")
        return np.asarray(coordinates, dtype=np.float64)

    def convert_pdb(archive, member_name):
        coordinates = read_pdb_coordinates(archive, member_name)
        name = member_name.rsplit("/", 1)[-1][:-4]
        metadata = {
            b"paper_doi": b"10.1038/s41598-022-12568-9",
            b"source_archive": ARCHIVE_NAME.encode(),
            b"source_member": member_name.encode(),
            b"coordinate_units": (
                b"nanometres; x/y pixels scaled by 133 nm and z supplied in nm; "
                b"published numeric values unchanged"
            ),
            b"genomic_target": (
                b"chr14:23016000-23049000 (hg19); applies to the whole trace"
            ),
            b"genomic_mapping": (
                b"chr is constant chr14; coord omitted because per-bead genomic "
                b"starts and trace orientation are not supplied"
            ),
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [pa.array(coordinates[:, axis], type=pa.float64()) for axis in range(3)]
            + [pa.array(["chr14"] * len(coordinates), type=pa.string())],
            schema=schema,
        )

        destination = OUT_DIR / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "name": name,
            "source_member": member_name,
            "rows": table.num_rows,
            "output": destination,
        }

    return convert_pdb, read_pdb_coordinates


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, ZipFile, archive_path, convert_pdb, pdb_members):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_members = (
        pdb_members if MAX_STRUCTURES is None else pdb_members[:MAX_STRUCTURES]
    )
    output_names = [member.rsplit("/", 1)[-1][:-4] for member in selected_members]
    if len(output_names) != len(set(output_names)):
        raise ValueError("PDB names collide; choose unique Arrow output names")

    with ZipFile(archive_path) as _archive:
        conversions = [
            convert_pdb(_archive, member_name) for member_name in selected_members
        ]
    print(f"Converted {len(conversions)} of {len(pdb_members)} structures into {OUT_DIR}")
    return conversions, selected_members


@app.cell
def _(MAX_STRUCTURES, conversions, mo, pdb_members):
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(pdb_members)}** structures; converted "
                f"**{len(conversions)}** (`MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
            ),
            mo.ui.table(
                [
                    {
                        "file": record["output"].name,
                        "rows": record["rows"],
                        "source": record["source_member"],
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
        r"""
        ## Validate the results

        Read each IPC file back, check column names and types, compare its row count
        with the PDB, require finite coordinates and `chr14`, then summarize the
        coordinate ranges. The three `image21_group_peaks*` examples are processing
        stages of one image, not three additional independent cells.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    validation = []
    for record in conversions:
        path = record["output"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()

        if table.column_names != ["x", "y", "z", "chr"]:
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        for column in ("x", "y", "z"):
            if table.schema.field(column).type != pa.float64():
                raise TypeError(f"{path.name}: {column} is not float64")
        if table.schema.field("chr").type != pa.string():
            raise TypeError(f"{path.name}: chr is not string")
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count changed during IPC writing")
        if set(table["chr"].to_pylist()) != {"chr14"}:
            raise ValueError(f"{path.name}: unexpected chromosome values")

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
                "x_min": ranges["x"][0],
                "x_max": ranges["x"][1],
                "y_min": ranges["y"][0],
                "y_max": ranges["y"][1],
                "z_min": ranges["z"][0],
                "z_max": ranges["z"][1],
            }
        )

    print(f"Validated {len(validation)} Arrow files")
    return (validation,)


@app.cell
def _(mo, validation):
    mo.ui.table(validation)
    return


if __name__ == "__main__":
    app.run()
