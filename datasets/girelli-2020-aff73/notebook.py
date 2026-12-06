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
        # Girelli et al. (2020): Chromflock ensembles to Arrow

        Convert the whole-genome models in [GEO GSE135882](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE135882),
        accompanying **“GPSeq reveals the radial organization of chromatin in the cell
        nucleus”** ([DOI 10.1038/s41587-020-0519-y](https://doi.org/10.1038/s41587-020-0519-y)).
        Every output is one 3D structure in Apache Arrow IPC format, readable by uchimata.

        The deposit has four ensembles of 10,000 putative single-cell HAP1 genome structures:
        Hi-C only (`10000`), Hi-C + GPSeq (`10000G`), and the corresponding `_intra`
        ensembles built using only intrachromosomal Hi-C contacts. Each structure has 3,043
        non-overlapping 1 Mb beads. Coordinates are copied unchanged.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path as _Path

    import numpy as np
    import pyarrow as pa

    BASE_DIR = _Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    BASE_URL = "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE135nnn/GSE135882/suppl"

    # Convert at most this many models from EACH ensemble; None converts all 40,000.
    MAX_STRUCTURES = None
    # For a smaller download, select a subset, e.g. ("10000G",).
    ENSEMBLES = ("10000", "10000G", "10000_intra", "10000G_intra")

    SOURCE_FILES = {
        "README": (
            "GSE135882_chromflock.README.md.txt",
            "GSE135882_chromflock.README.md.txt",
            988,
        ),
        "metadata": (
            "GSE135882_chromflock.metadata.csv.gz",
            "GSE135882_chromflock.metadata.csv.gz",
            6_591,
        ),
        "10000": (
            "GSE135882_chromflock.10000.zip.gz",
            "GSE135882_chromflock.10000.zip.gz",
            491_593_088,
        ),
        "10000G": (
            "GSE135882_chromflock.10000G.zip.gz",
            "GSE135882_chromflock.10000G.zip.gz",
            594_817_879,
        ),
        "10000_intra": (
            "GSE135882_chromflock.10000_intra.zip.gz",
            "GSE135882_chromflock.10000_intra.zip.gz",
            492_919_081,
        ),
        "10000G_intra": (
            "GSE135882_chromflock.10000G_intra.zip.gz",
            "GSE135882_chromflock.10000G_intra.zip.gz",
            595_117_168,
        ),
    }
    EXPECTED_MODELS = 10_000
    EXPECTED_BEADS = 3_043

    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)
    return (
        BASE_URL,
        DATA_DIR,
        ENSEMBLES,
        EXPECTED_BEADS,
        EXPECTED_MODELS,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_FILES,
        np,
        pa,
    )


@app.cell
def _(DATA_DIR, ENSEMBLES, SOURCE_FILES):
    selected_bytes = sum(
        size
        for key, (_, _, size) in SOURCE_FILES.items()
        if key in ("README", "metadata") or key in ENSEMBLES
    )
    download_note = (
        f"The selected files total **{selected_bytes:,} bytes "
        f"({selected_bytes / 2**30:.2f} GiB)** and are stored in `{DATA_DIR.name}/`. "
        "Complete cached files are reused. Each downloaded `.zip.gz` is temporarily "
        "decompressed under `data/` while its models are converted; that temporary ZIP "
        "is deleted afterward. The GPSeq score tables and raw sequencing reads elsewhere "
        "in GSE135882 are not structures and are not downloaded."
    )
    return (download_note,)


@app.cell
def _(download_note, mo):
    mo.md(f"## Download the source files\n\n{download_note}")
    return


@app.cell
def _():
    import os
    import shutil as _shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        """Download atomically, rejecting files over 5 GiB and incomplete caches."""
        if expected_size > 5 * 1024**3:
            raise ValueError(f"Refusing to download {destination.name}: larger than 5 GiB")
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and run this cell again."
                )
            return "cached"

        partial = destination.with_suffix(destination.suffix + ".part")
        try:
            for attempt in range(1, 4):
                try:
                    request = Request(
                        url, headers={"User-Agent": "girelli-2020-arrow-converter/1.0"}
                    )
                    with urlopen(request, timeout=120) as response, partial.open("wb") as out:
                        remote_size = response.headers.get("Content-Length")
                        if remote_size is not None and int(remote_size) != expected_size:
                            raise ValueError(
                                f"Remote size changed for {destination.name}: "
                                f"{remote_size} versus expected {expected_size}"
                            )
                        _shutil.copyfileobj(response, out, length=4 * 1024**2)
                    actual_size = partial.stat().st_size
                    if actual_size != expected_size:
                        raise OSError(
                            f"Incomplete download of {destination.name}: {actual_size:,} "
                            f"of {expected_size:,} bytes"
                        )
                    os.replace(partial, destination)
                    return "downloaded"
                except Exception:
                    partial.unlink(missing_ok=True)
                    if attempt == 3:
                        raise
                    print(f"Download attempt {attempt} failed for {destination.name}; retrying")
            raise AssertionError("unreachable")
        finally:
            partial.unlink(missing_ok=True)

    return (download_file,)


