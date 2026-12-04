# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import os
    from zipfile import ZipFile


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md("""
    # SuperRec in silico structures to Arrow

    Convert the structures from the [SuperRec sample-data page](http://www.cs.cityu.edu.hk/~shuaicli/SuperRec/)
    for Zhang et al., **“Large-scale 3D chromatin reconstruction from
    chromosomal contacts”** (*BMC Genomics*, 2019,
    [10.1186/s12864-019-5470-2](https://doi.org/10.1186/s12864-019-5470-2)).

    `insilico.zip` holds 13 simulated chromosome configurations, one regular
    helix reference, and three SuperRec helix reconstructions. Each coordinate
    member becomes one Apache Arrow IPC file for uchimata. These are synthetic
    polymers, not models tied to an organism's reference genome.
    """)


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Set this to a small positive integer for a trial run; None converts all 17.
    MAX_STRUCTURES = None

    SOURCE_URL = "https://www.cs.cityu.edu.hk/~shuaicli/SuperRec/insilico.zip"
    EXPECTED_BYTES = 7_833_739
    EXPECTED_SHA256 = "2279a9c55b28f07ebc30f69c5a8565ccf96a5037ced150e59ed4ced705f76972"
    return (
        DATA_DIR,
        EXPECTED_BYTES,
        EXPECTED_SHA256,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_URL,
    )


@app.cell
def _(mo):
    mo.md("""
    ## Download the structure archive

    Only the 7,833,739-byte `insilico.zip` archive is needed. It is cached in
    `data/`; an existing file is reused after its size and SHA-256 are checked.
    Partial downloads use a temporary file. `hic.zip` is not downloaded because
    it contains sparse mESC contact inputs, not coordinate structures.
    """)


@app.cell
def _(DATA_DIR, EXPECTED_BYTES, EXPECTED_SHA256, SOURCE_URL):
    import hashlib
    import shutil
    from urllib.request import Request, urlopen

    def file_sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def verify_archive(path):
        actual_bytes = path.stat().st_size
        actual_sha256 = file_sha256(path)
        if actual_bytes != EXPECTED_BYTES or actual_sha256 != EXPECTED_SHA256:
            raise ValueError(
                f"Unexpected source archive {path}: {actual_bytes:,} bytes, "
                f"SHA-256 {actual_sha256}. Delete it and rerun this cell."
            )
        return actual_bytes

    def download_file(url, destination):
        if destination.exists():
            status = "cached"
        else:
            request = Request(
                url, headers={"User-Agent": "zhang-2019-arrow-converter/1.0"}
            )
            temporary = destination.with_suffix(destination.suffix + ".part")
            try:
                with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                    shutil.copyfileobj(response, output, length=1024 * 1024)
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
            status = "downloaded"
        actual_bytes = verify_archive(destination)
        print(f"{status}: {destination} ({actual_bytes:,} bytes)")
        return {"file": destination.name, "bytes": actual_bytes, "status": status}

    download_status = download_file(SOURCE_URL, DATA_DIR / "insilico.zip")
    download_status


@app.cell
def _(mo):
    mo.md("""
    ## Find the coordinate members

    The archive notes identify `.bin` and `.list` files as contact inputs. The
    coordinate structures are the 13 `*.true.txt` files, the 100-row
    `regularstructre.txt` helix, and the three `*.superRec` reconstructions at
    25%, 70%, and 90% signal coverage. Discovery is explicit so those inputs
    cannot be mistaken for coordinates.

    Four filenames give nominal rather than actual counts: `1000`, `3000`,
    `5000`, and `15000` contain 992, 2,992, 4,992, and 14,992 coordinate rows.
    The corresponding contact inputs also stop at those reduced locus counts.
    No padding or truncation is applied.
    """)


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, mo):
    import re

    def describe_member(member_name):
        chromosome = re.fullmatch(
            r"insilico/chromosomes/([0-9]+)\.true\.txt", member_name
        )
        if chromosome:
            nominal_loci = int(chromosome.group(1))
            return {
                "member": member_name,
                "output": f"chromosome_{nominal_loci}.arrow",
                "kind": "simulated chromosome configuration",
                "nominal_loci": nominal_loci,
                "sort_key": (0, nominal_loci),
            }
        if member_name == "insilico/Helix/regularstructre.txt":
            return {
                "member": member_name,
                "output": "helix_reference.arrow",
                "kind": "regular helix reference",
                "nominal_loci": 100,
                "sort_key": (1, 0),
            }
        reconstruction = re.fullmatch(
            r"insilico/Helix/output/regular([0-9]+)\.list_a_100\.superRec",
            member_name,
        )
        if reconstruction:
            coverage = int(reconstruction.group(1))
            return {
                "member": member_name,
                "output": f"helix_reconstructed_{coverage}.arrow",
                "kind": f"SuperRec helix reconstruction, {coverage}% coverage",
                "nominal_loci": 100,
                "sort_key": (2, coverage),
            }
        return None

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES <= 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    with ZipFile(DATA_DIR / "insilico.zip") as _archive:
        archive_notes = _archive.read("insilico/readme.txt").decode("utf-8")
        structure_records = sorted(
            (
                _record
                for info in _archive.infolist()
                if not info.is_dir()
                if (_record := describe_member(info.filename)) is not None
            ),
            key=lambda record: record["sort_key"],
        )

    if len(structure_records) != 17:
        raise ValueError(f"Expected 17 coordinate members, found {len(structure_records)}")
    output_names = [_record["output"] for _record in structure_records]
    if len(output_names) != len(set(output_names)):
        raise ValueError("Arrow output names are not unique")

    selected_records = (
        structure_records
        if MAX_STRUCTURES is None
        else structure_records[:MAX_STRUCTURES]
    )
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(structure_records)}** structures; selected "
                f"**{len(selected_records)}** (MAX_STRUCTURES={MAX_STRUCTURES!r})."
            ),
            mo.md(f"Archive `readme.txt`:\n\n```text\n{archive_notes}\n```"),
            mo.ui.table(
                [
                    {
                        key: value
                        for key, value in _record.items()
                        if key != "sort_key"
                    }
                    for _record in selected_records
                ]
            ),
        ]
    )
    return (selected_records,)


