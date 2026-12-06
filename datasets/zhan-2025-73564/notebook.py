# /// script
# requires-python = ">=3.12,<3.15"
# dependencies = ["marimo", "pyarrow", "numpy", "h5py"]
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
        # Zhan et al. IGM genome populations → Arrow

        Convert the H1-hESC and HFFc6 genome populations in
        [Zenodo record 7563402](https://doi.org/10.5281/zenodo.7563402), from
        **“Unveiling the role of chromosome structure morphology on gene function
        through chromosome conformation analysis”** (*Genome Biology* 26, 30, 2025;
        [paper DOI](https://doi.org/10.1186/s13059-024-03472-8)).

        Each population contains 10,000 diploid, whole-genome IGM structures with
        29,838 beads at 200-kb resolution (hg38). One model becomes one Arrow IPC
        file. Coordinates remain in the published **nanometre** model units; no
        centering, scaling, or other transformation is applied.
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

    # None converts all 10,000 models in each source (20,000 in total).
    # For a quick trial, use 1: model zero from each of H1 and HFF.
    MAX_STRUCTURES_PER_SOURCE = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    ZENODO_API = "https://zenodo.org/api/records/7563402/files"
    SOURCES = (
        {
            "label": "H1",
            "cell_type": "H1-hESC",
            "filename": "H1_igm-model.hss",
            "size": 3_585_648_500,
            "md5": "b951f0b6427f869119b591a4b1c4fccf",
        },
        {
            "label": "HFF",
            "cell_type": "HFFc6",
            "filename": "HFF_igm-model.hss",
            "size": 3_585_680_004,
            "md5": "0ebca6706341a9697636303ab236b982",
        },
    )
    return (
        BASE_DIR,
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES_PER_SOURCE,
        OUT_DIR,
        SOURCES,
        ZENODO_API,
    )


@app.cell
def _(DATA_DIR, SOURCES, mo):
    total_gib = sum(source["size"] for source in SOURCES) / 1024**3
    mo.md(
        f"""
        ## Download and verify the source files

        The two HDF5 files are downloaded to `{DATA_DIR.name}/` (**{total_gib:.2f} GiB**
        total; each is below the 5 GiB single-file limit). Complete cached files are
        reused. Interrupted `.part` downloads resume with HTTP range requests, and
        completed downloads are checked against Zenodo's byte counts and MD5 sums.
        Checksums are also checked for cached files to detect damaged input.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import time
    import urllib.request

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            while block := stream.read(8 * 1024**2):
                digest.update(block)
        return digest.hexdigest()

    def download_file(url, destination, expected_size, expected_md5, max_bytes):
        """Resume a large download, validate it, and atomically name it complete."""
        if expected_size > max_bytes:
            raise ValueError(f"Refusing {destination.name}: larger than 5 GiB")

        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has the wrong size; delete it and rerun"
                )
            print(f"Verifying cached {destination.name}")
            if file_md5(destination) != expected_md5:
                raise ValueError(
                    f"Cached {destination} has the wrong MD5; delete it and rerun"
                )
            return "cached"

        partial = destination.with_suffix(destination.suffix + ".part")
        if partial.exists() and partial.stat().st_size > expected_size:
            raise ValueError(f"Oversized partial download: {partial}")
        if partial.exists() and partial.stat().st_size == expected_size:
            # A previous process may have stopped between downloading and rename.
            print(f"Verifying completed partial file {partial.name}")
            if file_md5(partial) != expected_md5:
                raise ValueError(f"MD5 mismatch for {partial}; delete it and rerun")
            os.replace(partial, destination)
            return "downloaded"

        for attempt in range(1, 6):
            offset = partial.stat().st_size if partial.exists() else 0
            headers = {"User-Agent": "zhan-2025-arrow-converter/1.0"}
            if offset:
                headers["Range"] = f"bytes={offset}-"
            request = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    resumed = offset > 0 and response.status == 206
                    if offset and not resumed:
                        print("Server did not honor Range; restarting download")
                    if resumed:
                        content_range = response.headers.get("Content-Range", "")
                        if not content_range.startswith(f"bytes {offset}-"):
                            raise OSError(f"Unexpected Content-Range: {content_range}")
                    mode = "ab" if resumed else "wb"
                    next_report = offset + 512 * 1024**2
                    with partial.open(mode) as output:
                        while block := response.read(8 * 1024**2):
                            output.write(block)
                            if output.tell() >= next_report:
                                print(
                                    f"{destination.name}: "
                                    f"{output.tell() / 1024**3:.2f} / "
                                    f"{expected_size / 1024**3:.2f} GiB"
                                )
                                next_report += 512 * 1024**2
                if partial.stat().st_size != expected_size:
                    raise OSError(
                        f"Short download: {partial.stat().st_size:,} of "
                        f"{expected_size:,} bytes"
                    )
                print(f"Verifying downloaded {destination.name}")
                if file_md5(partial) != expected_md5:
                    raise ValueError(f"MD5 mismatch for {destination.name}")
                os.replace(partial, destination)
                return "downloaded"
            except ValueError:
                raise  # A completed but corrupt file cannot be fixed by resuming.
            except Exception as error:
                if attempt == 5:
                    raise RuntimeError(
                        f"Could not download {destination.name}; rerun to resume "
                        f"from {partial}"
                    ) from error
                print(f"Attempt {attempt} failed ({error}); retrying")
                time.sleep(2 ** (attempt - 1))
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(
    DATA_DIR,
    MAX_STRUCTURES_PER_SOURCE,
    SOURCES,
    ZENODO_API,
    MAX_DOWNLOAD_BYTES,
    download_file,
):
    if MAX_STRUCTURES_PER_SOURCE is not None and (
        not isinstance(MAX_STRUCTURES_PER_SOURCE, int)
        or isinstance(MAX_STRUCTURES_PER_SOURCE, bool)
        or MAX_STRUCTURES_PER_SOURCE < 0
    ):
        raise ValueError(
            "MAX_STRUCTURES_PER_SOURCE must be None or a non-negative integer"
        )

    downloaded = {}
    download_status = []
    if MAX_STRUCTURES_PER_SOURCE == 0:
        print("MAX_STRUCTURES_PER_SOURCE=0; downloads skipped")
    for source in (SOURCES if MAX_STRUCTURES_PER_SOURCE != 0 else ()):
        filename = source["filename"]
        status = download_file(
            f"{ZENODO_API}/{filename}/content",
            DATA_DIR / filename,
            source["size"],
            source["md5"],
            MAX_DOWNLOAD_BYTES,
        )
        downloaded[filename] = DATA_DIR / filename
        download_status.append({"file": filename, "bytes": source["size"], "status": status})
    download_status
    return downloaded, download_status


@app.cell
def _(mo):
    mo.md(
        """
        ## Inspect the IGM/HDF5 layout

        `/coordinates` has shape `(bead, model, xyz)` and native float32 values.
        `/index/chrom`, `/index/start`, `/index/end`, and `/index/copy` supply
        chromosome code, genomic interval, and homolog copy for each bead. Chromosome
        codes index `/genome/chroms`; `/genome/assembly` identifies hg38. This mapping
        matters for sex chromosomes: `/index/chromstr` contains the nonstandard labels
        `chr23`/`chr24`, whereas the genome table maps those beads to `chrX`/`chrY`.
        The inspection below checks both populations rather than assuming identity.
        """
    )
    return


@app.cell
def _(MAX_STRUCTURES_PER_SOURCE, downloaded, SOURCES):
    import h5py
    import numpy as np

    def text(value):
        if isinstance(value, (bytes, np.bytes_)):
            return value.decode("utf-8")
        return str(value)

    def indexed_chromosomes(handle):
        names = handle["genome/chroms"].asstr()[:]
        codes = handle["index/chrom"][:].astype(np.int64)
        if np.any(codes < 0) or np.any(codes >= len(names)):
            raise ValueError("An index/chrom code is outside genome/chroms")
        return names[codes]

    def inspect_source(source, path):
        with h5py.File(path, "r") as handle:
            coordinates = handle["coordinates"]
            n_beads = int(handle.attrs["nbead"])
            n_structures = int(handle.attrs["nstruct"])
            if coordinates.ndim != 3 or coordinates.shape[2] != 3:
                raise ValueError(f"Unexpected coordinate shape: {coordinates.shape}")
            if coordinates.shape != (n_beads, n_structures, 3):
                raise ValueError("Coordinate dimensions disagree with root attributes")
            for key in ("chrom", "chromstr", "start", "end", "copy"):
                if handle[f"index/{key}"].shape != (n_beads,):
                    raise ValueError(f"Unexpected index/{key} shape")
            assembly = text(handle["genome/assembly"][()])
            chromosomes = indexed_chromosomes(handle)
            starts = handle["index/start"][:].astype(np.int64)
            ends = handle["index/end"][:].astype(np.int64)
            copies = handle["index/copy"][:].astype(np.int8)
            if not np.all(ends > starts):
                raise ValueError("A genomic interval has end <= start")
            if not set(np.unique(copies)).issubset({0, 1}):
                raise ValueError("Unexpected homolog-copy values")
            radii = handle["radii"][:]
            return {
                **source,
                "path": path,
                "assembly": assembly,
                "n_beads": n_beads,
                "n_structures": n_structures,
                "shape": str(coordinates.shape),
                "dtype": str(coordinates.dtype),
                "chunks": str(coordinates.chunks),
                "compression": str(coordinates.compression),
                "format_version": text(handle.attrs.get("version", "unknown")),
                "copies": np.unique(copies).tolist(),
                "radius_range_nm": (float(radii.min()), float(radii.max())),
                "first_locus": (
                    f"{chromosomes[0]}:{starts[0]}-{ends[0]}; copy={copies[0]}"
                ),
                "first_xyz": coordinates[0, 0, :].astype(float).tolist(),
            }

    source_info = (
        [inspect_source(source, downloaded[source["filename"]]) for source in SOURCES]
        if MAX_STRUCTURES_PER_SOURCE != 0
        else []
    )
    for _info in source_info:
        print(
            _info["label"], _info["shape"], _info["dtype"],
            "chunks=" + _info["chunks"], _info["assembly"],
        )
        print("  ", _info["first_locus"], "xyz=", _info["first_xyz"])
    source_info
    return h5py, indexed_chromosomes, np, source_info


@app.cell
def _(MAX_STRUCTURES_PER_SOURCE, mo):
    selected = (
        "all 10,000" if MAX_STRUCTURES_PER_SOURCE is None
        else f"the first {MAX_STRUCTURES_PER_SOURCE}"
    )
    mo.md(
        f"""
        ## Convert models to Arrow

        This run selects **{selected} model(s) per population**. The native HDF5
        chunks span beads but all 10,000 models, so reading model-by-model would
        decompress the coordinate dataset repeatedly. Instead, each source's
        `(all beads, selected models, xyz)` slab is read once and models are written
        from that in-memory slab. A full source slab occupies about 3.34 GiB; allow
        roughly 5 GiB of free RAM per source.

        Each `out/<cell>_model_NNNNN.arrow` has `x`, `y`, `z` (float64), `chr`
        (string), and `coord` (int64, zero-based interval start in bp). Chromosome names
        come from `/genome/chroms[/index/chrom]`, including standard `chrX` and `chrY`.
        An additional `copy` column (int8, 0 or 1) disambiguates autosomal homologs,
        which deliberately share chromosome names and starts; X/Y are single-copy.
        Float64 output preserves the values of the published float32 coordinates exactly.
        Schema metadata records provenance,
        model index, assembly, resolution, and units. Writes are atomic and complete
        existing outputs are reused. A full run creates 20,000 files (about 24.8 GB);
        including the retained sources, plan for about 32 GB of free disk space.
        """
    )
    return


@app.cell
def _(OUT_DIR, h5py, indexed_chromosomes, np):
    import pyarrow as pa

    def make_genomic_arrays(handle, n_beads):
        chromosomes = indexed_chromosomes(handle).tolist()
        starts = handle["index/start"][:].astype(np.int64)
        copies = handle["index/copy"][:].astype(np.int8)
        if len(chromosomes) != n_beads:
            raise ValueError("Chromosome index length mismatch")
        return (
            pa.array(chromosomes, type=pa.string()),
            pa.array(starts, type=pa.int64()),
            pa.array(copies, type=pa.int8()),
        )

    def schema_for(info, model_id):
        metadata = {
            "paper_doi": "10.1186/s13059-024-03472-8",
            "dataset_doi": "10.5281/zenodo.7563402",
            "source_file": info["filename"],
            "cell_type": info["cell_type"],
            "model_id": str(model_id),
            "model_id_semantics": "zero-based model index in the source HDF5 file",
            "assembly": info["assembly"],
            "resolution_bp": "200000",
            "coordinate_units": "nm",
            "copy_semantics": "IGM /index/copy homolog identifier (0 or 1)",
        }
        return pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("copy", pa.int8(), nullable=False),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )

    def write_model(xyz, genomic_arrays, info, model_id):
        destination = OUT_DIR / f"{info['label']}_model_{model_id:05d}.arrow"
        if destination.exists():
            return destination, "cached"

        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, axis], type=pa.float64())
                for axis in range(3)
            ]
            + list(genomic_arrays),
            schema=schema_for(info, model_id),
        )
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination, "written"

    def convert_source(info, limit):
        count = info["n_structures"] if limit is None else min(
            limit, info["n_structures"]
        )
        destinations = [
            OUT_DIR / f"{info['label']}_model_{model_id:05d}.arrow"
            for model_id in range(count)
        ]
        missing = [not path.exists() for path in destinations]
        results = [(path, "cached") for path in destinations]
        if not any(missing):
            print(f"{info['label']}: all {count:,} selected Arrow files already exist")
            return results

        print(f"Reading the selected coordinate slab from {info['filename']}")
        with h5py.File(info["path"], "r") as handle:
            coordinates = handle["coordinates"][:, :count, :]
            genomic_arrays = make_genomic_arrays(handle, info["n_beads"])
        if not np.isfinite(coordinates).all():
            raise ValueError(f"Non-finite selected coordinates in {info['filename']}")

        for model_id in range(count):
            if not missing[model_id]:
                continue
            xyz = np.asarray(coordinates[:, model_id, :], dtype=np.float64)
            results[model_id] = write_model(xyz, genomic_arrays, info, model_id)
            if model_id == 0 or (model_id + 1) % 100 == 0 or model_id + 1 == count:
                print(f"{info['label']}: available through model {model_id:,} ({model_id + 1:,}/{count:,})")
        return results

    return convert_source, pa


@app.cell
def _(MAX_STRUCTURES_PER_SOURCE, convert_source, source_info):
    conversion_results = []
    for _info in source_info:
        conversion_results.extend(convert_source(_info, MAX_STRUCTURES_PER_SOURCE))
    arrow_files = [path for path, status in conversion_results]
    print(f"Selected Arrow outputs: {len(arrow_files):,}")
    return arrow_files, conversion_results


@app.cell
def _(mo):
    mo.md(
        """
        ## Read back and validate

        Every selected file is reopened with Arrow IPC. The checks cover schema,
        row counts, finite coordinates, homolog values, and metadata. Coordinate
        ranges below are in nm. A full-run table is capped at 100 rows to keep the
        notebook usable; aggregate checks still cover every selected structure.
        """
    )
    return


@app.cell
def _(OUT_DIR, arrow_files, mo, np, pa):
    validation = []
    global_ranges = {}
    for path in arrow_files:
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        expected_types = {
            "x": pa.float64(), "y": pa.float64(), "z": pa.float64(),
            "chr": pa.string(), "coord": pa.int64(), "copy": pa.int8(),
        }
        if table.column_names != list(expected_types):
            raise ValueError(f"Wrong columns in {path.name}: {table.column_names}")
        for name, expected_type in expected_types.items():
            if table.schema.field(name).type != expected_type:
                raise TypeError(f"Wrong {name} type in {path.name}")
        if table.num_rows != 29_838:
            raise ValueError(f"Wrong row count in {path.name}: {table.num_rows}")
        if set(table["copy"].unique().to_pylist()) != {0, 1}:
            raise ValueError(f"Expected both homolog-copy values in {path.name}")
        chromosome_names = set(table["chr"].unique().to_pylist())
        if not {"chrX", "chrY"}.issubset(chromosome_names):
            raise ValueError(f"Missing canonical sex-chromosome names in {path.name}")
        metadata = table.schema.metadata
        if metadata[b"assembly"] != b"hg38" or metadata[b"coordinate_units"] != b"nm":
            raise ValueError(f"Missing assembly/unit metadata in {path.name}")

        record = {
            "file": path.name,
            "rows": table.num_rows,
            "bytes": path.stat().st_size,
            "copies": str(sorted(table["copy"].unique().to_pylist())),
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} in {path.name}")
            record[f"{axis}_range"] = (round(float(values.min()), 3), round(float(values.max()), 3))
        validation.append(record)

    if validation:
        global_ranges = {
            axis: (
                min(record[f"{axis}_range"][0] for record in validation),
                max(record[f"{axis}_range"][1] for record in validation),
            )
            for axis in ("x", "y", "z")
        }
        print(f"Validated {len(validation):,} files; global ranges (nm): {global_ranges}")
        for record in validation[:2]:
            print(record)
            with pa.ipc.open_file(str(OUT_DIR / record["file"])) as reader:
                print("First three rows:", reader.read_all().slice(0, 3).to_pylist())
        lines = [
            f"Validated **{len(validation):,} Arrow files** with "
            f"**{sum(row['rows'] for row in validation):,} rows** in total.  ",
            f"Global x/y/z ranges (nm): **{global_ranges}**.  ",
            "`chr`, `coord`, and homolog `copy` are filled in every file.",
        ]
        summary = mo.vstack([mo.md("\n".join(lines)), mo.ui.table(validation[:100])])
    else:
        summary = mo.md("No structures selected.")
    summary
    return global_ranges, validation


if __name__ == "__main__":
    app.run()
