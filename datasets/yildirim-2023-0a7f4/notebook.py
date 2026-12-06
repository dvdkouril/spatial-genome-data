# /// script
# requires-python = ">=3.12,<3.14"  # h5py wheels are available for these versions.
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
        """
        # Yildirim et al. (2023): GM12878 genome population to Arrow

        This notebook converts the structures in [Zenodo record 7352276](https://doi.org/10.5281/zenodo.7352276),
        accompanying **“Evaluating the role of the nuclear microenvironment in gene
        function by population-based modeling”** ([paper DOI](https://doi.org/10.1038/s41594-023-01036-1)).
        The deposit contains 10,000 full diploid human GM12878 genome models generated
        with Integrated Genome Modeling (IGM), at 200-kb resolution on hg38.

        Each selected model becomes one Apache Arrow IPC file with `x`, `y`, `z`
        (`float64`), `chr` (`string`), and `coord` (`int64`, genomic bin start in bp).
        Coordinates are converted from the published float32 values without rescaling.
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

    # Use a small integer for a trial; None converts all 10,000 structures.
    MAX_STRUCTURES = None

    # A batch occupies about 348 MiB (30,332 * 1,000 * 3 float32 values).
    # Reduce this on machines with little memory. HDF5 chunks span all models,
    # so smaller batches increase how often the source file must be scanned.
    MODEL_BATCH_SIZE = 1_000

    SOURCE_URL = (
        "https://zenodo.org/api/records/7352276/files/"
        "GM12878_200kb_10000str.hss/content"
    )
    README_URL = (
        "https://zenodo.org/api/records/7352276/files/README.txt/content"
    )
    return (
        BASE_DIR,
        DATA_DIR,
        MAX_STRUCTURES,
        MODEL_BATCH_SIZE,
        OUT_DIR,
        README_URL,
        SOURCE_URL,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download the source

        The HDF5 structure file is **3,645,044,413 bytes (3.40 GiB)** and the format
        README is 2,161 bytes. They are cached in `data/`; files already present with
        the expected sizes are reused. Fresh downloads are size-checked, and the large
        file is also MD5-checked against Zenodo. The 4.15 MB `GM12878_200kb_stfeat.txt`
        file contains derived structural features, not coordinates, so it is not needed.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os as _os
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size, expected_md5=None):
        """Download atomically, or reuse a cached file of the expected size."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and run this cell again."
                )
            return "cached"

        temporary = destination.with_suffix(destination.suffix + ".part")
        digest = hashlib.md5() if expected_md5 else None
        request = Request(
            url, headers={"User-Agent": "yildirim-2023-arrow-converter/1.0"}
        )
        received = 0
        next_report = 512 * 1024**2
        try:
            with urlopen(request, timeout=90) as response, temporary.open("wb") as output:
                while chunk := response.read(8 * 1024**2):
                    output.write(chunk)
                    if digest is not None:
                        digest.update(chunk)
                    received += len(chunk)
                    if received >= next_report and received < expected_size:
                        print(f"  {destination.name}: {received / 1024**3:.2f} GiB received")
                        next_report += 512 * 1024**2
            if received != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {received:,} bytes; "
                    f"expected {expected_size:,}."
                )
            if digest is not None and digest.hexdigest() != expected_md5:
                raise ValueError(f"MD5 mismatch for downloaded {destination.name}")
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(DATA_DIR, README_URL, SOURCE_URL, download_file):
    download_status = []
    for filename, url, size, md5 in (
        ("README.txt", README_URL, 2_161, None),
        (
            "GM12878_200kb_10000str.hss",
            SOURCE_URL,
            3_645_044_413,
            "b09c6638707670d4d8889fba677569ae",
        ),
    ):
        print(f"Preparing {filename}")
        status = download_file(url, DATA_DIR / filename, size, md5)
        download_status.append({"file": filename, "bytes": size, "status": status})
    download_status
    return (download_status,)


@app.cell
def _(DATA_DIR, mo):
    mo.md(
        f"""
        ## Inspect the HDF5 layout and genomic index

        The source README defines `coordinates` as `[bead] × [structure] × [xyz]`.
        The arrays below are read independently of that example to verify the shape,
        data types, chunks, and metadata. Chromosome names come from
        `genome/chroms[index/chrom]`; this avoids the source's numeric `chromstr`
        representation of chrX as `chr23`. The full README is cached at
        `{DATA_DIR / 'README.txt'}`.
        """
    )
    return


