# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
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
    mo.md(r"""
    # Meng et al. (2021): Si-C genome structures to Arrow

    Convert the 3D genome replicas in
    [TheMengLab/Si-C_3D_structure](https://github.com/TheMengLab/Si-C_3D_structure),
    accompanying **“Si-C is a method for inferring super-resolution intact genome
    structure from single-cell Hi-C data”**
    ([DOI: 10.1038/s41467-021-24662-z](https://doi.org/10.1038/s41467-021-24662-z)).
    The models represent eight G1-phase haploid mouse embryonic stem cells.

    One Arrow IPC file is written per deposited structure. Coordinates are copied
    unchanged; their units are not specified in the repository. Each row is one
    chromatin bead, with its chromosome and genomic start coordinate in bp.
    """)


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    SOURCE_DIR = DATA_DIR / "source"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Set to a small positive integer for a trial; None converts all 498 structures.
    MAX_STRUCTURES = None
    return DATA_DIR, MAX_STRUCTURES, OUT_DIR, SOURCE_DIR


@app.cell
def _():
    # Pin both the API inventory and raw downloads to the deposit's only commit.
    COMMIT = "b848c3152b06e1dbf5c773f2b6fd4c2348e83821"
    REPOSITORY = "https://github.com/TheMengLab/Si-C_3D_structure"
    RAW_BASE = (
        "https://raw.githubusercontent.com/TheMengLab/"
        f"Si-C_3D_structure/{COMMIT}/"
    )
    TREE_URL = (
        "https://api.github.com/repos/TheMengLab/Si-C_3D_structure/"
        f"git/trees/{COMMIT}?recursive=1"
    )
    USER_AGENT = "meng-2021-sic-arrow-converter/1.0"

    # This order is used by the Si-C source code (modeling/chrlenlist.dat).
    CHROMOSOMES = {code: f"chr{index}" for index, code in enumerate(
        "abcdefghijklmnopqrst", start=1
    )}
    CHROMOSOMES["t"] = "chrX"

    # Rounded mm10 lengths published with the Si-C source code, in chromosome order.
    # They also determine the expected number of bins in every deposited model.
    CHROMOSOME_LENGTHS = {
        "chr1": 195472000,
        "chr2": 182113250,
        "chr3": 160039700,
        "chr4": 156508150,
        "chr5": 151834700,
        "chr6": 149736550,
        "chr7": 145441500,
        "chr8": 129401250,
        "chr9": 124595150,
        "chr10": 130695000,
        "chr11": 122082550,
        "chr12": 120129050,
        "chr13": 120421650,
        "chr14": 124902250,
        "chr15": 104043700,
        "chr16": 98207800,
        "chr17": 94987300,
        "chr18": 90702650,
        "chr19": 61431600,
        "chrX": 171031300,
    }
    return (
        CHROMOSOMES,
        CHROMOSOME_LENGTHS,
        COMMIT,
        RAW_BASE,
        REPOSITORY,
        TREE_URL,
        USER_AGENT,
    )


@app.cell
def _(COMMIT, DATA_DIR, OUT_DIR, mo):
    mo.md(
        f"""
        ## Local folders and run limit

        Downloads are cached below `{DATA_DIR.name}/source/`; complete files are reused.
        Outputs go to `{OUT_DIR.name}/`. Neither folder is part of the pull request.
        Requests are pinned to commit `{COMMIT[:12]}` so a later repository change cannot
        silently alter a run.
        """
    )


@app.cell
def _():
    import json
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def request_bytes(url, user_agent, timeout=60):
        request = Request(
            url,
            headers={"User-Agent": user_agent, "Accept": "application/vnd.github+json"},
        )
        with urlopen(request, timeout=timeout) as response:
            return response.read()

    def load_inventory(data_dir, tree_url, commit, user_agent):
        """Use the cached immutable Git tree, or download it on the first run."""
        cache = data_dir / "github-tree.json"
        if cache.exists():
            inventory = json.loads(cache.read_text(encoding="utf-8"))
        else:
            inventory = json.loads(request_bytes(tree_url, user_agent))
            temporary = cache.with_suffix(".json.part")
            temporary.write_text(json.dumps(inventory), encoding="utf-8")
            os.replace(temporary, cache)
        if inventory.get("sha") != commit or inventory.get("truncated"):
            raise ValueError("GitHub returned an unexpected or truncated repository tree")
        return inventory

    def download_file(url, destination, expected_size, user_agent):
        """Download one source atomically and verify its byte count."""
        if destination.exists():
            if destination.stat().st_size == expected_size:
                return "cached"
            destination.unlink()

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".part")
        for attempt in range(3):
            try:
                request = Request(url, headers={"User-Agent": user_agent})
                with urlopen(request, timeout=180) as response, temporary.open("wb") as sink:
                    shutil.copyfileobj(response, sink, length=1024 * 1024)
                actual_size = temporary.stat().st_size
                if actual_size != expected_size:
                    raise ValueError(
                        f"{destination.name}: got {actual_size} bytes, "
                        f"expected {expected_size}"
                    )
                os.replace(temporary, destination)
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        raise AssertionError("unreachable")

    return download_file, load_inventory