@app.cell
def _(BASE_URL, DATA_DIR, ENSEMBLES, SOURCE_FILES, download_file):
    valid_ensembles = {"10000", "10000G", "10000_intra", "10000G_intra"}
    if not ENSEMBLES or any(name not in valid_ensembles for name in ENSEMBLES):
        raise ValueError(f"Unknown or empty ENSEMBLES selection: {ENSEMBLES!r}")
    if len(ENSEMBLES) != len(set(ENSEMBLES)):
        raise ValueError("ENSEMBLES contains duplicates")

    download_status = []
    selected_keys = ("README", "metadata", *ENSEMBLES)
    for key in selected_keys:
        local_name, remote_name, expected_size = SOURCE_FILES[key]
        status = download_file(
            f"{BASE_URL}/{remote_name}", DATA_DIR / local_name, expected_size
        )
        download_status.append(
            {"file": local_name, "bytes": expected_size, "status": status}
        )
        print(f"{status:10s} {local_name} ({expected_size:,} bytes)")
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the bead metadata

        Row *i* in every coordinate CSV corresponds to row *i* in the shared metadata.
        `start_mb` is an integer number of megabases, so `coord = start_mb × 1,000,000`
        is the zero-based genomic start in bp. Chromosome labels are copied verbatim,
        including HAP1's derivative `chr9:22` and `chr22:9` labels. The Chromflock README
        does not name an assembly; settings in the related GPSeq deposits identify an
        HAP1/Philadelphia-translocation-corrected hg19 chromosome-size file.
        """
    )
    return


@app.cell
def _(DATA_DIR, EXPECTED_BEADS, SOURCE_FILES, np):
    import csv
    import gzip as _gzip
    from collections import Counter

    metadata_name = SOURCE_FILES["metadata"][0]
    with _gzip.open(DATA_DIR / metadata_name, mode="rt", newline="") as stream:
        metadata_reader = csv.DictReader(stream)
        if metadata_reader.fieldnames != ["chr", "start_mb"]:
            raise ValueError(f"Unexpected metadata columns: {metadata_reader.fieldnames}")
        metadata_rows = list(metadata_reader)

    if len(metadata_rows) != EXPECTED_BEADS:
        raise ValueError(f"Expected {EXPECTED_BEADS} metadata rows, got {len(metadata_rows)}")
    metadata_chr = [row["chr"] for row in metadata_rows]
    try:
        starts_mb = [int(row["start_mb"]) for row in metadata_rows]
    except ValueError as error:
        raise ValueError("Metadata start_mb values must be integers") from error
    if any(start < 0 for start in starts_mb):
        raise ValueError("Metadata contains a negative genomic start")
    metadata_coord = np.asarray(starts_mb, dtype=np.int64) * 1_000_000

    metadata_summary = {
        "beads": len(metadata_rows),
        "chromosome_labels": dict(Counter(metadata_chr)),
        "first_rows": metadata_rows[:3],
        "last_rows": metadata_rows[-3:],
    }
    metadata_summary
    return metadata_chr, metadata_coord, metadata_rows, metadata_summary


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert each model to Arrow IPC

        The members in the source ZIPs are not ordered, so model filenames are sorted
        before applying the limit. The first three CSV fields become `x`, `y`, `z`
        (float64). Published `r` is retained, and GPSeq ensembles also retain `s`.
        Each file additionally has `chr` (string) and `coord` (int64). Source `s` values
        of `nan` are preserved (416 beads in the inspected models). Provenance and unit/assembly
        caveats are recorded in Arrow schema metadata. Existing Arrow files are reused;
        delete them to regenerate.
        """
    )
    return


