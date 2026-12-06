# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _(mo):
    mo.md(r"""
    # CSynth example 1: saved chromatin structures to Arrow

    This notebook converts the two coordinate models loaded by
    [CSynth Interactive Example 1](https://csynth.github.io/csynth/csynth.html?cexample1),
    from the [CSynth examples page](https://csynth.org/examples) accompanying
    [Todd et al., *Bioinformatics* (DOI: 10.1093/bioinformatics/btaa757)](https://doi.org/10.1093/bioinformatics/btaa757).
    The models represent the mouse alpha-globin locus. Each output contains
    `x`, `y`, `z`, `chr`, and `coord` columns in an Apache Arrow IPC file.

    The other genomic examples configure contact matrices for interactive
    modelling, not saved coordinate files. Example 5 is non-genomic virus
    geometry, so those examples are outside this conversion's scope.
    """)


@app.cell
def _(mo):
    mo.md(r"""
    ## Configuration and downloads

    `MAX_STRUCTURES = None` converts both published models. Set it to `1`
    for a quick trial. Downloads go into `data/` beside this notebook and
    existing files are reused. The small loader and BED files are retained
    as provenance for genomic metadata absent from the XYZ files.
    """)


@app.cell
def _():
    from pathlib import Path
    import marimo as mo
    import math
    import pyarrow as pa
    import re
    import urllib.request

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 10 * 1024 * 1024  # the expected total is below 80 KB
    SOURCE_DIR = "https://csynth.github.io/csynth/CSynth/data/wimm/rsse/"
    STRUCTURES = [
        {"name": "orient_red", "url": SOURCE_DIR + "orient_red.xyz"},
        {"name": "orient_white", "url": SOURCE_DIR + "orient_white.xyz"},
    ]
    PROVENANCE = [
        ("loadrsse.js", SOURCE_DIR + "loadrsse.js"),
        ("genes.bed", SOURCE_DIR + "genes.bed"),
    ]
    return (
        BASE_DIR,
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        PROVENANCE,
        STRUCTURES,
        math,
        mo,
        pa,
        re,
        urllib,
    )


