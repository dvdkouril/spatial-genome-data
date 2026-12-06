# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "numpy", "pyarrow"]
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
        r"""
        # Xu et al. (2025): single-cell 3D genomes to Arrow

        Convert the **1,815 genome-wide 3D models** in
        [GEO GSE277040](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE277040),
        accompanying **“Three-dimensional genome structures of single mammalian sperm”**
        ([paper DOI](https://doi.org/10.1038/s41467-025-59055-z)), to one Apache Arrow
        IPC file per model for uchimata.

        The 20-kb models comprise human sperm (`HS`, GRCh38), mouse sperm (`BJ`,
        GRCm38), and mouse embryonic stem cells (`ESCO`, GRCm38), reconstructed from
        scHi-C with hickit. The source x, y, z values are copied without scaling or
        centering; their units are not specified in the deposit.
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

    # Convert every structure by default. Set a non-negative integer for a quick trial.
    MAX_STRUCTURES = None

    # Optionally name particular structures (without .3dg.txt.gz), for example:
    # STRUCTURE_NAMES = ["GSM8510907_HS1", "GSM8511255_BJ8001", "GSM8511589_ESCO1009"]
    # MAX_STRUCTURES is applied after this optional selection.
    STRUCTURE_NAMES = None
    DOWNLOAD_WORKERS = 4
    return (
        BASE_DIR,
        DATA_DIR,
        DOWNLOAD_WORKERS,
        MAX_STRUCTURES,
        OUT_DIR,
        STRUCTURE_NAMES,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download the selected structures

        GEO offers an 11.17 GB combined tar archive. Instead, this notebook downloads the
        253 KiB file manifest and then individual `.3dg.txt.gz` files from their GSM sample
        directories. It skips complete cached files and checks downloaded byte counts. The
        full set is **7,325,027,651 bytes (6.82 GiB)**; the 2,136 pairs files, two mcool
        matrices, and combined tar are not downloaded.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size=None):
        """Atomically download a file, retrying errors and reusing complete caches."""
        if destination.exists() and (
            expected_size is None or destination.stat().st_size == expected_size
        ):
            return "cached"

        last_error = None
        for attempt in range(3):
            temporary = destination.with_name(destination.name + ".part")
            try:
                request = Request(
                    url, headers={"User-Agent": "xu-2025-arrow-converter/1.0"}
                )
                with urlopen(request, timeout=120) as response, temporary.open("wb") as out:
                    shutil.copyfileobj(response, out, length=1024 * 1024)
                actual_size = temporary.stat().st_size
                if actual_size == 0:
                    raise OSError("downloaded an empty file")
                if expected_size is not None and actual_size != expected_size:
                    raise OSError(
                        f"expected {expected_size:,} bytes, received {actual_size:,}"
                    )
                os.replace(temporary, destination)
                return "downloaded"
            except OSError as error:
                last_error = error
                if attempt < 2:
                    time.sleep(2**attempt)
            finally:
                temporary.unlink(missing_ok=True)
        raise RuntimeError(f"Could not download {url}: {last_error}") from last_error

    return (download_file,)


@app.cell
def _(DATA_DIR, download_file):
    FILELIST_URL = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE277nnn/"
        "GSE277040/suppl/filelist.txt"
    )
    GEO_SAMPLE_ROOT = "https://ftp.ncbi.nlm.nih.gov/geo/samples"
    manifest_path = DATA_DIR / "filelist.txt"
    manifest_status = download_file(FILELIST_URL, manifest_path)
    print(f"GEO manifest: {manifest_status} ({manifest_path.stat().st_size:,} bytes)")
    return FILELIST_URL, GEO_SAMPLE_ROOT, manifest_path, manifest_status


@app.cell
def _(GEO_SAMPLE_ROOT, manifest_path):
    import csv
    import re

    FAMILY_INFO = {
        "HS": {
            "organism": "Homo sapiens",
            "cell_type": "sperm",
            "genome_assembly": "GRCh38",
        },
        "BJ": {
            "organism": "Mus musculus",
            "cell_type": "sperm",
            "genome_assembly": "GRCm38",
        },
        "ESCO": {
            "organism": "Mus musculus",
            "cell_type": "embryonic stem cell",
            "genome_assembly": "GRCm38",
        },
    }

    def read_structure_manifest(path):
        """Extract model names and official sizes from GEO's tab-separated filelist."""
        entries = []
        with path.open(encoding="utf-8", newline="") as stream:
            header = stream.readline().strip().lstrip("#").split("\t")
            for row in csv.DictReader(stream, fieldnames=header, delimiter="\t"):
                filename = row["Name"]
                if not filename.endswith(".3dg.txt.gz"):
                    continue
                match = re.fullmatch(
                    r"(GSM\d+)_(HS|BJ|ESCO)(\d+)\.3dg\.txt\.gz", filename
                )
                if match is None:
                    raise ValueError(f"Unrecognised structure filename: {filename}")
                sample_id, prefix, model_number = match.groups()
                structure_id = filename.removesuffix(".3dg.txt.gz")
                entries.append(
                    {
                        "structure_id": structure_id,
                        "filename": filename,
                        "sample_id": sample_id,
                        "model_id": f"{prefix}{model_number}",
                        "prefix": prefix,
                        "bytes": int(row["Size"]),
                        "url": (
                            f"{GEO_SAMPLE_ROOT}/{sample_id[:-3]}nnn/{sample_id}/"
                            f"suppl/{filename}"
                        ),
                        **FAMILY_INFO[prefix],
                    }
                )
        if not entries:
            raise ValueError(f"No .3dg.txt.gz structures found in {path}")
        if len({entry["structure_id"] for entry in entries}) != len(entries):
            raise ValueError("Structure names are not unique")
        return entries

    structures = read_structure_manifest(manifest_path)
    return FAMILY_INFO, read_structure_manifest, structures