@app.cell
def _(DATA_DIR):
    import h5py as _h5py
    import numpy as np
    import pyarrow as pa

    hdf5_path = DATA_DIR / "GM12878_200kb_10000str.hss"
    with _h5py.File(hdf5_path, "r") as _h5:
        coordinate_dataset = _h5["coordinates"]
        if coordinate_dataset.ndim != 3 or coordinate_dataset.shape[2] != 3:
            raise ValueError(f"Unexpected coordinates shape: {coordinate_dataset.shape}")
        n_beads, n_structures, _ = coordinate_dataset.shape
        layout = {
            "coordinates_shape": coordinate_dataset.shape,
            "coordinates_dtype": str(coordinate_dataset.dtype),
            "coordinates_chunks": coordinate_dataset.chunks,
            "radii_shape": _h5["radii"].shape,
            "assembly": _h5["genome/assembly"][()].decode("utf-8"),
        }

        chromosomes = [
            value.decode("utf-8") for value in _h5["genome/chroms"][:]
        ]
        chromosome_index = np.asarray(_h5["index/chrom"][:], dtype=np.int64)
        starts = np.asarray(_h5["index/start"][:], dtype=np.int64)
        ends = np.asarray(_h5["index/end"][:], dtype=np.int64)
        copies = np.asarray(_h5["index/copy"][:], dtype=np.int64)

    for name, values in (
        ("index/chrom", chromosome_index),
        ("index/start", starts),
        ("index/end", ends),
        ("index/copy", copies),
    ):
        if values.shape != (n_beads,):
            raise ValueError(f"{name} has shape {values.shape}, expected {(n_beads,)}")
    if np.any(chromosome_index < 0) or np.any(chromosome_index >= len(chromosomes)):
        raise ValueError("index/chrom contains a code outside genome/chroms")
    if np.any(starts < 0) or np.any(ends < starts):
        raise ValueError("Invalid genomic bin boundaries")

    chromosome_per_bead = [chromosomes[index] for index in chromosome_index]
    chr_array = pa.array(chromosome_per_bead, type=pa.string())
    coord_array = pa.array(starts, type=pa.int64())
    index_preview = [
        {
            "bead": bead,
            "chr": chromosome_per_bead[bead],
            "start": int(starts[bead]),
            "end": int(ends[bead]),
            "copy": int(copies[bead]),
        }
        for bead in list(range(3)) + list(range(n_beads // 2 - 1, n_beads // 2 + 2))
    ]
    return (
        chr_array,
        chromosomes,
        coord_array,
        copies,
        ends,
        hdf5_path,
        index_preview,
        layout,
        n_beads,
        n_structures,
        starts,
        np,
        pa,
    )


@app.cell
def _(index_preview, layout, mo):
    mo.vstack(
        [
            mo.md(f"**HDF5 layout:** `{layout}`"),
            mo.ui.table(index_preview),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Convert model batches

        `coordinates` is uncompressed and chunked as 33 beads × all 10,000 models × xyz.
        Reading one model at a time therefore causes severe read amplification. This
        implementation reads 1,000 adjacent models at a time (about 348 MiB) and writes
        their Arrow files before reusing the memory. A complete run scans the HDF5 ten
        times, but needs no second multi-GB coordinate file. Even a small trial may read
        much of the 3.40 GiB source because its chunks span every model.

        Rows retain the source bead order: all 15,166 copy-0 bins, followed by all
        15,166 copy-1 bins, give 30,332 rows per model. `index/copy` is inspected
        above but is not added to Arrow because the requested schema has exactly five
        columns. Zero-based model IDs are used in filenames and schema metadata. Existing
        valid outputs are reused; writes are atomic.
        """
    )
    return


@app.cell
def _(np, pa):
    import os as _os

    def output_path(out_dir, model_id):
        return out_dir / f"GM12878_200kb_model_{model_id:05d}.arrow"

    def arrow_summary(path, model_id, status, expected_rows):
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
        if table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"Unexpected columns in {path}: {table.column_names}")
        if table.schema.types != expected_types:
            raise ValueError(f"Unexpected Arrow types in {path}: {table.schema.types}")
        if table.num_rows != expected_rows:
            raise ValueError(
                f"{path} has {table.num_rows} rows; expected {expected_rows}"
            )
        record = {
            "model_id": model_id,
            "file": path.name,
            "rows": table.num_rows,
            "status": status,
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if values.size and not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} coordinate in {path}")
            record[f"{axis}_min"] = float(values.min()) if values.size else None
            record[f"{axis}_max"] = float(values.max()) if values.size else None
        genomic_starts = table["coord"].to_numpy(zero_copy_only=False)
        record["coord_min"] = int(genomic_starts.min()) if table.num_rows else None
        record["coord_max"] = int(genomic_starts.max()) if table.num_rows else None
        return record

    def write_model(xyz, model_id, chr_array, coord_array, destination):
        xyz = np.asarray(xyz, dtype=np.float64)
        if xyz.ndim != 2 or xyz.shape[1] != 3:
            raise ValueError(f"Model {model_id} has unexpected shape {xyz.shape}")
        if not np.isfinite(xyz).all():
            raise ValueError(f"Model {model_id} contains non-finite coordinates")
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={
                b"paper_doi": b"10.1038/s41594-023-01036-1",
                b"dataset_doi": b"10.5281/zenodo.7352276",
                b"source_file": b"GM12878_200kb_10000str.hss",
                b"source_dataset": b"/coordinates",
                b"model_id": str(model_id).encode("ascii"),
                b"assembly": b"hg38",
                b"resolution_bp": b"200000",
                b"coordinate_units": b"not explicitly stated in source README",
                b"row_order": b"source bead order: all copy-0 bins, then all copy-1 bins",
            },
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, axis], type=pa.float64())
                for axis in range(3)
            ]
            + [chr_array, coord_array],
            schema=schema,
        )
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    return arrow_summary, np, output_path, pa, write_model


@app.cell
def _(
    MAX_STRUCTURES,
    MODEL_BATCH_SIZE,
    OUT_DIR,
    arrow_summary,
    chr_array,
    coord_array,
    hdf5_path,
    n_beads,
    n_structures,
    output_path,
    pa,
    write_model,
):
    import h5py as _h5py

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    if not isinstance(MODEL_BATCH_SIZE, int) or MODEL_BATCH_SIZE <= 0:
        raise ValueError("MODEL_BATCH_SIZE must be a positive integer")
    selected_count = (
        n_structures if MAX_STRUCTURES is None else min(MAX_STRUCTURES, n_structures)
    )
    selected_ids = list(range(selected_count))
    conversions = []

    with _h5py.File(hdf5_path, "r") as _h5:
        coordinates = _h5["coordinates"]
        for batch_start in range(0, selected_count, MODEL_BATCH_SIZE):
            model_ids = selected_ids[batch_start : batch_start + MODEL_BATCH_SIZE]
            destinations = [output_path(OUT_DIR, model_id) for model_id in model_ids]

            # Avoid another HDF5 scan when every model in this batch is valid.
            if all(path.exists() for path in destinations):
                try:
                    cached_batch = [
                        arrow_summary(path, model_id, "cached Arrow", n_beads)
                        for model_id, path in zip(model_ids, destinations, strict=True)
                    ]
                except (ValueError, OSError, pa.ArrowInvalid):
                    pass  # The per-model loop below replaces the invalid file.
                else:
                    conversions.extend(cached_batch)
                    print(f"Reused models {model_ids[0]}–{model_ids[-1]}")
                    continue

            print(
                f"Reading models {model_ids[0]}–{model_ids[-1]} "
                f"({len(model_ids)} models)"
            )
            block = coordinates[:, model_ids[0] : model_ids[-1] + 1, :]
            for offset, (model_id, destination) in enumerate(
                zip(model_ids, destinations, strict=True)
            ):
                if destination.exists():
                    try:
                        conversions.append(
                            arrow_summary(destination, model_id, "cached Arrow", n_beads)
                        )
                        continue
                    except (ValueError, OSError, pa.ArrowInvalid):
                        destination.unlink()
                write_model(block[:, offset, :], model_id, chr_array, coord_array, destination)
                conversions.append(
                    arrow_summary(destination, model_id, "converted", n_beads)
                )
                if model_id == model_ids[0] or (model_id + 1) % 100 == 0:
                    print(f"  Wrote model {model_id} ({len(conversions)}/{selected_count})")
            del block

    print(f"Available Arrow outputs from this selection: {len(conversions)}")
    return conversions, selected_count


@app.cell
def _(conversions, mo, n_structures, selected_count):
    if conversions:
        coordinate_ranges = {
            axis: (
                min(record[f"{axis}_min"] for record in conversions),
                max(record[f"{axis}_max"] for record in conversions),
            )
            for axis in ("x", "y", "z")
        }
        row_counts = sorted({record["rows"] for record in conversions})
        overview = mo.md(
            f"""
            Converted or reused **{len(conversions):,}** of **{n_structures:,}** models
            (selection size {selected_count:,}). Row counts: **{row_counts}**.
            Coordinate ranges across this selection: **{coordinate_ranges}**.
            The table shows up to the first 100 outputs.
            """
        )
        details = mo.ui.table(conversions[:100])
    else:
        overview = mo.md("No structures selected; set `MAX_STRUCTURES` above zero.")
        details = mo.md("")
    mo.vstack([overview, details])
    return


@app.cell
def _(OUT_DIR, conversions, mo, output_path, pa):
    if conversions:
        first_id = conversions[0]["model_id"]
        with pa.ipc.open_file(str(output_path(OUT_DIR, first_id))) as reader:
            first_rows = reader.read_all().slice(0, 5).to_pylist()
        preview = mo.vstack(
            [
                mo.md(f"First five rows of model {first_id}:"),
                mo.ui.table(first_rows),
            ]
        )
    else:
        preview = mo.md("No Arrow preview available.")
    preview
    return


if __name__ == "__main__":
    app.run()