@app.cell
def _(
    BASE_DIR,
    DATA_DIR,
    MAX_DOWNLOAD_BYTES,
    MAX_STRUCTURES,
    PROVENANCE,
    STRUCTURES,
    mo,
    urllib,
):
    def download_file(url, destination):
        """Download a small text resource atomically, or reuse a cached copy."""
        relative_path = destination.relative_to(BASE_DIR)
        if destination.exists():
            message = f"Cached `{relative_path}` ({destination.stat().st_size:,} bytes)"
            print(message)
            return message

        request = urllib.request.Request(
            url, headers={"User-Agent": "csynth-arrow-converter/1.0"}
        )
        temporary_path = destination.with_suffix(destination.suffix + ".part")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                content_length = response.headers.get("Content-Length")
                if content_length and int(content_length) > MAX_DOWNLOAD_BYTES:
                    raise ValueError(f"Refusing unexpectedly large download: {url}")
                with temporary_path.open("wb") as output:
                    downloaded_bytes = 0
                    while chunk := response.read(64 * 1024):
                        downloaded_bytes += len(chunk)
                        if downloaded_bytes > MAX_DOWNLOAD_BYTES:
                            raise ValueError(f"Download exceeded size limit: {url}")
                        output.write(chunk)
            temporary_path.replace(destination)
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise

        message = f"Downloaded `{relative_path}` ({downloaded_bytes:,} bytes)"
        print(message)
        return message

    if MAX_STRUCTURES is not None and MAX_STRUCTURES < 1:
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    selected_structures = (
        STRUCTURES
        if MAX_STRUCTURES is None
        else STRUCTURES[:MAX_STRUCTURES]
    )
    resources = [
        (item["url"], DATA_DIR / f"{item['name']}.xyz")
        for item in selected_structures
    ] + [(url, DATA_DIR / filename) for filename, url in PROVENANCE]
    download_messages = [download_file(url, path) for url, path in resources]
    mo.md("  \n".join(download_messages))
    return (selected_structures,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Recover genomic context

    The XYZ rows contain only a zero-based point index and three coordinates.
    The active viewer's `loadrsse.js` supplies `minid: 32001350`, `res: 250`,
    and `numInstances: 1200`; its accompanying annotations use `chr11`.
    Thus, for row index *i*, the 250-bp interval starts at
    **32,001,350 + 250 × i**. The following cell checks those facts in the
    downloaded provenance instead of silently assuming them.
    """)


@app.cell
def _(DATA_DIR, STRUCTURES, mo, re):
    loader_text = (DATA_DIR / "loadrsse.js").read_text(encoding="utf-8")

    def loader_integer(key):
        match = re.search(rf"\b{re.escape(key)}\s*:\s*(\d+)", loader_text)
        if match is None:
            raise ValueError(f"Could not find {key!r} in the CSynth loader")
        return int(match.group(1))

    FIRST_COORD_BP = loader_integer("minid")
    RESOLUTION_BP = loader_integer("res")
    EXPECTED_BEADS = loader_integer("numInstances")
    for configured_structure in STRUCTURES:
        source_filename = configured_structure["url"].rsplit("/", 1)[-1]
        if source_filename not in loader_text:
            raise ValueError(f"{source_filename} is not configured by the loader")

    bed_rows = [
        line.split("\t")
        for line in (DATA_DIR / "genes.bed").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    chromosomes = {row[0] for row in bed_rows}
    if chromosomes != {"chr11"}:
        raise ValueError(f"Expected only chr11 annotations; found {chromosomes}")
    CHROMOSOME = "chr11"
    if (FIRST_COORD_BP, RESOLUTION_BP, EXPECTED_BEADS) != (32001350, 250, 1200):
        raise ValueError("The published loader metadata changed; review the mapping")

    genomic_end = FIRST_COORD_BP + EXPECTED_BEADS * RESOLUTION_BP
    metadata_message = (
        f"Validated **{CHROMOSOME}:{FIRST_COORD_BP:,}–{genomic_end:,}**, "
        f"**{EXPECTED_BEADS:,} beads/model**, **{RESOLUTION_BP:,} bp/bead**."
    )
    print(metadata_message.replace("**", ""))
    mo.md(metadata_message)
    return CHROMOSOME, EXPECTED_BEADS, FIRST_COORD_BP, RESOLUTION_BP


@app.cell
def _(mo):
    mo.md(r"""
    ## Parse and convert

    These files use a simple XYZ variant: a bead-count header, an `atoms`
    comment, then rows of `index x y z`. The parser checks the declared
    count, four fields per row, sequential zero-based indices, and finite
    coordinates. Coordinates are copied **as published**: their physical
    units are unspecified, and no centering, rotation, or scaling is applied.

    Each model becomes `out/<name>.arrow`, written with
    `pyarrow.ipc.new_file`. `chr` is a string and `coord` is the int64
    genomic start of each inferred 250-bp bead interval. The point index is
    used for ordering and genomic-position calculation, not added as an
    extra column.
    """)


@app.cell
def _(
    CHROMOSOME,
    DATA_DIR,
    EXPECTED_BEADS,
    FIRST_COORD_BP,
    OUT_DIR,
    RESOLUTION_BP,
    math,
    pa,
    selected_structures,
):
    def read_indexed_xyz(path):
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) < 2:
            raise ValueError(f"Truncated XYZ file: {path}")
        try:
            declared_count = int(lines[0].strip())
        except ValueError as error:
            raise ValueError(f"Missing XYZ bead count in {path}") from error
        if lines[1].strip().lower() != "atoms":
            raise ValueError(f"Unexpected XYZ comment line in {path}: {lines[1]!r}")

        data_lines = [(number, line) for number, line in enumerate(lines[2:], 3) if line.strip()]
        if len(data_lines) != declared_count:
            raise ValueError(
                f"{path.name}: header declares {declared_count} beads, "
                f"but {len(data_lines)} data rows were found"
            )

        coordinates = []
        for expected_index, (line_number, line) in enumerate(data_lines):
            fields = line.split()
            if len(fields) != 4:
                raise ValueError(f"{path.name}:{line_number}: expected four fields")
            try:
                point_index = int(fields[0])
                xyz = tuple(float(value) for value in fields[1:])
            except ValueError as error:
                raise ValueError(f"{path.name}:{line_number}: non-numeric XYZ row") from error
            if point_index != expected_index:
                raise ValueError(
                    f"{path.name}:{line_number}: index {point_index}, expected {expected_index}"
                )
            if not all(math.isfinite(value) for value in xyz):
                raise ValueError(f"{path.name}:{line_number}: non-finite coordinate")
            coordinates.append(xyz)
        return coordinates

    schema = pa.schema(
        [
            pa.field("x", pa.float64(), nullable=False),
            pa.field("y", pa.float64(), nullable=False),
            pa.field("z", pa.float64(), nullable=False),
            pa.field("chr", pa.string(), nullable=False),
            pa.field("coord", pa.int64(), nullable=False),
        ]
    )
    converted_tables = {}
    output_summaries = []
    for structure in selected_structures:
        name = structure["name"]
        coordinates = read_indexed_xyz(DATA_DIR / f"{name}.xyz")
        if len(coordinates) != EXPECTED_BEADS:
            raise ValueError(
                f"{name}: loader expects {EXPECTED_BEADS} beads, found {len(coordinates)}"
            )
        point_count = len(coordinates)
        table = pa.Table.from_arrays(
            [
                pa.array([point[axis] for point in coordinates], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array([CHROMOSOME] * point_count, type=pa.string()),
                pa.array(
                    [FIRST_COORD_BP + RESOLUTION_BP * index for index in range(point_count)],
                    type=pa.int64(),
                ),
            ],
            schema=schema,
        )
        table.validate(full=True)

        output_path = OUT_DIR / f"{name}.arrow"
        temporary_path = OUT_DIR / f"{name}.arrow.tmp"
        try:
            with pa.ipc.new_file(temporary_path, table.schema) as writer:
                writer.write_table(table)
            temporary_path.replace(output_path)
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise

        # Read the finished IPC file back to catch a malformed write and keep a preview.
        with pa.ipc.open_file(output_path) as reader:
            written_table = reader.read_all()
        if not written_table.equals(table):
            raise ValueError(f"Arrow round-trip validation failed for {output_path}")
        converted_tables[name] = written_table

        summary = {
            "structure": name,
            "rows": written_table.num_rows,
            "bytes": output_path.stat().st_size,
            "x_range": (min(table["x"].to_pylist()), max(table["x"].to_pylist())),
            "y_range": (min(table["y"].to_pylist()), max(table["y"].to_pylist())),
            "z_range": (min(table["z"].to_pylist()), max(table["z"].to_pylist())),
            "first_coord": table["coord"][0].as_py(),
            "last_coord": table["coord"][-1].as_py(),
        }
        output_summaries.append(summary)
        print(
            f"Wrote {output_path.name}: {summary['rows']:,} rows, "
            f"{summary['bytes']:,} bytes, x={summary['x_range']}, "
            f"y={summary['y_range']}, z={summary['z_range']}"
        )
    return converted_tables, output_summaries


@app.cell
def _(CHROMOSOME, RESOLUTION_BP, converted_tables, mo, output_summaries):
    checks_intro = mo.md(
        r"""
    ## Outputs and checks

    The summary reports row counts, sizes, and coordinate ranges after each
    Arrow file has been read back. A five-row preview follows. All outputs
    should have identical `chr` and equally spaced `coord` values; `coord`
    is a bead start, so the final interval extends one resolution beyond
    the last value shown.
    """
    )

    def format_range(bounds):
        return f"{bounds[0]:.6f} … {bounds[1]:.6f}"

    markdown_rows = [
        "| Structure | Rows | Bytes | x range | y range | z range |",
        "|---|---:|---:|---:|---:|---:|",
    ] + [
        f"| `{s['structure']}.arrow` | {s['rows']:,} | {s['bytes']:,} | "
        f"{format_range(s['x_range'])} | {format_range(s['y_range'])} | {format_range(s['z_range'])} |"
        for s in output_summaries
    ]
    first_structure = next(iter(converted_tables))
    preview_rows = converted_tables[first_structure].slice(0, 5).to_pylist()
    first_summary = output_summaries[0]
    mo.vstack(
        [
            checks_intro,
            mo.md("\n".join(markdown_rows)),
            mo.md(
                f"All models use **{CHROMOSOME}**. In this run, starts span "
                f"**{first_summary['first_coord']:,}–{first_summary['last_coord']:,} bp** "
                f"at **{RESOLUTION_BP:,}-bp** spacing."
            ),
            mo.md(f"First five rows of `{first_structure}.arrow`:"),
            mo.ui.table(preview_rows, selection=None),
        ]
    )


if __name__ == "__main__":
    app.run()