@app.cell
def _(MAX_STRUCTURES, STRUCTURE_NAMES, structures):
    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    if STRUCTURE_NAMES is None:
        selected_structures = list(structures)
    else:
        if isinstance(STRUCTURE_NAMES, str):
            raise TypeError("STRUCTURE_NAMES must be a list of names, not a string")
        by_name = {entry["structure_id"]: entry for entry in structures}
        missing = [name for name in STRUCTURE_NAMES if name not in by_name]
        if missing:
            raise ValueError(f"Unknown STRUCTURE_NAMES: {missing}")
        selected_structures = [by_name[name] for name in STRUCTURE_NAMES]

    if MAX_STRUCTURES is not None:
        selected_structures = selected_structures[:MAX_STRUCTURES]
    selected_bytes = sum(entry["bytes"] for entry in selected_structures)
    return selected_bytes, selected_structures


@app.cell
def _(mo, selected_bytes, selected_structures, structures):
    from collections import Counter

    available_counts = Counter(entry["prefix"] for entry in structures)
    mo.md(
        f"""
        The manifest contains **{len(structures):,}** structures: 
        **{available_counts['HS']:,} HS**, **{available_counts['BJ']:,} BJ**, and
        **{available_counts['ESCO']:,} ESCO**. This run selected
        **{len(selected_structures):,}**, totaling **{selected_bytes:,} bytes
        ({selected_bytes / 1024**3:.3f} GiB)** to download if not already cached.
        """
    )
    return Counter, available_counts