@app.cell
def _(
    CHROMOSOMES,
    COMMIT,
    DATA_DIR,
    MAX_STRUCTURES,
    RAW_BASE,
    TREE_URL,
    USER_AGENT,
    load_inventory,
):
    import re
    from collections import Counter
    from urllib.parse import quote

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    inventory = load_inventory(DATA_DIR, TREE_URL, COMMIT, USER_AGENT)
    pattern = re.compile(r"cell(\d+)/(\d+)kb/conf_replica(\d+)\.(pdb|tar\.gz)")
    structures = []
    for entry in inventory["tree"]:
        match = pattern.fullmatch(entry["path"])
        if match is None or entry["type"] != "blob":
            continue
        cell, resolution_kb, replica, extension = match.groups()
        resolution_bp = int(resolution_kb) * 1000
        name = f"cell{cell}_{resolution_kb}kb_conf_replica{replica}"
        structures.append(
            {
                "path": entry["path"],
                "size": entry["size"],
                "sha": entry["sha"],
                "url": RAW_BASE + quote(entry["path"]),
                "name": name,
                "cell": int(cell),
                "resolution_kb": int(resolution_kb),
                "resolution_bp": resolution_bp,
                "replica": int(replica),
                "format": extension,
                "source_archive": extension == "tar.gz",
            }
        )

    structures.sort(key=lambda row: (
        row["cell"], row["resolution_kb"], row["replica"]
    ))
    all_structures = structures
    selected_structures = (
        structures if MAX_STRUCTURES is None else structures[:MAX_STRUCTURES]
    )
    resolution_counts = dict(sorted(Counter(
        row["resolution_kb"] for row in all_structures
    ).items()))
    expected_counts = {
        **{resolution: 18 for resolution in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024)},
        **{resolution: 20 for resolution in (20, 40, 80, 160, 320, 640, 1280)},
        10: 160,
    }
    if len(all_structures) != 498 or resolution_counts != expected_counts:
        raise ValueError(f"Unexpected deposit inventory: {resolution_counts}")
    if len({row["name"] for row in all_structures}) != len(all_structures):
        raise ValueError("Output names are not unique")
    if set(CHROMOSOMES) != set("abcdefghijklmnopqrst"):
        raise ValueError("Unexpected chromosome-code mapping")

    total_download_bytes = sum(row["size"] for row in selected_structures)
    return all_structures, selected_structures, total_download_bytes


@app.cell
def _(
    MAX_STRUCTURES,
    all_structures,
    mo,
    selected_structures,
    total_download_bytes,
):
    mo.md(
        f"""
        ## Inventory and download

        The deposit contains **{len(all_structures)} structures**: 462 plain PDB-like
        files and 36 tar-gzip archives. This run selected **{len(selected_structures)}**
        (`MAX_STRUCTURES={MAX_STRUCTURES!r}`), whose cached/downloaded source size is
        **{total_download_bytes / 1e9:.3f} GB**. A full run is 4.985 GB; allow additional
        disk space for the Arrow outputs.
        """
    )


@app.cell
def _(SOURCE_DIR, USER_AGENT, download_file, selected_structures):
    downloads = []
    for _model in selected_structures:
        source_path = SOURCE_DIR / _model["path"]
        status = download_file(
            _model["url"], source_path, _model["size"], USER_AGENT
        )
        _model["local_path"] = source_path
        downloads.append({"structure": _model["name"], "status": status})
        print(f"{status:10s} {_model['path']} ({_model['size']:,} bytes)", flush=True)
    print(f"Ready: {len(downloads)} source files", flush=True)


