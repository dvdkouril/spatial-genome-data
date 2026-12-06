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
        # Stevens et al. (2017): single-cell genome structures to Arrow

        Download the eight whole-genome PDB deposits from
        [GEO GSE80280](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE80280)
        and convert them for uchimata. They accompany **“3D structures of individual
        mammalian genomes studied by single-cell Hi-C”**
        ([DOI: 10.1038/nature21429](https://doi.org/10.1038/nature21429)).

        The samples are haploid mouse embryonic stem cells (strain 129/Ola), modelled
        from single-cell Hi-C at 100 kb resolution on mm10. Each cell's PDB contains
        ten `MODEL` records. This notebook writes **one Arrow IPC file per cell/model
        structure**, rather than merging those ten coordinate sets.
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

    # Use a small positive integer for a trial, or None for all 80 cell/model structures.
    MAX_STRUCTURES = None
    return DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(MAX_STRUCTURES, mo):
    mo.md(
        f"""
        ## Download the compact PDB sources

        The eight gzipped PDB files total about 36.3 MiB. Existing files with the
        expected byte counts are reused; interrupted downloads use a `.part` suffix.
        The roughly 2.6 GB HDF5 file per cell and the 21.1 GB series tar archive are
        not needed because the PDBs contain the same bead coordinates and genomic starts.

        `MAX_STRUCTURES` is currently **{MAX_STRUCTURES}**. It limits conversion, not
        this small, fixed set of source downloads.
        """
    )
    return


@app.cell
def _():
    SAMPLE_SIZES = [
        (1, 2219497, 4_699_092),
        (2, 2219498, 4_728_050),
        (3, 2219499, 4_837_155),
        (4, 2219500, 4_724_438),
        (5, 2219501, 4_740_302),
        (6, 2219502, 4_736_846),
        (7, 2219503, 4_788_485),
        (8, 2219504, 4_769_789),
    ]
    SOURCES = []
    for cell, gsm_number, expected_bytes in SAMPLE_SIZES:
        accession = f"GSM{gsm_number}"
        filename = f"{accession}_Cell_{cell}_genome_structure_model.pdb.gz"
        SOURCES.append(
            {
                "cell": cell,
                "accession": accession,
                "filename": filename,
                "expected_bytes": expected_bytes,
                "url": (
                    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2219nnn/"
                    f"{accession}/suppl/{filename}"
                ),
            }
        )
    return (SOURCES,)


@app.cell
def _():
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def download_file(source, destination):
        """Download atomically, with retries, or validate and reuse a cached file."""
        expected_bytes = source["expected_bytes"]
        if destination.exists():
            actual_bytes = destination.stat().st_size
            if actual_bytes != expected_bytes:
                raise ValueError(
                    f"Cached {destination} has {actual_bytes:,} bytes; expected "
                    f"{expected_bytes:,}. Delete the incomplete file and rerun."
                )
            return "cached"

        temporary = destination.with_suffix(destination.suffix + ".part")
        for attempt in range(3):
            try:
                request = Request(
                    source["url"],
                    headers={"User-Agent": "stevens-2017-arrow-converter/1.0"},
                )
                with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                    shutil.copyfileobj(response, output)
                actual_bytes = temporary.stat().st_size
                if actual_bytes != expected_bytes:
                    raise OSError(
                        f"Downloaded {destination.name} has {actual_bytes:,} bytes; "
                        f"expected {expected_bytes:,}."
                    )
                os.replace(temporary, destination)
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                time.sleep(2**attempt)

    return (download_file,)


@app.cell
def _(DATA_DIR, SOURCES, download_file):
    download_status = []
    for source in SOURCES:
        status = download_file(source, DATA_DIR / source["filename"])
        download_status.append(
            {
                "sample": source["accession"],
                "cell": source["cell"],
                "bytes": source["expected_bytes"],
                "status": status,
            }
        )
        print(f"{source['accession']} cell {source['cell']}: {status}")
    print(f"Source files ready: {sum(row['bytes'] for row in download_status):,} bytes")
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse the extended PDB records

        PDB coordinates are read by **fixed columns**, so serial numbers such as
        `HETATM10000` remain valid. The mapping is:

        - columns 31–38, 39–46, and 47–54 → `x`, `y`, `z` (float64), unchanged;
        - chain `a`…`s` → `chr1`…`chr19`, and chain `t` → `chrX`;
        - the extended base-pair field in columns 81–90 → `coord` (int64).

        Both `N` (restrained) and `C` (unrestrained backbone) particles are retained.
        `coord` comes directly from the deposit, not from rounded residue numbers or
        an assumed zero origin. Cell and model identifiers are kept in output filenames
        and Arrow schema metadata. Coordinate units are not stated by GEO, so none are
        inferred here.
        """
    )
    return


@app.cell
def _():
    import gzip
    import math

    import numpy as np
    import pyarrow as pa

    CHAIN_TO_CHROMOSOME = dict(
        zip("abcdefghijklmnopqrst", [f"chr{i}" for i in range(1, 20)] + ["chrX"])
    )
    SCHEMA_FIELDS = [
        pa.field("x", pa.float64(), nullable=False),
        pa.field("y", pa.float64(), nullable=False),
        pa.field("z", pa.float64(), nullable=False),
        pa.field("chr", pa.string(), nullable=False),
        pa.field("coord", pa.int64(), nullable=False),
    ]

    def parse_particle(line, filename, line_number):
        line = line.rstrip("\r\n")
        if len(line) < 90:
            raise ValueError(f"Short HETATM record at {filename}:{line_number}")
        chain = line[21]
        if chain not in CHAIN_TO_CHROMOSOME:
            raise ValueError(f"Unknown chain {chain!r} at {filename}:{line_number}")
        atom_type = line[76:78].strip()
        if atom_type not in {"N", "C"}:
            raise ValueError(f"Unknown particle type {atom_type!r} at {filename}:{line_number}")
        try:
            xyz = (float(line[30:38]), float(line[38:46]), float(line[46:54]))
            coord = int(line[80:90])
        except ValueError as error:
            raise ValueError(f"Bad PDB field at {filename}:{line_number}: {line!r}") from error
        if not all(math.isfinite(value) for value in xyz):
            raise ValueError(f"Non-finite coordinate at {filename}:{line_number}")
        return *xyz, CHAIN_TO_CHROMOSOME[chain], coord

    def make_table(sample, model, particles):
        # Five independent lists avoid coercing genomic integers through float arrays.
        x, y, z, chromosomes, coords = particles
        schema = pa.schema(
            SCHEMA_FIELDS,
            metadata={
                b"geo_sample": sample["accession"].encode(),
                b"cell": str(sample["cell"]).encode(),
                b"model": str(model).encode(),
                b"structure_id": f"{sample['accession']}_cell_{sample['cell']}_model_{model:02d}".encode(),
                b"source_pdb": sample["filename"].encode(),
                b"genome_assembly": b"mm10",
                b"bin_size_bp": b"100000",
                b"coordinate_units": b"unspecified; copied unchanged from PDB",
                b"particles": b"N (restrained) and C (unrestrained backbone)",
            },
        )
        return pa.Table.from_arrays(
            [
                pa.array(x, type=pa.float64()),
                pa.array(y, type=pa.float64()),
                pa.array(z, type=pa.float64()),
                pa.array(chromosomes, type=pa.string()),
                pa.array(coords, type=pa.int64()),
            ],
            schema=schema,
        )

    def iter_models(path, sample):
        """Stream one PDB and yield a separate Arrow table at every ENDMDL."""
        particles = None
        current_model = None
        seen_models = set()
        with gzip.open(path, mode="rt", encoding="ascii", newline="") as handle:
            for line_number, line in enumerate(handle, start=1):
                record = line[:6]
                if record == "MODEL ":
                    if current_model is not None:
                        raise ValueError(f"Nested MODEL at {path}:{line_number}")
                    current_model = int(line.split()[1])
                    if current_model in seen_models:
                        raise ValueError(f"Duplicate model {current_model} in {path}")
                    seen_models.add(current_model)
                    particles = ([], [], [], [], [])
                elif record == "HETATM":
                    if current_model is None:
                        raise ValueError(f"HETATM outside MODEL at {path}:{line_number}")
                    values = parse_particle(line, path, line_number)
                    for column, value in zip(particles, values):
                        column.append(value)
                elif record == "ENDMDL":
                    if current_model is None or particles is None:
                        raise ValueError(f"ENDMDL without MODEL at {path}:{line_number}")
                    if not particles[0]:
                        raise ValueError(f"Empty model {current_model} in {path}")
                    yield current_model, make_table(sample, current_model, particles)
                    current_model = None
                    particles = None
        if current_model is not None:
            raise ValueError(f"Unterminated model {current_model} in {path}")

    return iter_models, np, pa


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, OUT_DIR, SOURCES, iter_models, pa):
    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    output_records = []
    for sample in SOURCES:
        if MAX_STRUCTURES is not None and len(output_records) >= MAX_STRUCTURES:
            break
        model_numbers = []
        row_counts = []
        source_path = DATA_DIR / sample["filename"]
        for model, table in iter_models(source_path, sample):
            if MAX_STRUCTURES is not None and len(output_records) >= MAX_STRUCTURES:
                break
            structure_id = f"{sample['accession']}_cell_{sample['cell']}_model_{model:02d}"
            output_path = OUT_DIR / f"{structure_id}.arrow"
            temporary_path = output_path.with_suffix(".arrow.part")
            try:
                with pa.OSFile(str(temporary_path), "wb") as sink:
                    with pa.ipc.new_file(sink, table.schema) as writer:
                        writer.write_table(table)
                temporary_path.replace(output_path)
            finally:
                temporary_path.unlink(missing_ok=True)
            output_records.append(
                {
                    "structure_id": structure_id,
                    "path": output_path,
                    "cell": sample["cell"],
                    "model": model,
                    "rows": table.num_rows,
                }
            )
            model_numbers.append(model)
            row_counts.append(table.num_rows)
        print(
            f"{sample['accession']} cell {sample['cell']}: models {model_numbers}; "
            f"rows per model {sorted(set(row_counts))}"
        )

    if MAX_STRUCTURES is None and len(output_records) != 80:
        raise ValueError(f"Expected 80 cell/model structures, converted {len(output_records)}")
    print(f"Wrote {len(output_records)} Arrow IPC files to {OUT_DIR}")
    return (output_records,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow files

        Each file is reopened with the Arrow IPC file reader. The checks cover the
        five-column schema and physical types, finite coordinates, populated chromosome
        and genomic-position columns, and coordinate ranges. The first structure's first
        five rows are shown below to make the chain and base-pair mapping inspectable.
        """
    )
    return


@app.cell
def _(mo, np, output_records, pa):
    import pyarrow.compute as pc

    expected_names = ["x", "y", "z", "chr", "coord"]
    expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
    row_summaries = []
    first_rows = None
    for index, record in enumerate(output_records):
        with pa.memory_map(str(record["path"]), "r") as _source:
            with pa.ipc.open_file(_source) as reader:
                _table = reader.read_all()
        if _table.column_names != expected_names or _table.schema.types != expected_types:
            raise ValueError(f"Unexpected schema in {record['path']}: {_table.schema}")
        if _table.num_rows != record["rows"] or _table.num_rows == 0:
            raise ValueError(f"Row-count mismatch in {record['path']}")
        if any(_table[name].null_count for name in expected_names):
            raise ValueError(f"Unexpected null in {record['path']}")

        summary = {
            "structure": record["structure_id"],
            "rows": _table.num_rows,
            "chromosomes": len(pc.unique(_table["chr"])),
            "coord_min": pc.min(_table["coord"]).as_py(),
            "coord_max": pc.max(_table["coord"]).as_py(),
        }
        for axis in ("x", "y", "z"):
            values = _table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} in {record['path']}")
            summary[f"{axis}_min"] = float(values.min())
            summary[f"{axis}_max"] = float(values.max())
        row_summaries.append(summary)
        if index == 0:
            first_rows = _table.slice(0, 5).to_pylist()

    run_summary = {
        "structures": len(row_summaries),
        "rows_per_structure": sorted({row["rows"] for row in row_summaries}),
        "chromosomes_per_structure": sorted({row["chromosomes"] for row in row_summaries}),
    }
    for axis in ("x", "y", "z"):
        run_summary[f"{axis}_range"] = [
            min(row[f"{axis}_min"] for row in row_summaries),
            max(row[f"{axis}_max"] for row in row_summaries),
        ]
    print(f"Validated run summary: {run_summary}")
    print(f"First five rows: {first_rows}")

    mo.vstack(
        [
            mo.md(f"### Run summary\n\n`{run_summary}`"),
            mo.ui.table(row_summaries),
            mo.md("### First five particles"),
            mo.ui.table(first_rows),
        ]
    )
    return first_rows, row_summaries, run_summary


if __name__ == "__main__":
    app.run()
