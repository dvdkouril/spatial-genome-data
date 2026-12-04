# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["marimo", "pyarrow", "numpy", "h5py"]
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
        # Boninsegna et al. (2022): HFF genome models to Arrow

        Convert the 1,000 genome-wide structures in
        [Zenodo 6540731](https://doi.org/10.5281/zenodo.6540731), accompanying
        **“Integrative genome modeling platform reveals essentiality of rare contact
        events in 3D genome organizations”**
        ([paper DOI](https://doi.org/10.1038/s41592-022-01527-x)). Each Arrow IPC file
        will contain one HFF (human foreskin fibroblast) model for display with uchimata.

        Coordinates are copied without rescaling. Chromosomes and 0-based genomic bin
        starts come from the HSS file's own hg38 index.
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

    # Set to a small positive integer for a trial; None converts all 1,000 models.
    MAX_STRUCTURES = None

    SOURCE_NAME = "HFF_1000struct_HDSF.hss"
    SOURCE_URL = (
        "https://zenodo.org/api/records/6540731/files/"
        "HFF_1000struct_HDSF.hss/content"
    )
    SOURCE_SIZE = 360_573_524
    SOURCE_MD5 = "b7d8f759cb3dcb37fd8927984384a2e6"
    return (
        BASE_DIR,
        DATA_DIR,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_MD5,
        SOURCE_NAME,
        SOURCE_SIZE,
        SOURCE_URL,
    )


@app.cell
def _(DATA_DIR, SOURCE_SIZE, mo):
    mo.md(
        f"""
        ## Download the structure population

        Only `HFF_1000struct_HDSF.hss` is needed. It is **{SOURCE_SIZE:,} bytes
        (~344 MiB)** and is stored in `{DATA_DIR.name}/`. The Hi-C, DamID, FISH, and
        SPRITE modeling inputs are not structures and are not downloaded. A cached file
        with the published size and MD5 checksum is reused; downloads are atomic.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def file_digest(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def download_source(url, destination, expected_size, expected_md5):
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has the wrong size; delete it and rerun."
                )
            if file_digest(destination) != expected_md5:
                raise ValueError(
                    f"Cached {destination} has the wrong MD5; delete it and rerun."
                )
            return "cached"

        request = Request(
            url, headers={"User-Agent": "boninsegna-2022-arrow-converter/1.0"}
        )
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            if temporary.stat().st_size != expected_size:
                raise ValueError(f"Downloaded {destination.name} has the wrong size")
            if file_digest(temporary) != expected_md5:
                raise ValueError(f"Downloaded {destination.name} has the wrong MD5")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_source,)


@app.cell
def _(DATA_DIR, SOURCE_MD5, SOURCE_NAME, SOURCE_SIZE, SOURCE_URL, download_source):
    download_status = download_source(
        SOURCE_URL, DATA_DIR / SOURCE_NAME, SOURCE_SIZE, SOURCE_MD5
    )
    {"file": SOURCE_NAME, "bytes": SOURCE_SIZE, "status": download_status}
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read coordinates and genomic annotations

        HSS is HDF5. `/coordinates` has shape **(bead, model, xyz)** and float32 values;
        it is loaded once (about 342 MiB) so every model can be sliced without repeatedly
        reading HDF5 chunks that contain all models. Numeric `/index/chrom` values are
        mapped through `/genome/chroms`, avoiding the HSS compatibility labels that call
        sex chromosomes `chr23`/`chr24`.

        Each row is one 200,000-bp bin. `coord` is `/index/start`, not the bin midpoint.
        Autosomes have homolog/copy IDs 0 and 1; the male HFF X and Y chromosomes have one
        copy. The integer `copy` column retains that distinction when `chr` and `coord`
        are otherwise identical.
        """
    )
    return


@app.cell
def _(DATA_DIR, SOURCE_NAME, mo):
    import h5py
    import numpy as np

    source_path = DATA_DIR / SOURCE_NAME
    with h5py.File(source_path, "r") as hss:
        coordinates_dataset = hss["coordinates"]
        if coordinates_dataset.ndim != 3 or coordinates_dataset.shape[2] != 3:
            raise ValueError(f"Unexpected coordinate shape: {coordinates_dataset.shape}")
        n_beads, n_structures, _ = coordinates_dataset.shape
        if int(hss.attrs["nbead"]) != n_beads or int(hss.attrs["nstruct"]) != n_structures:
            raise ValueError("Coordinate dimensions disagree with HSS attributes")
        if coordinates_dataset.dtype != np.dtype("float32"):
            raise TypeError(f"Unexpected source coordinate type: {coordinates_dataset.dtype}")

        coordinates = coordinates_dataset[:]
        chromosome_index = hss["index/chrom"][:]
        chromosome_names = [
            value.decode("utf-8") for value in hss["genome/chroms"][:]
        ]
        bead_chromosomes = [chromosome_names[int(i)] for i in chromosome_index]
        genomic_starts = hss["index/start"][:].astype(np.int64, copy=False)
        genomic_ends = hss["index/end"][:].astype(np.int64, copy=False)
        copy_ids = hss["index/copy"][:].astype(np.int64, copy=False)
        assembly_value = hss["genome/assembly"][()]
        assembly = (
            assembly_value.decode("utf-8")
            if isinstance(assembly_value, bytes)
            else str(assembly_value)
        )

    if not np.isfinite(coordinates).all():
        raise ValueError("The source contains non-finite coordinates")
    if not (
        len(bead_chromosomes)
        == len(genomic_starts)
        == len(genomic_ends)
        == len(copy_ids)
        == n_beads
    ):
        raise ValueError("Genomic index lengths do not match the bead count")
    if (genomic_starts < 0).any() or (genomic_ends <= genomic_starts).any():
        raise ValueError("Invalid genomic interval in the HSS index")
    bin_sizes = np.unique(genomic_ends - genomic_starts)
    if not np.array_equal(bin_sizes, np.array([200_000], dtype=np.int64)):
        raise ValueError(f"Expected uniform 200-kb bins, found {bin_sizes.tolist()}")

    source_summary = {
        "models": n_structures,
        "beads_per_model": n_beads,
        "coordinate_shape": str(coordinates.shape),
        "source_coordinate_type": str(coordinates.dtype),
        "assembly": assembly,
        "bin_size_bp": int(bin_sizes[0]),
        "all_coordinates_finite": True,
    }
    first_beads = [
        {
            "bead_index": i,
            "chr": bead_chromosomes[i],
            "coord": int(genomic_starts[i]),
            "copy": int(copy_ids[i]),
            "x": float(coordinates[i, 0, 0]),
            "y": float(coordinates[i, 0, 1]),
            "z": float(coordinates[i, 0, 2]),
        }
        for i in range(5)
    ]
    mo.vstack(
        [
            mo.md(f"Source checks passed: `{source_summary}`"),
            mo.ui.table(first_beads),
        ]
    )
    return (
        assembly,
        bead_chromosomes,
        coordinates,
        copy_ids,
        genomic_starts,
        n_beads,
        n_structures,
        np,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Write one Arrow IPC file per model

        Model *m* becomes `out/HFF_HDSF_mmmm.arrow` using a zero-based, four-digit model
        ID. The required columns are `x`, `y`, `z` (float64), `chr` (string), and `coord`
        (int64). An additional int64 `copy` column distinguishes homologs. Source float32
        coordinates are represented exactly as float64, with no centering or unit change.
        Model ID, assembly, source paths, and bin semantics are stored as schema metadata.
        """
    )
    return


@app.cell
def _(assembly, bead_chromosomes, copy_ids, genomic_starts):
    import pyarrow as pa

    chromosome_array = pa.array(bead_chromosomes, type=pa.string())
    coordinate_array = pa.array(genomic_starts, type=pa.int64())
    copy_array = pa.array(copy_ids, type=pa.int64())

    def convert_model(model_id, coordinates, out_dir, np):
        xyz = coordinates[:, model_id, :].astype(np.float64)
        metadata = {
            b"paper_doi": b"10.1038/s41592-022-01527-x",
            b"dataset_doi": b"10.5281/zenodo.6540731",
            b"source_file": b"HFF_1000struct_HDSF.hss",
            b"source_coordinates": b"/coordinates[:, model_id, :]",
            b"model_id": str(model_id).encode("ascii"),
            b"model_id_semantics": b"zero-based index in the HSS model dimension",
            b"assembly": assembly.encode("utf-8"),
            b"chr_semantics": b"/index/chrom mapped through /genome/chroms",
            b"coord_semantics": b"0-based 200000-bp bin start from /index/start, in bp",
            b"copy_semantics": b"/index/copy; homolog IDs 0/1, sex chromosomes have copy 0",
            b"coordinate_units": b"unspecified in HSS; source values unchanged",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("copy", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, axis], type=pa.float64())
                for axis in range(3)
            ]
            + [chromosome_array, coordinate_array, copy_array],
            schema=schema,
        )

        name = f"HFF_HDSF_{model_id:04d}"
        destination = out_dir / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "model_id": model_id,
            "file": destination,
            "rows": table.num_rows,
            "bytes": destination.stat().st_size,
        }

    return chromosome_array, convert_model, pa


@app.cell
def _(
    DATA_DIR,
    MAX_STRUCTURES,
    OUT_DIR,
    convert_model,
    mo,
    n_structures,
    np,
    coordinates,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    model_ids = list(
        range(n_structures if MAX_STRUCTURES is None else min(MAX_STRUCTURES, n_structures))
    )
    conversions = []
    for position, current_model_id in enumerate(model_ids, start=1):
        conversions.append(convert_model(current_model_id, coordinates, OUT_DIR, np))
        if position % 100 == 0 or position == len(model_ids):
            print(f"Converted {position}/{len(model_ids)} models", flush=True)

    if not model_ids:
        raise ValueError("The source contains no models")
    mo.md(
        f"Converted **{len(conversions):,}** of **{n_structures:,}** models "
        f"(MAX_STRUCTURES={MAX_STRUCTURES!r}); outputs are in `{OUT_DIR.name}/`."
    )
    return conversions, model_ids


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow results

        Read each selected output back, check the schema and model metadata, compare every
        value with the source arrays, and calculate coordinate ranges. Validation covers
        only the models selected by `MAX_STRUCTURES`; older, unselected files in `out/`
        are not treated as part of this run.
        """
    )
    return


@app.cell
def _(
    bead_chromosomes,
    conversions,
    coordinates,
    copy_ids,
    genomic_starts,
    model_ids,
    n_beads,
    np,
    pa,
):
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
        "copy": pa.int64(),
    }
    global_ranges = {axis: [np.inf, -np.inf] for axis in "xyz"}
    validation = []

    for selected_model_id, record in zip(model_ids, conversions, strict=True):
        path = record["file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        if table.num_rows != n_beads:
            raise ValueError(f"{path.name}: expected {n_beads} rows, got {table.num_rows}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: wrong type for {column}")
        if table.schema.metadata[b"model_id"] != str(selected_model_id).encode("ascii"):
            raise ValueError(f"{path.name}: model ID metadata mismatch")
        if table["chr"].to_pylist() != bead_chromosomes:
            raise ValueError(f"{path.name}: chromosome labels differ from source")
        if not np.array_equal(
            table["coord"].to_numpy(zero_copy_only=False), genomic_starts
        ) or not np.array_equal(
            table["copy"].to_numpy(zero_copy_only=False), copy_ids
        ):
            raise ValueError(f"{path.name}: genomic index differs from source")

        ranges = {}
        for axis_index, axis in enumerate("xyz"):
            values = table[axis].to_numpy(zero_copy_only=False)
            expected = coordinates[:, selected_model_id, axis_index].astype(np.float64)
            if not np.array_equal(values, expected):
                raise ValueError(f"{path.name}: {axis} coordinates differ from source")
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {axis} coordinates")
            minimum, maximum = float(values.min()), float(values.max())
            ranges[f"{axis}_range"] = (minimum, maximum)
            global_ranges[axis][0] = min(global_ranges[axis][0], minimum)
            global_ranges[axis][1] = max(global_ranges[axis][1], maximum)
        validation.append({"file": path.name, "rows": table.num_rows, **ranges})

    validation_summary = {
        "files": len(validation),
        "rows_per_file": n_beads,
        "total_rows": sum(item["rows"] for item in validation),
        "total_bytes": sum(record["bytes"] for record in conversions),
        "x_range": tuple(global_ranges["x"]),
        "y_range": tuple(global_ranges["y"]),
        "z_range": tuple(global_ranges["z"]),
    }
    return validation, validation_summary


@app.cell
def _(mo, validation, validation_summary):
    range_text = "; ".join(
        f"{axis} [{validation_summary[f'{axis}_range'][0]:.2f}, "
        f"{validation_summary[f'{axis}_range'][1]:.2f}]"
        for axis in "xyz"
    )
    mo.vstack(
        [
            mo.md(
                f"""
                Validated **{validation_summary['files']:,}** files with
                **{validation_summary['rows_per_file']:,}** rows each
                (**{validation_summary['total_rows']:,}** rows total). Output coordinate
                ranges: {range_text}. Both `chr` and `coord` are populated, and every
                value matches the HSS source. The first files are shown below.
                """
            ),
            mo.ui.table(validation[:5]),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
