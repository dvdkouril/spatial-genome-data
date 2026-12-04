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

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        """
        # Single-molecule chromosome V traces → Arrow

        Convert the 3D chromatin traces deposited with Pulido-Barrera *et al.*,
        **“Single-molecule chromatin tracing reveals a diversity of megabase
        heterochromatin domains”** (*Nature Structural & Molecular Biology*, 2026,
        [10.1038/s41594-026-01895-4](https://doi.org/10.1038/s41594-026-01895-4)).
        The source is the authors'
        [Chromosome-domains repository](https://github.com/dcpb0/Chromosome-domains).

        Each MATLAB `Chr` element is one single-cell chromosome trace with up to 30
        ordered loci. One Arrow IPC file is written per trace with at least one
        measured locus. Coordinates remain in the deposited micrometre units.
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

    # Set to a small positive integer for a trial; None converts every nonempty trace.
    MAX_STRUCTURES = None

    # Immutable URLs and checksums make the historical WT recovery reproducible.
    SOURCE_FILES = (
        {
            "key": "wt",
            "genotype": "wild type (N2)",
            "path": "Data/WT_AllAges.mat",
            "url": "https://raw.githubusercontent.com/dcpb0/Chromosome-domains/"
            "f4a73699a1b1f32031a00c68f8e77836b19e64e4/WT_AllAges.mat",
            "bytes": 2_435_732,
            "sha256": "ff441f8ff58ec522bd781c7d9119bf5002fcb57c13a8d0d6647aa43ba87e6f32",
        },
        {
            "key": "dpy28",
            "genotype": "dpy-28 condensin-I mutant",
            "path": "Data/dpy28_Allages.mat",
            "url": "https://raw.githubusercontent.com/dcpb0/Chromosome-domains/"
            "93fcde1f5e06a55234fa8f53bb0e25d19257e2d8/Data/dpy28_Allages.mat",
            "bytes": 1_765_539,
            "sha256": "cae3d8d75ae2c3baf95d4505a86b8be816f939749cc0dbfffe3b14a9b5eeba15",
        },
        {
            "key": "met2set25",
            "genotype": "met-2; set-25 H3K9-methylation mutant",
            "path": "Data/met2set25_Allages.mat",
            "url": "https://raw.githubusercontent.com/dcpb0/Chromosome-domains/"
            "93fcde1f5e06a55234fa8f53bb0e25d19257e2d8/Data/met2set25_Allages.mat",
            "bytes": 1_916_430,
            "sha256": "7b24c7ca018a655b8d9f3df45b8f04d1719d048837b0b7c7142b706177a854b0",
        },
    )
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR, SOURCE_FILES


@app.cell
def _(mo):
    mo.md(
        """
        ## Download the three MAT files

        The complete download is 6,117,701 bytes (5.84 MiB). Files are cached below
        `data/` and checked against their expected sizes and SHA-256 hashes.

        **Wild-type provenance:** the current `Data/WT_AllAges.mat` on the repository's
        default branch is only a two-byte placeholder. However, the history immediately
        before its replacement contains the valid 2,435,732-byte WT dataset. The notebook
        retrieves that file at immutable commit `f4a7369`, rather than silently
        omitting WT. The two mutant files come from immutable commit `93fcde1`.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os as _os
    import shutil
    from urllib.request import Request, urlopen

    def download_source(source):
        destination = source["local_path"]
        if destination.exists():
            if destination.stat().st_size != source["bytes"]:
                raise ValueError(
                    f"Cached {destination} has the wrong size; delete it and rerun"
                )
            digest = hashlib.sha256(destination.read_bytes()).hexdigest()
            if digest != source["sha256"]:
                raise ValueError(f"Cached {destination} has the wrong SHA-256")
            return "cached"

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".part")
        request = Request(
            source["url"], headers={"User-Agent": "chromosome-domains-arrow/1.0"}
        )
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024**2)
            if temporary.stat().st_size != source["bytes"]:
                raise IOError(f"Incomplete download: {source['path']}")
            digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
            if digest != source["sha256"]:
                raise IOError(f"SHA-256 mismatch after downloading {source['path']}")
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_source,)