@app.cell
def _(DATA_DIR, DOWNLOAD_WORKERS, download_file, selected_structures):
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def fetch(entry):
        status = download_file(
            entry["url"], DATA_DIR / entry["filename"], entry["bytes"]
        )
        return {
            "structure": entry["structure_id"],
            "bytes": entry["bytes"],
            "status": status,
        }

    downloads = []
    with ThreadPoolExecutor(max_workers=DOWNLOAD_WORKERS) as pool:
        futures = [pool.submit(fetch, entry) for entry in selected_structures]
        for completed, future in enumerate(as_completed(futures), start=1):
            downloads.append(future.result())
            if completed % 25 == 0 or completed == len(futures):
                print(f"Downloaded or reused {completed:,}/{len(futures):,} structures")
    downloads.sort(key=lambda record: record["structure"])
    return as_completed, downloads, fetch


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert 3DG text to Arrow IPC

        Each headerless, tab-separated source row is `chromosome`, `bin start (bp)`, `x`,
        `y`, `z`. PyArrow parses the gzip stream with explicit types. The output columns are
        reordered to `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). `coord`
        is the published 20-kb bin start, not a bead index; missing beads are not imputed.

        Arrow schema metadata records GEO/sample/model identifiers, source URL, organism,
        cell type, assembly, nominal bin size, and coordinate-unit caveat. Files are written
        atomically with `pyarrow.ipc.new_file`.
        """
    )
    return


@app.cell
def _():
    import numpy as np
    import pyarrow as pa
    import pyarrow.csv as arrow_csv

    SOURCE_COLUMNS = ["chr", "coord", "x", "y", "z"]
    OUTPUT_COLUMNS = ["x", "y", "z", "chr", "coord"]
    OUTPUT_TYPES = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
    }

    def convert_structure(entry, data_dir, out_dir):
        source_path = data_dir / entry["filename"]
        read_options = arrow_csv.ReadOptions(
            column_names=SOURCE_COLUMNS, block_size=1024 * 1024, use_threads=True
        )
        parse_options = arrow_csv.ParseOptions(delimiter="\t")
        convert_options = arrow_csv.ConvertOptions(
            column_types=OUTPUT_TYPES, strings_can_be_null=False
        )
        with pa.input_stream(str(source_path), compression="gzip") as source:
            source_table = arrow_csv.read_csv(
                source,
                read_options=read_options,
                parse_options=parse_options,
                convert_options=convert_options,
            )
        if source_table.num_rows == 0:
            raise ValueError(f"{entry['filename']} contains no beads")
        if any(source_table[name].null_count for name in SOURCE_COLUMNS):
            raise ValueError(f"{entry['filename']} contains missing values")
        for name in ("x", "y", "z"):
            values = source_table[name].combine_chunks().to_numpy(
                zero_copy_only=False
            )
            if not np.isfinite(values).all():
                raise ValueError(f"{entry['filename']} contains non-finite {name}")

        metadata = {
            b"paper_doi": b"10.1038/s41467-025-59055-z",
            b"geo_accession": b"GSE277040",
            b"source_file": entry["filename"].encode(),
            b"source_url": entry["url"].encode(),
            b"structure_id": entry["structure_id"].encode(),
            b"sample_id": entry["sample_id"].encode(),
            b"model_id": entry["model_id"].encode(),
            b"organism": entry["organism"].encode(),
            b"cell_type": entry["cell_type"].encode(),
            b"genome_assembly": entry["genome_assembly"].encode(),
            b"genomic_bin_size_bp": b"20000",
            b"coord": b"published genomic start position of each nominal 20-kb bin, in bp",
            b"coordinate_units": b"unspecified in source; x, y, z copied unchanged",
        }
        schema = pa.schema(
            [
                pa.field(name, OUTPUT_TYPES[name], nullable=False)
                for name in OUTPUT_COLUMNS
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [source_table[name] for name in OUTPUT_COLUMNS], schema=schema
        )
        destination = out_dir / f"{entry['structure_id']}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            **entry,
            "rows": table.num_rows,
            "arrow_file": destination,
            "arrow_bytes": destination.stat().st_size,
        }

    return OUTPUT_COLUMNS, OUTPUT_TYPES, SOURCE_COLUMNS, arrow_csv, convert_structure, np, pa


@app.cell
def _(DATA_DIR, OUT_DIR, convert_structure, selected_structures):
    conversions = []
    for index, entry in enumerate(selected_structures, start=1):
        conversions.append(convert_structure(entry, DATA_DIR, OUT_DIR))
        if index % 25 == 0 or index == len(selected_structures):
            print(f"Converted {index:,}/{len(selected_structures):,} structures")
    return (conversions,)


@app.cell
def _(conversions, mo):
    mo.vstack(
        [
            mo.md(
                f"Converted **{len(conversions):,}** models containing "
                f"**{sum(record['rows'] for record in conversions):,}** beads."
            ),
            mo.ui.table(
                [
                    {
                        "structure": record["structure_id"],
                        "sample": record["sample_id"],
                        "assembly": record["genome_assembly"],
                        "rows": record["rows"],
                        "arrow_bytes": record["arrow_bytes"],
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

        Read each Arrow file back, check its schema, row count, metadata, and finite
        coordinates, and report genomic and coordinate ranges. The `coord` grid check is
        descriptive: a non-zero value would flag starts not aligned to the nominal 20-kb
        grid rather than silently changing them.
        """
    )
    return


@app.cell
def _(OUTPUT_COLUMNS, OUTPUT_TYPES, conversions, np, pa):
    import pyarrow.compute as pc

    validation = []
    preview_rows = []
    for record in conversions:
        path = record["arrow_file"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        if table.column_names != OUTPUT_COLUMNS:
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        for name in OUTPUT_COLUMNS:
            if table.schema.field(name).type != OUTPUT_TYPES[name]:
                raise TypeError(f"{path.name}: wrong type for {name}")
        if table.num_rows != record["rows"] or table.num_rows == 0:
            raise ValueError(f"{path.name}: wrong or empty row count")
        if table.schema.metadata[b"genome_assembly"].decode() != record["genome_assembly"]:
            raise ValueError(f"{path.name}: assembly metadata mismatch")
        if table["chr"].null_count or table["coord"].null_count:
            raise ValueError(f"{path.name}: missing genomic annotation")

        ranges = {}
        for name in ("x", "y", "z"):
            values = table[name].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {name} after writing")
            ranges[name] = (float(values.min()), float(values.max()))
        positions = table["coord"].to_numpy(zero_copy_only=False)
        if (positions < 0).any():
            raise ValueError(f"{path.name}: negative genomic start")
        chromosomes = sorted(pc.unique(table["chr"]).to_pylist())
        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "chromosomes": len(chromosomes),
                "coord_min": int(positions.min()),
                "coord_max": int(positions.max()),
                "off_20kb_grid": int(np.count_nonzero(positions % 20_000)),
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
            }
        )
        if not preview_rows:
            preview_rows = table.slice(0, 5).to_pylist()
    return pc, preview_rows, validation


@app.cell
def _(mo, preview_rows, validation):
    mo.vstack(
        [
            mo.md(f"Validated **{len(validation):,}** Arrow files."),
            mo.ui.table(validation),
            mo.md("First five rows of the first converted structure:"),
            mo.ui.table(preview_rows),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