@app.cell
def _(mo):
    mo.md(r"""
    ## Parse and convert the PDB-like rows

    Every source row encodes `ATOM serial C chromosome_code bin_index x y z`.
    The chromosome code occupies the nominal PDB residue-name field. Large overflowing
    serials, bin indices, and coordinates are not always space-delimited (for example,
    `a100000` or `-23.257-100.553`), so an anchored row grammar is used instead of
    fixed-width positions or simple whitespace splitting. The serial is genome-wide
    but wraps from 999,999 to 0 in high-resolution models; bin indices restart at one
    on every chromosome and do not wrap.

    Codes `a`–`s` are mapped to `chr1`–`chr19`, and `t` to `chrX`, following the Si-C
    source code's chromosome ordering. `coord = (bin_index - 1) × resolution_bp`.
    For example, bin 1 at 10 kb starts at 0 and bin 2 starts at 10,000. Per-chromosome
    counts are checked against the rounded mm10 lengths supplied with the Si-C code,
    using its `floor(length / resolution) + 1` terminal-bin convention.

    Arrow files are streamed in record batches, then renamed atomically. Each file has
    exactly `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64). Cell, replica,
    resolution, source path, assembly interpretation, and coordinate-unit caveat are
    retained as schema metadata. Archives are read without extracting their members.
    """)


