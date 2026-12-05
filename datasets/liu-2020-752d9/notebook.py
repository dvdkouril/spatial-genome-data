# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "numpy", "openpyxl", "pyarrow", "scipy"]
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
        # MINA single-cell chromatin traces to Arrow

        Convert the measured 3D chromosome 19 traces accompanying Liu et al.,
        **“Multiplexed imaging of nucleome architectures in single cells of mammalian
        tissue”** ([paper](https://doi.org/10.1038/s41467-020-16732-5); [MINA data
        page](https://campuspress.yale.edu/wanglab/MINA/)). One Arrow IPC file is written
        per trace, with `x`, `y`, `z`, `chr`, and `coord` columns for uchimata.

        Two tracing schemes are kept separate: 50 beads at the central targeted regions of
        TADs across mouse Chr19, and 19 beads at 5-kb resolution upstream of *Scd2*.
        Official Supplementary Data 1 and 2 supply the mm9 genomic starts and ends that
        are absent from the MATLAB tracing files.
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

    # Maximum structures converted from EACH of the two MAT files; None converts all.
    MAX_STRUCTURES = None
    CHROMOSOME = "chr19"
    GENOME_ASSEMBLY = "mm9"
    return BASE_DIR, CHROMOSOME, DATA_DIR, GENOME_ASSEMBLY, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    DOWNLOADS = {
        "Data.zip": (
            "http://192.99.37.111/downloads/MinaData/Data.zip",
            135_837_242,
        ),
        "supplementary-data-1.xlsx": (
            "https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-020-16732-5/"
            "MediaObjects/41467_2020_16732_MOESM4_ESM.xlsx",
            11_824,
        ),
        "supplementary-data-2.xlsx": (
            "https://static-content.springer.com/esm/art%3A10.1038%2Fs41467-020-16732-5/"
            "MediaObjects/41467_2020_16732_MOESM5_ESM.xlsx",
            10_528,
        ),
    }
    mo.md(
        f"""
        ## Download the source and genomic lookup tables

        `Data.zip` is 135,837,242 bytes (129.6 MiB). The two workbooks add 22,352 bytes.
        Files are saved in `{DATA_DIR.name}/`; complete existing files are reused, and new
        downloads are written atomically. The size checks catch incomplete cached files.
        """
    )
    return (DOWNLOADS,)


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and run this cell again."
                )
            return "cached"
        request = Request(url, headers={"User-Agent": "mina-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size:,} bytes; "
                    f"expected {expected_size:,}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(DATA_DIR, DOWNLOADS, download_file):
    download_status = []
    for _filename, (_url, _expected_size) in DOWNLOADS.items():
        _status = download_file(_url, DATA_DIR / _filename, _expected_size)
        download_status.append(
            {"file": _filename, "bytes": _expected_size, "status": _status}
        )
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Extract only the chromatin traces

        The deposit also contains segmentation, RNA counts, clustering, barcode/probe,
        expression, and Hi-C data. Only `Chr.mat` (large-scale TAD traces) and
        `5kb_res_trace.mat` (fine-scale *Scd2* traces) contain the 3D structures converted
        here. Extracting only those two MATLAB v5 files needs about 57 MB rather than
        unpacking the much larger unrelated members.
        """
    )
    return


@app.cell
def _(DATA_DIR):
    from zipfile import ZipFile

    archive_members = {
        "tad": ("Chr.mat", 54_585_160),
        "scd2_5kb": ("5kb_res_trace.mat", 2_352_613),
    }
    mat_paths = {}
    with ZipFile(DATA_DIR / "Data.zip") as _archive:
        archive_inventory = [
            {"member": _item.filename, "uncompressed_bytes": _item.file_size}
            for _item in _archive.infolist()
        ]
        for _key, (_member, _expected_size) in archive_members.items():
            _destination = DATA_DIR / _member
            if (
                not _destination.exists()
                or _destination.stat().st_size != _expected_size
            ):
                _archive.extract(_member, path=DATA_DIR)
            if _destination.stat().st_size != _expected_size:
                raise ValueError(f"Unexpected extracted size for {_member}")
            mat_paths[_key] = _destination
    archive_inventory
    return archive_inventory, archive_members, mat_paths


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Recover locus identities from the paper supplements

        Supplementary Data 1 lists the 50 imaged TADs. Each bead represents the **central
        100-kb targeted region**, so `coord` uses “Targeted region start”, not the start
        of the full TAD. TAD 37 is the documented exception shifted downstream of *Scd2*.
        Supplementary Data 2 lists 19 consecutive 5-kb targeted regions; its documented
        gap between loci 5 and 6 is preserved by using the tabulated starts directly.
        Both sheets specify mouse assembly **mm9**, and the paper identifies the chromosome
        as **chr19**.
        """
    )
    return


@app.cell
def _(DATA_DIR, mo):
    from openpyxl import load_workbook

    def read_target_regions(path, id_header, expected_count):
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook["Sheet1"]
        rows = list(sheet.iter_rows(values_only=True))
        workbook.close()
        header_index = next(
            (index for index, row in enumerate(rows) if row[0] == id_header), None
        )
        if header_index is None:
            raise ValueError(f"Could not find {id_header!r} in {path.name}")
        headers = rows[header_index]
        start_column = headers.index("Targeted region start")
        end_column = headers.index("Targeted region end")
        regions = []
        for row in rows[header_index + 1 :]:
            if not isinstance(row[0], (int, float)):
                continue
            regions.append(
                {
                    "locus_index": int(row[0]),
                    "coord": int(row[start_column]),
                    "targeted_region_end": int(row[end_column]),
                }
            )
        if [region["locus_index"] for region in regions] != list(
            range(1, expected_count + 1)
        ):
            raise ValueError(f"Unexpected locus IDs in {path.name}")
        return regions

    locus_tables = {
        "tad": read_target_regions(
            DATA_DIR / "supplementary-data-1.xlsx", "ID # of imaged TAD", 50
        ),
        "scd2_5kb": read_target_regions(
            DATA_DIR / "supplementary-data-2.xlsx", "ID # of imaged loci", 19
        ),
    }
    mo.ui.table(
        [
            {"tracing_scheme": _key, **_region}
            for _key, _regions in locus_tables.items()
            for _region in _regions
        ]
    )
    return locus_tables, read_target_regions


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert each measured trace

        SciPy reads the MATLAB v5 `Chr` struct arrays. The `r` field is a detection mask:
        throughout both source files, `r=0` corresponds exactly to a `(0,0,0)` placeholder.
        Those undetected loci are filtered out, while measured coordinates are copied
        unchanged in their original locus order. The authors’ analysis code labels spatial
        distances as micrometres and uses `UmPerPxl = 0.108`; therefore the values are
        retained as **µm**, with no rescaling.

        Output names are `tad_<MATLAB model index>.arrow` and
        `scd2_5kb_<MATLAB model index>.arrow`. Schema metadata records the source model,
        DatasetID, FOV, CellType, coordinate units, genome assembly, and detection counts.
        Set `MAX_STRUCTURES` above for a small trial; stale outputs for these two schemes
        are removed before conversion so a limited rerun cannot be mistaken for a full one.
        """
    )
    return


@app.cell
def _(
    CHROMOSOME,
    DATA_DIR,
    GENOME_ASSEMBLY,
    MAX_STRUCTURES,
    OUT_DIR,
    archive_members,
    locus_tables,
    mat_paths,
):
    import numpy as np
    import pyarrow as pa
    from scipy.io import loadmat

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    prefixes = {"tad": "tad", "scd2_5kb": "scd2_5kb"}
    expected_locus_counts = {"tad": 50, "scd2_5kb": 19}
    converted_paths = []
    conversion_stats = []

    for _key in ("tad", "scd2_5kb"):
        _prefix = prefixes[_key]
        _expected_loci = expected_locus_counts[_key]
        _starts = np.asarray(
            [_region["coord"] for _region in locus_tables[_key]], dtype=np.int64
        )
        if _starts.shape != (_expected_loci,):
            raise ValueError(f"Wrong genomic lookup size for {_key}")

        for _stale_path in OUT_DIR.glob(f"{_prefix}_*.arrow"):
            _stale_path.unlink()

        _mat = loadmat(
            mat_paths[_key],
            squeeze_me=False,
            struct_as_record=True,
            variable_names=["Chr"],
        )
        _models = _mat["Chr"][0]
        _available = len(_models)
        _selected = (
            _available if MAX_STRUCTURES is None else min(MAX_STRUCTURES, _available)
        )
        _detected_counts = []
        _missing_loci = 0
        for _offset in range(_selected):
            _model = _models[_offset]
            _axes = {
                _axis: np.asarray(_model[_axis], dtype=np.float64).reshape(-1)
                for _axis in ("x", "y", "z")
            }
            _detected = np.asarray(_model["r"]).reshape(-1) == 1
            if _detected.shape != (_expected_loci,) or any(
                _values.shape != _detected.shape for _values in _axes.values()
            ):
                raise ValueError(
                    f"Unexpected vector lengths in {_key} model {_offset + 1}"
                )
            _xyz = np.column_stack([_axes[_axis] for _axis in ("x", "y", "z")])
            if not np.all(_xyz[~_detected] == 0):
                raise ValueError(
                    f"Nonzero undetected placeholder in {_key} model {_offset + 1}"
                )
            if not np.isfinite(_xyz[_detected]).all():
                raise ValueError(
                    f"Nonfinite measured coordinate in {_key} model {_offset + 1}"
                )

            _count = int(_detected.sum())
            _detected_counts.append(_count)
            _missing_loci += _expected_loci - _count
            _model_index = _offset + 1
            _dataset_id = int(np.asarray(_model["DatasetID"]).item())
            _fov = int(np.asarray(_model["FOV"]).item())
            _cell_type = int(np.asarray(_model["CellType"]).item())
            _metadata = {
                b"paper_doi": b"10.1038/s41467-020-16732-5",
                b"dataset_page": b"https://campuspress.yale.edu/wanglab/MINA/",
                b"source_archive": b"Data.zip",
                b"source_member": archive_members[_key][0].encode(),
                b"matlab_model_index": str(_model_index).encode(),
                b"dataset_id": str(_dataset_id).encode(),
                b"fov": str(_fov).encode(),
                b"cell_type_numeric": str(_cell_type).encode(),
                b"chromosome": CHROMOSOME.encode(),
                b"genome_assembly": GENOME_ASSEMBLY.encode(),
                b"coord_semantics": b"targeted region start, bp",
                b"coordinate_units": b"micrometres",
                b"total_source_loci": str(_expected_loci).encode(),
                b"detected_loci": str(_count).encode(),
                b"undetected_loci_filtered": str(_expected_loci - _count).encode(),
            }
            _schema = pa.schema(
                [
                    pa.field("x", pa.float64(), nullable=False),
                    pa.field("y", pa.float64(), nullable=False),
                    pa.field("z", pa.float64(), nullable=False),
                    pa.field("chr", pa.string(), nullable=False),
                    pa.field("coord", pa.int64(), nullable=False),
                ],
                metadata=_metadata,
            )
            _table = pa.Table.from_arrays(
                [
                    pa.array(_axes["x"][_detected], type=pa.float64()),
                    pa.array(_axes["y"][_detected], type=pa.float64()),
                    pa.array(_axes["z"][_detected], type=pa.float64()),
                    pa.array([CHROMOSOME] * _count, type=pa.string()),
                    pa.array(_starts[_detected], type=pa.int64()),
                ],
                schema=_schema,
            )
            _destination = OUT_DIR / f"{_prefix}_{_model_index:05d}.arrow"
            _temporary = _destination.with_suffix(".arrow.tmp")
            try:
                with pa.ipc.new_file(_temporary, _table.schema) as _writer:
                    _writer.write_table(_table)
                _temporary.replace(_destination)
            finally:
                _temporary.unlink(missing_ok=True)
            converted_paths.append(_destination)

        conversion_stats.append(
            {
                "tracing_scheme": _key,
                "source_file": mat_paths[_key].name,
                "available_models": _available,
                "converted_models": _selected,
                "retained_rows": sum(_detected_counts),
                "filtered_undetected_loci": _missing_loci,
                "minimum_rows_per_file": (
                    min(_detected_counts) if _detected_counts else None
                ),
                "maximum_rows_per_file": (
                    max(_detected_counts) if _detected_counts else None
                ),
            }
        )
        print(f"{_key}: wrote {_selected:,} of {_available:,} traces")
        del _models, _mat

    conversion_stats
    return conversion_stats, converted_paths, np, pa, prefixes


@app.cell
def _(MAX_STRUCTURES, conversion_stats, converted_paths, mo):
    mo.vstack(
        [
            mo.md(
                f"Wrote **{len(converted_paths):,}** Arrow files "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}` per source)."
            ),
            mo.ui.table(conversion_stats),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow outputs

        Every file is read back with the Arrow IPC reader. The checks cover column names
        and types, finite coordinates, chromosome and coordinate values, metadata-based
        row counts, and the monotonic genomic order retained from the source. Aggregate
        ranges are reported separately for the two tracing schemes.
        """
    )
    return


@app.cell
def _(CHROMOSOME, converted_paths, locus_tables, np, pa, prefixes):
    aggregate = {
        _key: {
            "files": 0,
            "rows": 0,
            "min_rows_per_file": None,
            "max_rows_per_file": None,
            "x_min": np.inf,
            "x_max": -np.inf,
            "y_min": np.inf,
            "y_max": -np.inf,
            "z_min": np.inf,
            "z_max": -np.inf,
        }
        for _key in prefixes
    }
    expected_starts = {
        _key: np.asarray(
            [_region["coord"] for _region in _regions], dtype=np.int64
        )
        for _key, _regions in locus_tables.items()
    }
    first_example = None
    for _path in converted_paths:
        _key = next(
            (
                _candidate
                for _candidate, _prefix in prefixes.items()
                if _path.name.startswith(_prefix + "_")
            ),
            None,
        )
        if _key is None:
            raise ValueError(f"Unknown output prefix: {_path.name}")
        with pa.ipc.open_file(_path) as _reader:
            _table = _reader.read_all()
        if _table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"Unexpected columns in {_path.name}: {_table.column_names}")
        _expected_types = [
            pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()
        ]
        if _table.schema.types != _expected_types:
            raise TypeError(f"Unexpected column types in {_path.name}: {_table.schema.types}")
        if _table.schema.metadata[b"chromosome"].decode() != CHROMOSOME:
            raise ValueError(f"Wrong chromosome metadata in {_path.name}")
        if _table.num_rows != int(_table.schema.metadata[b"detected_loci"]):
            raise ValueError(f"Row count/detection metadata mismatch in {_path.name}")
        if set(_table["chr"].to_pylist()) - {CHROMOSOME}:
            raise ValueError(f"Wrong chromosome value in {_path.name}")
        if not set(_table["coord"].to_pylist()).issubset(set(expected_starts[_key])):
            raise ValueError(f"Unknown genomic start in {_path.name}")
        if _table["coord"].to_numpy(zero_copy_only=False).tolist() != sorted(
            set(_table["coord"].to_pylist())
        ):
            raise ValueError(f"Genomic starts are not strictly increasing in {_path.name}")

        _stat = aggregate[_key]
        _stat["files"] += 1
        _stat["rows"] += _table.num_rows
        _stat["min_rows_per_file"] = (
            _table.num_rows
            if _stat["min_rows_per_file"] is None
            else min(_stat["min_rows_per_file"], _table.num_rows)
        )
        _stat["max_rows_per_file"] = (
            _table.num_rows
            if _stat["max_rows_per_file"] is None
            else max(_stat["max_rows_per_file"], _table.num_rows)
        )
        for _axis in ("x", "y", "z"):
            _values = _table[_axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(_values).all():
                raise ValueError(f"Nonfinite {_axis} in {_path.name}")
            if _values.size:
                _stat[f"{_axis}_min"] = min(
                    _stat[f"{_axis}_min"], float(_values.min())
                )
                _stat[f"{_axis}_max"] = max(
                    _stat[f"{_axis}_max"], float(_values.max())
                )
        if first_example is None:
            first_example = _table.slice(0, 8)

    validation_summary = [
        {"tracing_scheme": _key, **_values} for _key, _values in aggregate.items()
    ]
    return aggregate, expected_starts, first_example, validation_summary


@app.cell
def _(conversion_stats, converted_paths, first_example, mo, validation_summary):
    exported_bytes = sum(path.stat().st_size for path in converted_paths)
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(converted_paths):,}** files containing "
                f"**{sum(row['retained_rows'] for row in conversion_stats):,}** measured "
                f"loci. Exported size: **{exported_bytes / 1024**2:,.1f} MiB**. "
                "Coordinates below are in µm."
            ),
            mo.ui.table(validation_summary),
            mo.md("First rows of the first output (genomic positions are mm9 bp):"),
            mo.ui.table(first_example.to_pylist() if first_example is not None else []),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