@app.cell
def _(DATA_DIR, EXPECTED_BEADS, EXPECTED_MODELS, OUT_DIR, np, pa):
    import gzip
    import shutil
    import tempfile
    import time
    import zipfile
    from pathlib import Path

    def convert_ensemble(
        ensemble, archive_path, metadata_chr, metadata_coord, limit, archive_size
    ):
        if limit is not None and (
            not isinstance(limit, int) or isinstance(limit, bool) or limit < 0
        ):
            raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

        # zipfile needs the central directory, which gzip cannot seek to directly.
        # Decompress just one archive at a time and always remove this temporary file.
        handle = tempfile.NamedTemporaryFile(
            prefix=f".{ensemble}.", suffix=".zip", dir=DATA_DIR, delete=False
        )
        temporary_zip = Path(handle.name)
        handle.close()
        output_files = []
        started = time.monotonic()
        try:
            print(f"Decompressing {archive_path.name} ...", flush=True)
            with gzip.open(archive_path, "rb") as source, temporary_zip.open("wb") as dest:
                shutil.copyfileobj(source, dest, length=4 * 1024**2)

            with zipfile.ZipFile(temporary_zip) as archive:
                members = [
                    info
                    for info in archive.infolist()
                    if not info.is_dir() and info.filename.endswith(".coords.csv")
                ]
                members.sort(key=lambda info: Path(info.filename).name)
                member_names = [Path(info.filename).name for info in members]
                expected_names = [
                    f"cf_{index:06d}.coords.csv"
                    for index in range(1, EXPECTED_MODELS + 1)
                ]
                if member_names != expected_names:
                    raise ValueError(
                        f"{archive_path.name} does not contain the expected "
                        f"{EXPECTED_MODELS:,} Chromflock models"
                    )
                selected = members if limit is None else members[:limit]
                has_gpseq = "G" in ensemble
                print(
                    f"Converting {len(selected):,} of {len(members):,} models "
                    f"from {ensemble} ...",
                    flush=True,
                )

                for index, info in enumerate(selected, start=1):
                    model = Path(info.filename).name.removesuffix(".coords.csv")
                    destination = OUT_DIR / f"chromflock_{ensemble}_{model}.arrow"
                    output_files.append(destination)
                    if destination.exists():
                        continue

                    with archive.open(info) as source:
                        values = np.loadtxt(
                            source, delimiter=",", dtype=np.float64, ndmin=2
                        )
                    expected_columns = 5 if has_gpseq else 4
                    if values.shape != (EXPECTED_BEADS, expected_columns):
                        raise ValueError(
                            f"Unexpected shape {values.shape} in {info.filename}; expected "
                            f"({EXPECTED_BEADS}, {expected_columns})"
                        )
                    if not np.isfinite(values[:, :3]).all():
                        raise ValueError(f"Non-finite coordinate in {info.filename}")

                    fields = [
                        pa.field("x", pa.float64(), nullable=False),
                        pa.field("y", pa.float64(), nullable=False),
                        pa.field("z", pa.float64(), nullable=False),
                        pa.field("chr", pa.string(), nullable=False),
                        pa.field("coord", pa.int64(), nullable=False),
                        pa.field("r", pa.float64(), nullable=False),
                    ]
                    arrays = [
                        pa.array(values[:, axis], type=pa.float64()) for axis in range(3)
                    ] + [
                        pa.array(metadata_chr, type=pa.string()),
                        pa.array(metadata_coord, type=pa.int64()),
                        pa.array(values[:, 3], type=pa.float64()),
                    ]
                    if has_gpseq:
                        fields.append(pa.field("s", pa.float64(), nullable=False))
                        arrays.append(pa.array(values[:, 4], type=pa.float64()))

                    schema = pa.schema(
                        fields,
                        metadata={
                            b"paper_doi": b"10.1038/s41587-020-0519-y",
                            b"geo_accession": b"GSE135882",
                            b"ensemble": ensemble.encode(),
                            b"model": model.encode(),
                            b"source_archive": archive_path.name.encode(),
                            b"source_member": info.filename.encode(),
                            b"source_archive_bytes": str(archive_size).encode(),
                            b"organism": b"Homo sapiens, HAP1 cells",
                            b"resolution_bp": b"1000000",
                            b"coord_convention": b"zero-based bin start: start_mb * 1000000",
                            b"coordinate_units": b"unspecified in source deposit",
                            b"reference_assembly": (
                                b"not stated in Chromflock README; related GPSeq settings "
                                b"use HAP1/Philadelphia-corrected hg19"
                            ),
                            b"r": b"published distance from the origin",
                            b"s": b"published GPSeq score; present only in G ensembles",
                        },
                    )
                    table = pa.Table.from_arrays(arrays, schema=schema)
                    temporary_arrow = destination.with_suffix(".arrow.tmp")
                    try:
                        with pa.ipc.new_file(temporary_arrow, table.schema) as writer:
                            writer.write_table(table)
                        temporary_arrow.replace(destination)
                    finally:
                        temporary_arrow.unlink(missing_ok=True)

                    if index == 1 or index % 250 == 0 or index == len(selected):
                        print(
                            f"  {ensemble}: {index:,}/{len(selected):,} models",
                            flush=True,
                        )
        finally:
            temporary_zip.unlink(missing_ok=True)

        print(
            f"Finished {ensemble}: {len(output_files):,} Arrow files available "
            f"in {time.monotonic() - started:.1f} s",
            flush=True,
        )
        return output_files

    return (convert_ensemble,)