@app.cell
def _(CHROMOSOMES, CHROMOSOME_LENGTHS, COMMIT, OUT_DIR, REPOSITORY):
    import io
    import os as _os
    import re as _row_re
    import tarfile
    from contextlib import contextmanager

    import numpy as np
    import pyarrow as pa

    BATCH_SIZE = 131072
    ATOM_ROW = _row_re.compile(
        r"ATOM\s*(\d+)\s+C\s+([a-t])\s*(\d+)\s*"
        r"([+-]?\d+\.\d{3})\s*"
        r"([+-]?\d+\.\d{3})\s*"
        r"([+-]?\d+\.\d{3})\s*"
    )

    @contextmanager
    def open_source(model):
        source_path = model["local_path"]
        if not model["source_archive"]:
            with source_path.open("rt", encoding="ascii", newline="") as stream:
                yield stream
            return

        with tarfile.open(source_path, mode="r:gz") as archive:
            members = [member for member in archive if member.isfile()]
            if len(members) != 1 or not members[0].name.endswith(".pdb"):
                raise ValueError(
                    f"{model['path']}: expected exactly one PDB member, got "
                    f"{[member.name for member in members]}"
                )
            extracted = archive.extractfile(members[0])
            if extracted is None:
                raise ValueError(f"Cannot read {members[0].name}")
            with io.TextIOWrapper(extracted, encoding="ascii", newline="") as stream:
                yield stream

    def make_schema(model):
        metadata = {
            "paper_doi": "10.1038/s41467-021-24662-z",
            "source_repository": REPOSITORY,
            "source_commit": COMMIT,
            "source_path": model["path"],
            "source_git_blob_sha": model["sha"],
            "cell_id": f"cell{model['cell']}",
            "model_id": f"conf_replica{model['replica']}",
            "replica": str(model["replica"]),
            "resolution_bp": str(model["resolution_bp"]),
            "resolution_kb": str(model["resolution_kb"]),
            "genome_assembly": "mm10; inferred from Si-C chromosome lengths and bin counts",
            "chromosome_mapping": "a-s=chr1-chr19, t=chrX",
            "coord_definition": "zero-based genomic bin start: (source_bin_index - 1) * resolution_bp",
            "coordinate_units": "unspecified in source deposit; x/y/z copied verbatim",
        }
        return pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )

    def convert_structure(model):
        schema = make_schema(model)
        destination = OUT_DIR / f"{model['name']}.arrow"
        temporary = destination.with_suffix(".arrow.part")
        x_values = np.empty(BATCH_SIZE, dtype=np.float64)
        y_values = np.empty(BATCH_SIZE, dtype=np.float64)
        z_values = np.empty(BATCH_SIZE, dtype=np.float64)
        coord_values = np.empty(BATCH_SIZE, dtype=np.int64)
        chr_values = []
        batch_length = 0
        row_count = 0
        last_residue = {}
        seen_chromosomes = []
        minima = np.full(3, np.inf)
        maxima = np.full(3, -np.inf)

        def write_batch(writer):
            nonlocal batch_length, minima, maxima
            if batch_length == 0:
                return
            xyz = (x_values[:batch_length], y_values[:batch_length], z_values[:batch_length])
            for axis, values in enumerate(xyz):
                if not np.isfinite(values).all():
                    raise ValueError(f"{model['path']}: non-finite coordinate")
                minima[axis] = min(minima[axis], float(values.min()))
                maxima[axis] = max(maxima[axis], float(values.max()))
            arrays = [
                pa.array(values) for values in xyz
            ] + [
                pa.array(chr_values, type=pa.string()),
                pa.array(coord_values[:batch_length], type=pa.int64()),
            ]
            writer.write_batch(pa.RecordBatch.from_arrays(arrays, schema=schema))
            chr_values.clear()
            batch_length = 0

        try:
            with pa.ipc.new_file(str(temporary), schema) as writer:
                with open_source(model) as stream:
                    for line_number, line in enumerate(stream, start=1):
                        match = ATOM_ROW.fullmatch(line)
                        if match is None:
                            raise ValueError(
                                f"{model['path']}:{line_number}: unexpected row {line!r}"
                            )
                        if int(match[1]) != line_number % 1_000_000:
                            raise ValueError(
                                f"{model['path']}:{line_number}: unexpected atom serial"
                            )
                        code = match[2]
                        if code not in CHROMOSOMES:
                            raise ValueError(
                                f"{model['path']}:{line_number}: unknown chromosome {code!r}"
                            )
                        chromosome = CHROMOSOMES[code]
                        residue = int(match[3])
                        expected_residue = last_residue.get(code, 0) + 1
                        if residue != expected_residue:
                            raise ValueError(
                                f"{model['path']}:{line_number}: {code} bin {residue}, "
                                f"expected {expected_residue}"
                            )
                        if code not in last_residue:
                            if seen_chromosomes and code <= seen_chromosomes[-1]:
                                raise ValueError("Chromosome groups are out of order")
                            seen_chromosomes.append(code)
                        last_residue[code] = residue

                        x_values[batch_length] = float(match[4])
                        y_values[batch_length] = float(match[5])
                        z_values[batch_length] = float(match[6])
                        coord_values[batch_length] = (residue - 1) * model["resolution_bp"]
                        chr_values.append(chromosome)
                        batch_length += 1
                        row_count += 1
                        if batch_length == BATCH_SIZE:
                            write_batch(writer)
                write_batch(writer)

            if seen_chromosomes != list(CHROMOSOMES):
                raise ValueError(
                    f"{model['path']}: incomplete or misordered chromosome set: "
                    f"{seen_chromosomes}"
                )
            for code, chromosome in CHROMOSOMES.items():
                expected_count = CHROMOSOME_LENGTHS[chromosome] // model["resolution_bp"] + 1
                if last_residue[code] != expected_count:
                    raise ValueError(
                        f"{model['path']}: {chromosome} has {last_residue[code]} bins, "
                        f"expected {expected_count}"
                    )
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

        return {
            "file": destination.name,
            "rows": row_count,
            "bytes": destination.stat().st_size,
            "cell": model["cell"],
            "resolution_kb": model["resolution_kb"],
            "replica": model["replica"],
            "x_min": float(minima[0]),
            "x_max": float(maxima[0]),
            "y_min": float(minima[1]),
            "y_max": float(maxima[1]),
            "z_min": float(minima[2]),
            "z_max": float(maxima[2]),
        }

    return convert_structure, np, pa


@app.cell
def _(convert_structure, selected_structures):
    conversions = []
    for index, _model in enumerate(selected_structures, start=1):
        print(
            f"Converting {index}/{len(selected_structures)}: {_model['name']}",
            flush=True,
        )
        conversions.append(convert_structure(_model))
    print(f"Wrote {len(conversions)} Arrow files", flush=True)
    return (conversions,)