@app.cell
def _(DATA_DIR, SOURCE_FILES, download_source, mo):
    downloaded_sources = []
    download_status = []
    for _source in SOURCE_FILES:
        local_source = {**_source, "local_path": DATA_DIR / _source["path"]}
        status = download_source(local_source)
        downloaded_sources.append(local_source)
        download_status.append(
            {
                "genotype": _source["genotype"],
                "file": _source["path"],
                "bytes": _source["bytes"],
                "status": status,
            }
        )
        print(f"{status}: {_source['path']} ({_source['bytes']:,} bytes)")
    mo.ui.table(download_status)
    return (downloaded_sources,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Read `Chr` and apply the detection mask

        SciPy reads these MATLAB v5 files without MATLAB. Each record has 30-element
        `x`, `y`, `z` and `r` arrays plus `Age` and `TraceName`. Only loci with `r == 1`
        are measurements; all `r == 0` entries are discarded, whether their stored
        coordinates are zero or not. Records with no detected loci have no 3D structure
        and are skipped. The original zero-based locus positions are retained.

        The coordinates are **not scaled again**. The authors'
        `TV_generate_matrices_NEW.m` multiplies x/y pixels by 0.11 and z pixels by 0.2
        before assigning `Chr`; the deposited values are therefore already micrometres.
        """
    )
    return


@app.cell
def _(downloaded_sources, mo):
    import numpy as np
    from scipy.io import loadmat

    def read_structures(source):
        mat = loadmat(
            source["local_path"], squeeze_me=True, struct_as_record=False
        )
        if "Chr" not in mat:
            raise ValueError(f"No Chr variable in {source['path']}")
        models = np.atleast_1d(mat["Chr"])
        structures = []
        empty_records = 0
        detected_rows = 0

        for model_index, model in enumerate(models):
            xyz = np.column_stack(
                [np.asarray(getattr(model, axis)).reshape(-1) for axis in "xyz"]
            )
            detection = np.asarray(model.r).reshape(-1)
            if xyz.shape != (30, 3) or detection.shape != (30,):
                raise ValueError(
                    f"Unexpected array shape at model {model_index} in {source['path']}"
                )
            if not np.isin(detection, [0, 1]).all():
                raise ValueError(f"Detection mask is not binary in {source['path']}")
            if not np.isfinite(xyz).all():
                raise ValueError(f"Non-finite source coordinate in {source['path']}")

            measured = detection == 1
            if not measured.any():
                empty_records += 1
                continue
            structures.append(
                {
                    "source": source,
                    "model_index": model_index,
                    "xyz": np.asarray(xyz[measured], dtype=np.float64),
                    "locus_index": np.flatnonzero(measured).astype(np.int64),
                    "age": int(np.asarray(model.Age).item()),
                    "trace_name": str(model.TraceName),
                }
            )
            detected_rows += int(measured.sum())

        inventory = {
            "genotype": source["genotype"],
            "source_records": len(models),
            "empty_records_skipped": empty_records,
            "nonempty_structures": len(structures),
            "detected_loci": detected_rows,
        }
        return structures, inventory

    available_structures = []
    source_inventory = []
    for _source in downloaded_sources:
        structures, inventory = read_structures(_source)
        available_structures.extend(structures)
        source_inventory.append(inventory)
        print(inventory)
    mo.ui.table(source_inventory)
    return available_structures, np, source_inventory


@app.cell
def _(mo):
    mo.md(
        """
        ## Arrow schema and genomic mapping

        Each output has `x`, `y`, `z` (`float64`), `chr` (`string`, always `chrV`),
        and `locus_index` (`int64`, zero-based in the deposited 30-locus arrays).
        Age, genotype, source trace, source model index, and units are stored as Arrow
        schema metadata; output filenames are `<genotype>_<zero-based model index>.arrow`.

        `coord` is deliberately **omitted**. The paper identifies chromosome V, interval
        approximately 18–21 Mb, and 100-kb tracing resolution, but that is not a precise
        mapping for all 30 array positions. The missing probe table
        `30reg_Probes_startends2829_40_Ce10.txt` contains the required starts/ends.
        The available 40-value axis is used after analysis-specific subsetting and
        exclusions, so zipping it directly to these arrays would invent positions.
        """
    )
    return


@app.cell
def _(OUT_DIR):
    import os as _os
    import pyarrow as pa

    def write_structure(record):
        source = record["source"]
        xyz = record["xyz"]
        n_rows = xyz.shape[0]
        metadata = {
            b"paper_doi": b"10.1038/s41594-026-01895-4",
            b"source_repository": b"https://github.com/dcpb0/Chromosome-domains",
            b"source_url": source["url"].encode(),
            b"source_file": source["path"].encode(),
            b"source_sha256": source["sha256"].encode(),
            b"genotype": source["genotype"].encode(),
            b"model_index": str(record["model_index"]).encode(),
            b"model_index_base": b"zero-based Chr array index",
            b"age_cell_stage": str(record["age"]).encode(),
            b"trace_name": record["trace_name"].encode(),
            b"coordinate_units": b"micrometres; already scaled by source MATLAB pipeline",
            b"genome_assembly": b"ce11",
            b"locus_index": b"zero-based index in original 30-element coordinate arrays",
            b"detection_filter": b"only source r == 1 loci retained",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("locus_index", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, axis], type=pa.float64()) for axis in range(3)
            ]
            + [
                pa.array(["chrV"] * n_rows, type=pa.string()),
                pa.array(record["locus_index"], type=pa.int64()),
            ],
            schema=schema,
        )
        destination = OUT_DIR / f"{source['key']}_{record['model_index']:06d}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "path": destination,
            "key": source["key"],
            "genotype": source["genotype"],
            "rows": n_rows,
            "model_index": record["model_index"],
            "age": record["age"],
            "trace_name": record["trace_name"],
        }

    return pa, write_structure


@app.cell
def _(MAX_STRUCTURES, available_structures, write_structure):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_structures = available_structures[:MAX_STRUCTURES]
    conversions = []
    total = len(selected_structures)
    for number, record in enumerate(selected_structures, start=1):
        conversions.append(write_structure(record))
        if number == 1 or number % 1000 == 0 or number == total:
            print(f"Wrote {number:,} of {total:,} selected Arrow files")
    print(
        f"Available: {len(available_structures):,} nonempty structures; "
        f"converted in this run: {total:,}"
    )
    return conversions, selected_structures


@app.cell
def _(mo):
    mo.md(
        """
        ## Validate the Arrow IPC files

        Read the selected files back, check column types and metadata, and calculate
        coordinate ranges and the distribution of detected loci per structure.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    per_genotype = {}
    preview_rows = []
    seen_genotypes = set()
    first_schema = None

    for result in conversions:
        path = result["path"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        if first_schema is None:
            first_schema = str(table.schema)
        if table.num_rows != result["rows"]:
            raise ValueError(f"Row count changed while writing {path.name}")
        expected_types = {
            "x": pa.float64(),
            "y": pa.float64(),
            "z": pa.float64(),
            "chr": pa.string(),
            "locus_index": pa.int64(),
        }
        for name, expected_type in expected_types.items():
            if table.schema.field(name).type != expected_type:
                raise TypeError(f"{path.name}: wrong type for {name}")
        if "coord" in table.column_names:
            raise ValueError(f"{path.name}: coord must remain unknown")
        metadata = table.schema.metadata or {}
        expected_metadata = {
            "genotype": result["genotype"],
            "model_index": str(result["model_index"]),
            "age_cell_stage": str(result["age"]),
            "trace_name": result["trace_name"],
        }
        for key, expected_value in expected_metadata.items():
            if metadata.get(key.encode()) != expected_value.encode():
                raise ValueError(f"{path.name}: incorrect {key} metadata")
        if set(table["chr"].to_pylist()) != {"chrV"}:
            raise ValueError(f"{path.name}: unexpected chromosome")
        locus_indices = np.asarray(table["locus_index"].to_numpy())
        if (
            (locus_indices < 0).any()
            or (locus_indices >= 30).any()
            or np.any(np.diff(locus_indices) <= 0)
        ):
            raise ValueError(f"{path.name}: invalid original locus indices")

        stats = per_genotype.setdefault(
            result["genotype"],
            {
                "files": 0,
                "rows": 0,
                "row_counts": [],
                "minimum": np.full(3, np.inf),
                "maximum": np.full(3, -np.inf),
            },
        )
        stats["files"] += 1
        stats["rows"] += table.num_rows
        stats["row_counts"].append(table.num_rows)
        xyz = np.column_stack(
            [
                np.asarray(table[axis].to_numpy(zero_copy_only=False))
                for axis in "xyz"
            ]
        )
        if not np.isfinite(xyz).all():
            raise ValueError(f"{path.name}: non-finite Arrow coordinate")
        stats["minimum"] = np.minimum(stats["minimum"], xyz.min(axis=0))
        stats["maximum"] = np.maximum(stats["maximum"], xyz.max(axis=0))

        if result["genotype"] not in seen_genotypes:
            seen_genotypes.add(result["genotype"])
            for row in table.slice(0, 3).to_pylist():
                preview_rows.append(
                    {
                        "file": path.name,
                        "age": result["age"],
                        **row,
                    }
                )

    validation = []
    for genotype, stats in per_genotype.items():
        counts = np.asarray(stats["row_counts"])
        row = {
            "genotype": genotype,
            "files": stats["files"],
            "rows": stats["rows"],
            "loci_per_structure_min_median_max": (
                f"{counts.min()} / {np.median(counts):g} / {counts.max()}"
            ),
            "x_range_um": (float(stats["minimum"][0]), float(stats["maximum"][0])),
            "y_range_um": (float(stats["minimum"][1]), float(stats["maximum"][1])),
            "z_range_um": (float(stats["minimum"][2]), float(stats["maximum"][2])),
        }
        validation.append(row)
        print(row)
    if validation:
        overall_min = [
            min(row[f"{axis}_range_um"][0] for row in validation) for axis in "xyz"
        ]
        overall_max = [
            max(row[f"{axis}_range_um"][1] for row in validation) for axis in "xyz"
        ]
        print(f"Overall x/y/z minima (um): {overall_min}")
        print(f"Overall x/y/z maxima (um): {overall_max}")
    print(f"Validated {sum(row['files'] for row in validation):,} Arrow files")
    return first_schema, preview_rows, validation


@app.cell
def _(conversions, first_schema, mo, preview_rows, validation):
    if not conversions:
        output = mo.md("No structures selected. Set `MAX_STRUCTURES` above.")
    else:
        output = mo.vstack(
            [
                mo.md(
                    f"Validated **{sum(row['files'] for row in validation):,} structures** "
                    f"and **{sum(row['rows'] for row in validation):,} detected loci**. "
                    "Ranges below are min–max in micrometres; loci per structure are "
                    "min / median / max."
                ),
                mo.ui.table(validation),
                mo.md("Example rows (up to three from the first structure per genotype):"),
                mo.ui.table(preview_rows),
                mo.md("First output schema:\n\n```text\n" + first_schema + "\n```"),
            ]
        )
    output
    return


if __name__ == "__main__":
    app.run()