@app.cell
def _(mo):
    mo.md("""
    ## Convert coordinates without rescaling

    Each source row has exactly three finite numeric values, interpreted as
    `x`, `y`, and `z`. Source row order is retained. Values are parsed directly
    to `float64`, with no alignment, normalization, or change of units (the
    deposit does not declare coordinate units).

    The output schema is exactly `x`, `y`, `z` (`float64`). `chr` and `coord`
    are deliberately omitted: neither the archive nor paper gives chromosome
    labels for the rows, an assembly, a first-bead base-pair position, or a
    bead-to-bp conversion. Provenance and the source's ordinal-locus ordering
    are recorded in Arrow schema metadata instead of fabricating genomic
    positions. Writes use `pyarrow.ipc.new_file` and are atomic.
    """)


@app.cell
def _(DATA_DIR, OUT_DIR, selected_records):
    import numpy as np
    import pyarrow as pa

    def convert_member(archive, record):
        with archive.open(record["member"]) as source:
            xyz = np.loadtxt(source, dtype=np.float64, ndmin=2)
        if xyz.shape[0] == 0 or xyz.shape[1] != 3:
            raise ValueError(
                f"Expected a nonempty three-column coordinate file: {record['member']}; "
                f"got shape {xyz.shape}"
            )
        if not np.isfinite(xyz).all():
            raise ValueError(f"Non-finite coordinate in {record['member']}")

        metadata = {
            "paper_doi": "10.1186/s12864-019-5470-2",
            "dataset_url": "http://www.cs.cityu.edu.hk/~shuaicli/SuperRec/",
            "source_archive": "insilico.zip",
            "source_member": record["member"],
            "structure_kind": record["kind"],
            "nominal_locus_count": str(record["nominal_loci"]),
            "coordinate_units": "not specified in source deposit",
            "locus_order": "source row order; zero-based ordinal identity, not a genomic position",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )
        table = pa.Table.from_arrays(
            [pa.array(xyz[:, _axis], type=pa.float64()) for _axis in range(3)],
            schema=schema,
        )

        destination = OUT_DIR / record["output"]
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Wrote {destination.name}: {table.num_rows:,} rows")
        return {
            "output": destination.name,
            "arrow_file": destination,
            "source_member": record["member"],
            "rows": table.num_rows,
        }

    conversions = []
    with ZipFile(DATA_DIR / "insilico.zip") as _archive:
        for _record in selected_records:
            conversions.append(convert_member(_archive, _record))
    return conversions, np, pa


@app.cell
def _(mo):
    mo.md("""
    ## Validate the Arrow files

    Reopen every IPC result, verify its schema and source metadata, compare
    the row count with conversion, check that all coordinates are finite, and
    calculate per-axis ranges. The table also makes the nominal/actual row-count
    differences visible in the resulting files.
    """)


@app.cell
def _(conversions, np, pa):
    validation = []
    for _record in conversions:
        path = _record["arrow_file"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()

        if table.column_names != ["x", "y", "z"]:
            raise TypeError(f"{path.name}: unexpected columns {table.column_names}")
        if any(table.schema.field(axis).type != pa.float64() for axis in ("x", "y", "z")):
            raise TypeError(f"{path.name}: all coordinates must be float64")
        if table.num_rows != _record["rows"]:
            raise ValueError(f"{path.name}: row count changed during IPC writing")
        if table.schema.metadata[b"source_member"].decode() != _record["source_member"]:
            raise ValueError(f"{path.name}: source metadata does not match")

        summary = {
            "file": path.name,
            "rows": table.num_rows,
            "columns": ", ".join(table.column_names),
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {axis} coordinate")
            summary[f"{axis}_range"] = (float(values.min()), float(values.max()))
        validation.append(summary)

    total_rows = sum(row["rows"] for row in validation)
    print(f"Validated {len(validation)} Arrow files; {total_rows:,} coordinate rows total")
    return total_rows, validation


@app.cell
def _(mo, total_rows, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow structures containing "
                f"**{total_rows:,}** coordinate rows in total."
            ),
            mo.ui.table(validation),
        ]
    )


if __name__ == "__main__":
    app.run()