@app.cell
def _(
    DATA_DIR,
    ENSEMBLES,
    MAX_STRUCTURES,
    OUT_DIR,
    SOURCE_FILES,
    convert_ensemble,
    metadata_chr,
    metadata_coord,
):
    output_files = []
    for selected_ensemble in ENSEMBLES:
        archive_name, _, archive_size = SOURCE_FILES[selected_ensemble]
        output_files.extend(
            convert_ensemble(
                selected_ensemble,
                DATA_DIR / archive_name,
                metadata_chr,
                metadata_coord,
                MAX_STRUCTURES,
                archive_size,
            )
        )

    conversion_summary = {
        "ensembles": ENSEMBLES,
        "structures": len(output_files),
        "limit_per_ensemble": MAX_STRUCTURES,
        "output_directory": str(OUT_DIR),
    }
    conversion_summary
    return conversion_summary, output_files


@app.cell
def _(ENSEMBLES, EXPECTED_BEADS, metadata_chr, metadata_coord, np, output_files, pa):
    ensemble_stats = {}
    for path in output_files:
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        ensemble = table.schema.metadata[b"ensemble"].decode()
        has_gpseq = "G" in ensemble
        expected_columns = ["x", "y", "z", "chr", "coord", "r"]
        if has_gpseq:
            expected_columns.append("s")
        if table.column_names != expected_columns:
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        if table.num_rows != EXPECTED_BEADS:
            raise ValueError(f"Unexpected row count in {path.name}: {table.num_rows}")
        expected_types = {
            "x": pa.float64(),
            "y": pa.float64(),
            "z": pa.float64(),
            "chr": pa.string(),
            "coord": pa.int64(),
            "r": pa.float64(),
        }
        if has_gpseq:
            expected_types["s"] = pa.float64()
        for name, expected_type in expected_types.items():
            if table.schema.field(name).type != expected_type:
                raise ValueError(f"Wrong type for {name} in {path.name}")
        if table.column("chr").to_pylist() != metadata_chr:
            raise ValueError(f"Chromosome metadata mismatch in {path.name}")
        coords = table.column("coord").to_numpy(zero_copy_only=False)
        if not np.array_equal(coords, metadata_coord):
            raise ValueError(f"Genomic start mismatch in {path.name}")

        stats = ensemble_stats.setdefault(
            ensemble,
            {
                "structures": 0,
                "rows_per_structure": set(),
                "columns": set(),
                "chr_and_coord_complete": True,
                **{
                    f"{axis}_{bound}": (
                        float("inf") if bound == "min" else float("-inf")
                    )
                    for axis in ("x", "y", "z")
                    for bound in ("min", "max")
                },
            },
        )
        stats["structures"] += 1
        stats["rows_per_structure"].add(table.num_rows)
        stats["columns"] = tuple(table.column_names)
        for axis in ("x", "y", "z"):
            values = table.column(axis).to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} coordinate in {path.name}")
            stats[f"{axis}_min"] = min(stats[f"{axis}_min"], float(values.min()))
            stats[f"{axis}_max"] = max(stats[f"{axis}_max"], float(values.max()))
        if has_gpseq:
            scores = table.column("s").to_numpy(zero_copy_only=False)
            stats["s_nan_rows"] = stats.get("s_nan_rows", 0) + int(np.isnan(scores).sum())

    summaries = []
    for ensemble in ENSEMBLES:
        if ensemble not in ensemble_stats:
            continue
        stats = ensemble_stats[ensemble]
        stats["rows_per_structure"] = sorted(stats["rows_per_structure"])
        summaries.append({"ensemble": ensemble, **stats})

    verification_summary = {
        "structures_checked": len(output_files),
        "ensembles": summaries,
    }
    if output_files:
        with pa.ipc.open_file(output_files[0]) as reader:
            verification_summary["first_three_rows"] = reader.read_all().slice(0, 3).to_pylist()
    print(verification_summary)
    verification_summary
    return (verification_summary,)


if __name__ == "__main__":
    app.run()
