# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import zipfile

    import marimo as mo
    import numpy as np
    import pyarrow as pa

    return mo, np, pa, zipfile


@app.cell
def _(mo):
    mo.md(r"""
    # Tensor-FLAMINGO structures → Arrow

    This notebook downloads `predictions.zip` and `simulation.zip` from
    [Zenodo record 13645233](https://doi.org/10.5281/zenodo.13645233)
    and converts every deposited single-cell model and simulated benchmark
    structure into an Arrow IPC file for uchimata. The associated paper is
    [Wang et al., *Nature Communications* (2025)](https://doi.org/10.1038/s41467-025-58674-w).

    Each prediction belongs to one chromosome, rather than a whole genome:
    human GM12878 Dip-C and K562 snHi-C models are **chr21**, and mouse ESC
    scHi-C and snm3C models are **chr19**. Coordinates remain in the
    published normalized/arbitrary spatial units.
    """)


@app.cell
def _():
    from pathlib import Path

    ROOT = Path(__file__).resolve().parent
    DATA_DIR = ROOT / "data"
    OUT_DIR = ROOT / "out"

    # Set this to a positive integer for a quick trial; None converts all 785.
    # The limit covers both archives, with predictions selected before simulations.
    MAX_STRUCTURES = None
    return DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(mo):
    mo.md(r"""
    ## 1. Download the published structures

    The 77,736,130-byte predictions archive and 530,186-byte simulation
    archive are needed. Downloads go into `data/` beside the notebook.
    Existing files are reused after their sizes and MD5s are checked against
    the Zenodo record.
    """)