@app.cell
def _(conversions, mo):
    preview_records = conversions if len(conversions) <= 30 else conversions[:10] + conversions[-10:]
    mo.vstack(
        [
            mo.md(
                f"Converted **{len(conversions)} structures** containing "
                f"**{sum(row['rows'] for row in conversions):,} beads**. "
                + ("The table shows the first and last ten outputs." if len(conversions) > 30 else "")
            ),
            mo.ui.table(preview_records),
        ]
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Validate the Arrow output

    Read every result back with `pyarrow.ipc.open_file`, check column types, metadata,
    row counts, finite coordinates, and coordinate ranges. A few published rows are
    displayed at the end for an easy spot check.
    """)


@app.cell
def _(OUT_DIR, conversions, np, pa, selected_structures):
    validation = []
    for _model, expected in zip(selected_structures, conversions, strict=True):
        arrow_path = expected["file"]
        output_path = OUT_DIR / arrow_path
        minima = np.full(3, np.inf)
        maxima = np.full(3, -np.inf)
        with pa.ipc.open_file(output_path) as _reader:
            schema = _reader.schema
            if schema.names != ["x", "y", "z", "chr", "coord"]:
                raise ValueError(f"{arrow_path}: wrong columns {schema.names}")
            expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
            if schema.types != expected_types:
                raise TypeError(f"{arrow_path}: wrong types {schema.types}")
            if _reader.num_record_batches == 0 or schema.metadata[b"source_path"].decode() != _model["path"]:
                raise ValueError(f"{arrow_path}: empty file or wrong provenance")
            actual_rows = 0
            for batch_index in range(_reader.num_record_batches):
                batch = _reader.get_batch(batch_index)
                actual_rows += batch.num_rows
                for axis, column in enumerate(("x", "y", "z")):
                    values = batch.column(column).to_numpy(zero_copy_only=False)
                    if not np.isfinite(values).all():
                        raise ValueError(f"{arrow_path}: non-finite {column}")
                    minima[axis] = min(minima[axis], float(values.min()))
                    maxima[axis] = max(maxima[axis], float(values.max()))
                starts = batch.column("coord").to_numpy(zero_copy_only=False)
                if (starts < 0).any() or (starts % _model["resolution_bp"] != 0).any():
                    raise ValueError(f"{arrow_path}: invalid genomic starts")
            if actual_rows != expected["rows"]:
                raise ValueError(f"{arrow_path}: row count changed")
            for axis, column in enumerate(("x", "y", "z")):
                if not (
                    minima[axis] == expected[f"{column}_min"]
                    and maxima[axis] == expected[f"{column}_max"]
                ):
                    raise ValueError(f"{arrow_path}: {column} range changed")
        validation.append(
            {
                "file": arrow_path,
                "rows": expected["rows"],
                "x_range": [float(minima[0]), float(maxima[0])],
                "y_range": [float(minima[1]), float(maxima[1])],
                "z_range": [float(minima[2]), float(maxima[2])],
            }
        )
    print(f"Validated {len(validation)} Arrow IPC files", flush=True)
    return (validation,)


@app.cell
def _(OUT_DIR, conversions, pa):
    # Show the first five rows of the smallest selected model.
    if conversions:
        example = min(conversions, key=lambda row: row["rows"])
        with pa.ipc.open_file(OUT_DIR / example["file"]) as _reader:
            example_rows = _reader.get_batch(0).slice(0, 5).to_pylist()
    else:
        example_rows = []
    return (example_rows,)


@app.cell
def _(example_rows, mo, validation):
    if validation:
        coordinate_extrema = {
            axis: [
                min(row[f"{axis}_range"][0] for row in validation),
                max(row[f"{axis}_range"][1] for row in validation),
            ]
            for axis in ("x", "y", "z")
        }
    else:
        coordinate_extrema = {}
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)} files** and "
                f"**{sum(row['rows'] for row in validation):,} rows**. "
                f"Overall coordinate ranges: `{coordinate_extrema}`. "
                "The maximum coordinate magnitude varies between independently inferred replicas."
            ),
            mo.md("First five rows of the smallest converted model:"),
            example_rows,
        ]
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## Notes for review

    * The repository has no explanatory README; chromosome interpretation is recovered
      from the companion Si-C source-code ordering and its rounded mm10 lengths.
    * The paper discusses 20 replicas and 100-/10-/1-kb analyses, but the deposit does
      not contain a complete 20-replica ensemble at every resolution. In particular,
      1-/2-kb cell-1 ensembles have 18 replicas, and cells 2–8 have only 10-kb models.
      This notebook converts what is deposited, without inventing missing structures.
    * No scale conversion is applied. Although the suffix is `.pdb`, coordinates should
      not automatically be interpreted as ångströms.
    """)


if __name__ == "__main__":
    app.run()