@app.cell
def _():
    import hashlib
    import urllib.request

    def file_md5(path):
        with path.open("rb") as source:
            return hashlib.file_digest(source, "md5").hexdigest()

    def download_checked(url, destination, expected_size, expected_md5):
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            if (
                destination.stat().st_size == expected_size
                and file_md5(destination) == expected_md5
            ):
                print(f"Using cached {destination.name} ({expected_size:,} bytes)")
                return destination
            print(f"Replacing invalid cached file: {destination}")

        temporary = destination.with_suffix(destination.suffix + ".part")
        request = urllib.request.Request(
            url, headers={"User-Agent": "tensor-flamingo-arrow-converter/1.0"}
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            with temporary.open("wb") as sink:
                while block := response.read(1024 * 1024):
                    sink.write(block)
        if temporary.stat().st_size != expected_size:
            raise ValueError(f"Unexpected download size for {temporary}")
        if file_md5(temporary) != expected_md5:
            raise ValueError(f"MD5 mismatch for {temporary}")
        temporary.replace(destination)
        print(f"Downloaded {destination.name} ({expected_size:,} bytes)")
        return destination

    return (download_checked,)


@app.cell
def _(DATA_DIR, download_checked):
    predictions_zip = download_checked(
        "https://zenodo.org/api/records/13645233/files/predictions.zip/content",
        DATA_DIR / "predictions.zip",
        77_736_130,
        "a932817262cc9a562f1cc42d79247ccc",
    )
    simulation_zip = download_checked(
        "https://zenodo.org/api/records/13645233/files/simulation.zip/content",
        DATA_DIR / "simulation.zip",
        530_186,
        "8f0986bac265f3988f18b85296fa7555",
    )
    return predictions_zip, simulation_zip


@app.cell
def _(mo):
    mo.md(r"""
    ## 2. Inventory models and map fragment IDs to genomic bins

    Model paths have the form
    `predictions/{10kb|30kb}/{dataset}/{cell file}.txt`. Cell IDs come from
    the filenames and are kept separate for every dataset and resolution.
    The numbered cells are predictions, not the original experimental IDs,
    and a given number need not denote the same cell at both resolutions.

    The model files have no header and four tab-delimited columns:
    `frag_id`, `x`, `y`, `z`. Following the FLAMINGO source convention,
    `coord = (frag_id - 1) * resolution_bp + 1` is the 1-based inclusive
    start of each bin (the bin ends at `frag_id * resolution_bp`). Missing
    fragment IDs stay missing; rows are never reindexed or gap-filled.
    Five snm3C rows have an `NA` fragment ID but finite XYZ values; those
    published coordinates are retained with a null `coord`, rather than
    discarding the beads or guessing their positions. The archive's PNG and
    two-byte placeholder text file are not structures.
    """)


@app.cell
def _(mo, predictions_zip, zipfile):
    import re
    from collections import Counter
    from dataclasses import dataclass
    from pathlib import PurePosixPath

    @dataclass(frozen=True)
    class Prediction:
        member: str
        resolution_label: str
        resolution_bp: int
        dataset: str
        cell_id: int
        chromosome: str

        @property
        def output_name(self):
            return (
                f"{self.resolution_label}__{self.dataset}__{self.chromosome}"
                f"__cell_{self.cell_id:03d}.arrow"
            )

    dataset_chromosomes = {
        "GM12878_Dip-C": "chr21",
        "K562_snHi-C": "chr21",
        "mESC_scHi-C": "chr19",
        "mESC_snm3C": "chr19",
    }
    filename_pattern = re.compile(
        r"FLAMINGO_(?:Cell|mESC_cell)_(\d+)(?:_coord)?\.txt$"
    )

    models = []
    with zipfile.ZipFile(predictions_zip) as _archive:
        for info in _archive.infolist():
            path = PurePosixPath(info.filename)
            # This excludes predictions/images, including its placeholder TXT.
            if len(path.parts) != 4 or path.suffix.lower() != ".txt":
                continue
            _, resolution_label, dataset, filename = path.parts
            match = filename_pattern.fullmatch(filename)
            if match is None:
                raise ValueError(f"Unrecognized model filename: {info.filename}")
            if dataset not in dataset_chromosomes:
                raise ValueError(f"Unknown dataset/chromosome mapping: {dataset}")
            if resolution_label not in {"10kb", "30kb"}:
                raise ValueError(f"Unknown resolution: {resolution_label}")
            models.append(
                Prediction(
                    member=info.filename,
                    resolution_label=resolution_label,
                    resolution_bp=int(resolution_label[:-2]) * 1000,
                    dataset=dataset,
                    cell_id=int(match.group(1)),
                    chromosome=dataset_chromosomes[dataset],
                )
            )

    models.sort(
        key=lambda model: (
            model.resolution_bp,
            model.dataset,
            model.cell_id,
        )
    )
    keys = [
        (model.resolution_label, model.dataset, model.cell_id) for model in models
    ]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate dataset/resolution/cell identifiers")

    group_counts = Counter(
        (model.resolution_label, model.dataset) for model in models
    )
    count_rows = "\n".join(
        f"| {_resolution} | {_dataset} | {_count} |"
        for (_resolution, _dataset), _count in sorted(group_counts.items())
    )
    print(f"Discovered {len(models)} model files")
    mo.md(
        f"""
        **Discovered {len(models)} model files:**

        | Resolution | Dataset / assay | Models |
        |---|---|---:|
        {count_rows}
        """
    )
    return (models,)


@app.cell
def _(mo, simulation_zip, zipfile):
    simulation_members = []
    with zipfile.ZipFile(simulation_zip) as _archive:
        for _info in _archive.infolist():
            path_parts = _info.filename.split("/")
            if (
                len(path_parts) == 3
                and path_parts[:2]
                == ["simulation", "benchmark_consensus_structure"]
                and _info.filename.endswith(".txt")
            ):
                simulation_members.append(_info.filename)
    simulation_members.sort()
    if not simulation_members:
        raise ValueError("No simulated consensus structures found")

    simulation_names = ", ".join(
        f"`{member.rsplit('/', 1)[-1].removesuffix('.txt')}`"
        for member in simulation_members
    )
    print(f"Discovered {len(simulation_members)} simulated consensus structures")
    mo.md(
        f"""
        The separate `simulation.zip` also contains **{len(simulation_members)}
        benchmark structures** ({simulation_names}), each with 500 beads and
        three headerless, tab-delimited columns: `x`, `y`, `z`. These are
        simulated chromosomes without genomic chromosome or bp assignments,
        so we do not infer `chr`, `coord`, or a resolution for them. The other
        files in this archive are downsampled pairwise contact matrices, not
        structures, and are left untouched.
        """
    )
    return (simulation_members,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. Convert to Arrow IPC

    Each prediction output contains `x`, `y`, `z` (`float64`), `chr`
    (`string`), and `coord` (`int64`). Simulated outputs contain only XYZ
    because they have no known genomic positions. All numeric values are
    checked for finiteness, and known fragment IDs must be positive,
    integral, and strictly increasing. Provenance and binning details are
    stored as Arrow schema metadata. Prediction files are written atomically
    to `out/<resolution>__<dataset>__<chr>__cell_<ID>.arrow`; simulations
    use `out/simulation__<name>.arrow`.
    """)


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, models, np, pa, predictions_zip, zipfile):
    if MAX_STRUCTURES is not None and MAX_STRUCTURES < 1:
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    selected_models = models[:MAX_STRUCTURES]
    remaining_structures = (
        None if MAX_STRUCTURES is None else MAX_STRUCTURES - len(selected_models)
    )
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conversion_records = []
    previous_group = None

    with zipfile.ZipFile(predictions_zip) as _archive:
        for model in selected_models:
            group = (model.resolution_label, model.dataset)
            if group != previous_group:
                print(f"Converting {group[0]} / {group[1]}")
                previous_group = group

            with _archive.open(model.member) as source:
                values = np.loadtxt(
                    source,
                    delimiter="\t",
                    dtype=np.float64,
                    ndmin=2,
                    converters={
                        0: lambda text: np.nan if text == "NA" else np.float64(text)
                    },
                )
            if values.ndim != 2 or values.shape[1] != 4 or values.shape[0] == 0:
                raise ValueError(f"Expected four non-empty columns in {model.member}")
            xyz = values[:, 1:4]
            if not np.isfinite(xyz).all():
                raise ValueError(f"Non-finite XYZ value in {model.member}")

            fragment_values = values[:, 0]
            fragment_missing = np.isnan(fragment_values)
            known_fragments = fragment_values[~fragment_missing]
            valid_fragments = fragment_missing | (
                np.isfinite(fragment_values)
                & (fragment_values >= 1)
                & (fragment_values == np.floor(fragment_values))
            )
            if (
                not valid_fragments.all()
                or (np.diff(known_fragments) <= 0).any()
            ):
                raise ValueError(f"Invalid fragment IDs in {model.member}")
            genomic_starts = [
                None
                if missing
                else (int(fragment_id) - 1) * model.resolution_bp + 1
                for fragment_id, missing in zip(
                    fragment_values, fragment_missing, strict=True
                )
            ]
            known_genomic_starts = [
                start for start in genomic_starts if start is not None
            ]
            if not known_genomic_starts:
                raise ValueError(f"No known genomic positions in {model.member}")
            row_count = values.shape[0]

            schema = pa.schema(
                [
                    pa.field("x", pa.float64(), nullable=False),
                    pa.field("y", pa.float64(), nullable=False),
                    pa.field("z", pa.float64(), nullable=False),
                    pa.field("chr", pa.string(), nullable=False),
                    pa.field("coord", pa.int64(), nullable=True),
                ],
                metadata={
                    b"source_archive": b"predictions.zip",
                    b"source_member": model.member.encode(),
                    b"source_doi": b"10.5281/zenodo.13645233",
                    b"paper_doi": b"10.1038/s41467-025-58674-w",
                    b"dataset": model.dataset.encode(),
                    b"cell_id": str(model.cell_id).encode(),
                    b"chromosome": model.chromosome.encode(),
                    b"resolution_bp": str(model.resolution_bp).encode(),
                    b"missing_coord_rows": str(fragment_missing.sum()).encode(),
                    b"coord_convention": (
                        b"1-based genomic bin start: (frag_id - 1) * resolution_bp + 1"
                    ),
                    b"spatial_units": b"published normalized/arbitrary coordinates",
                },
            )
            table = pa.Table.from_arrays(
                [
                    pa.array(xyz[:, 0], type=pa.float64()),
                    pa.array(xyz[:, 1], type=pa.float64()),
                    pa.array(xyz[:, 2], type=pa.float64()),
                    pa.array([model.chromosome] * row_count, type=pa.string()),
                    pa.array(genomic_starts, type=pa.int64(), from_pandas=True),
                ],
                schema=schema,
            )

            output_path = OUT_DIR / model.output_name
            temporary_path = output_path.with_suffix(".arrow.tmp")
            try:
                with pa.OSFile(str(temporary_path), "wb") as sink:
                    with pa.ipc.new_file(sink, table.schema) as writer:
                        writer.write_table(table)
                temporary_path.replace(output_path)
            finally:
                if temporary_path.exists():
                    temporary_path.unlink()

            conversion_records.append(
                {
                    "file": model.output_name,
                    "resolution": model.resolution_label,
                    "dataset": model.dataset,
                    "rows": row_count,
                    "x_min": float(xyz[:, 0].min()),
                    "x_max": float(xyz[:, 0].max()),
                    "y_min": float(xyz[:, 1].min()),
                    "y_max": float(xyz[:, 1].max()),
                    "z_min": float(xyz[:, 2].min()),
                    "z_max": float(xyz[:, 2].max()),
                    "coord_min": min(known_genomic_starts),
                    "coord_max": max(known_genomic_starts),
                    "missing_coord_rows": int(fragment_missing.sum()),
                }
            )

    print(f"Wrote {len(conversion_records)} prediction Arrow IPC files to {OUT_DIR}")
    return conversion_records, remaining_structures


@app.cell
def _(
    OUT_DIR,
    np,
    pa,
    remaining_structures,
    simulation_members,
    simulation_zip,
    zipfile,
):
    selected_simulations = simulation_members[:remaining_structures]
    simulation_records = []

    with zipfile.ZipFile(simulation_zip) as _archive:
        for sim_member in selected_simulations:
            sim_name = sim_member.rsplit("/", 1)[-1].removesuffix(".txt")
            with _archive.open(sim_member) as _source:
                sim_values = np.loadtxt(
                    _source, delimiter="\t", dtype=np.float64, ndmin=2
                )
            if (
                sim_values.ndim != 2
                or sim_values.shape[1] != 3
                or sim_values.shape[0] == 0
            ):
                raise ValueError(f"Expected three non-empty columns in {sim_member}")
            if not np.isfinite(sim_values).all():
                raise ValueError(f"Non-finite XYZ value in {sim_member}")

            sim_rows = sim_values.shape[0]
            sim_schema = pa.schema(
                [
                    pa.field("x", pa.float64(), nullable=False),
                    pa.field("y", pa.float64(), nullable=False),
                    pa.field("z", pa.float64(), nullable=False),
                ],
                metadata={
                    b"source_archive": b"simulation.zip",
                    b"source_member": sim_member.encode(),
                    b"source_doi": b"10.5281/zenodo.13645233",
                    b"paper_doi": b"10.1038/s41467-025-58674-w",
                    b"dataset": b"simulated_benchmark_consensus",
                    b"structure_name": sim_name.encode(),
                    b"genomic_positions": b"not available for simulated beads",
                    b"spatial_units": b"published arbitrary simulation coordinates",
                },
            )
            sim_table = pa.Table.from_arrays(
                [
                    pa.array(sim_values[:, 0], type=pa.float64()),
                    pa.array(sim_values[:, 1], type=pa.float64()),
                    pa.array(sim_values[:, 2], type=pa.float64()),
                ],
                schema=sim_schema,
            )

            sim_output_path = OUT_DIR / f"simulation__{sim_name}.arrow"
            sim_temporary_path = sim_output_path.with_suffix(".arrow.tmp")
            try:
                with pa.OSFile(str(sim_temporary_path), "wb") as _sink:
                    with pa.ipc.new_file(_sink, sim_table.schema) as _writer:
                        _writer.write_table(sim_table)
                sim_temporary_path.replace(sim_output_path)
            finally:
                if sim_temporary_path.exists():
                    sim_temporary_path.unlink()

            simulation_records.append(
                {
                    "file": sim_output_path.name,
                    "rows": sim_rows,
                    "x_min": float(sim_values[:, 0].min()),
                    "x_max": float(sim_values[:, 0].max()),
                    "y_min": float(sim_values[:, 1].min()),
                    "y_max": float(sim_values[:, 1].max()),
                    "z_min": float(sim_values[:, 2].min()),
                    "z_max": float(sim_values[:, 2].max()),
                    "missing_coord_rows": 0,
                }
            )

    print(f"Wrote {len(simulation_records)} simulation Arrow IPC files to {OUT_DIR}")
    return (simulation_records,)


@app.cell
def _(OUT_DIR, conversion_records, mo, pa, simulation_records):
    all_records = conversion_records + simulation_records
    if not all_records:
        raise ValueError("No structures were selected")

    groups = sorted(
        {(record["resolution"], record["dataset"]) for record in conversion_records}
    )
    group_lines = []
    for _resolution, _dataset in groups:
        rows = [
            record
            for record in conversion_records
            if (record["resolution"], record["dataset"]) == (_resolution, _dataset)
        ]
        group_lines.append(
            f"| {_resolution} | {_dataset} | {len(rows)} | "
            f"{min(r['rows'] for r in rows):,}–{max(r['rows'] for r in rows):,} |"
        )
    group_summary = "\n".join(group_lines)

    def extent(axis):
        return (
            min(record[f"{axis}_min"] for record in all_records),
            max(record[f"{axis}_max"] for record in all_records),
        )

    x_extent, y_extent, z_extent = (extent(axis) for axis in "xyz")
    overall_rows = [record["rows"] for record in all_records]
    missing_coord_rows = sum(
        record["missing_coord_rows"] for record in conversion_records
    )
    summary = mo.md(
        f"""
        ## 4. Check the outputs

        Wrote **{len(all_records)}** Arrow files: {len(conversion_records)}
        chromosome predictions and {len(simulation_records)} simulated benchmarks.
        Rows per structure range from **{min(overall_rows):,} to {max(overall_rows):,}**
        (all simulations have 500 rows). Global coordinate
        ranges are x **[{x_extent[0]:.6g}, {x_extent[1]:.6g}]**, y
        **[{y_extent[0]:.6g}, {y_extent[1]:.6g}]**, and z
        **[{z_extent[0]:.6g}, {z_extent[1]:.6g}]**. Exactly
        **{missing_coord_rows}** rows retain XYZ but have null `coord` because
        their published fragment ID is `NA`. Simulated outputs omit `chr` and
        `coord`; every prediction row has `chr`.

        | Resolution | Dataset / assay | Structures | Rows per structure |
        |---|---|---:|---:|
        {group_summary}

        The rows below are read back from Arrow files, not from source text.
        The `data/` archives and `out/` directory are local artifacts and are
        git-ignored.
        """
    )

    example_path = OUT_DIR / conversion_records[0]["file"]
    with pa.ipc.open_file(str(example_path)) as reader:
        example_table = reader.read_all()
    assert example_table.column_names == ["x", "y", "z", "chr", "coord"]
    assert example_table.num_rows == conversion_records[0]["rows"]
    assert example_table["chr"].to_pylist() == [
        example_table["chr"][0].as_py()
    ] * example_table.num_rows

    simulation_preview = []
    if simulation_records:
        simulation_path = OUT_DIR / simulation_records[0]["file"]
        with pa.ipc.open_file(str(simulation_path)) as _reader:
            simulation_table = _reader.read_all()
        assert simulation_table.column_names == ["x", "y", "z"]
        assert simulation_table.num_rows == simulation_records[0]["rows"]
        simulation_preview = [
            mo.md(f"**Simulated example: `{simulation_path.name}`**"),
            mo.ui.table(simulation_table.slice(0, 5).to_pylist(), page_size=5),
        ]
        print(f"Verified {simulation_path.name}: {simulation_table.num_rows:,} rows")

    print(
        f"Verified {example_path.name}: {example_table.num_rows:,} rows; "
        f"first bin starts at {example_table['coord'][0].as_py():,} bp"
    )
    mo.vstack(
        [
            summary,
            mo.md(f"**Example: `{example_path.name}`**"),
            mo.ui.table(example_table.slice(0, 5).to_pylist(), page_size=5),
            *simulation_preview,
        ]
    )


if __name__ == "__main__":
    app.run()
