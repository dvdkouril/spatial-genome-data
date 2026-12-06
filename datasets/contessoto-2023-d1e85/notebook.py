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
        # Contessoto et al. (2023): NDB chromosome structures to Arrow

        Convert the `Contessoto_etal_NatComm_2023` collection from the
        [Nucleome Data Bank](https://ndb.rice.edu) for **“Interphase chromosomes of
        the Aedes aegypti mosquito are liquid crystalline and can sense mechanical
        cues”** ([10.1038/s41467-023-35909-2](https://doi.org/10.1038/s41467-023-35909-2)).
        The nine small OpenMiChroM-CNDB v2 files hold 12 coordinate frames. Each frame
        becomes one Apache Arrow IPC file for uchimata.

        Coordinates are copied verbatim (the CNDB headers call them nanometers). The
        embedded `genomic_position` arrays are only bead indices, so they are **not**
        copied as base-pair positions. Instead, the paper's 100 kb-per-bead resolution
        and the chain boundaries documented below are used where they are unambiguous.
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

    # None converts all 12 frames. Set to a small non-negative integer for a trial.
    MAX_STRUCTURES = None
    BP_PER_BEAD = 100_000
    SOURCE_ROOT = "https://ndb.rice.edu/d/Contessoto_etal_NatComm_2023/"

    # kind controls the genomic mapping. Frame names are root-level HDF5 datasets.
    SOURCES = (
        ("Human_L0.cndb", 107_192, "human_parameters", ("1",)),
        ("Human_L0+0.3L0.cndb", 107_342, "human_parameters", ("1",)),
        ("Human_L0-0.3L0.cndb", 106_827, "human_parameters", ("1",)),
        ("Mosq_Full_Nucleus.cndb", 640_466, "full_nucleus", ("1",)),
        ("Mosq_L0.cndb", 136_470, "chromosome1", ("1", "2")),
        ("Mosq_L0+0.3L0.cndb", 137_156, "chromosome1", ("1", "2")),
        ("Mosq_L0-0.3L0.cndb", 136_153, "chromosome1", ("1", "2")),
        ("Mosq_Quenched_C1.cndb", 107_078, "chromosome1", ("1",)),
        ("Mosq_Quenched_C1_coarsened.cndb", 33_052, "coarsened", ("1",)),
    )
    return BASE_DIR, BP_PER_BEAD, DATA_DIR, MAX_STRUCTURES, OUT_DIR, Path, SOURCES, SOURCE_ROOT


@app.cell
def _(MAX_STRUCTURES, Path, SOURCES):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    all_structures = [
        {
            "source": filename,
            "expected_bytes": expected_bytes,
            "kind": kind,
            "frame": frame,
            "name": f"{Path(filename).stem}_frame_{frame}",
        }
        for filename, expected_bytes, kind, frames in SOURCES
        for frame in frames
    ]
    selected_structures = (
        all_structures if MAX_STRUCTURES is None else all_structures[:MAX_STRUCTURES]
    )
    selected_names = [structure["name"] for structure in selected_structures]
    if len(selected_names) != len(set(selected_names)):
        raise ValueError("Output structure names are not unique")
    return all_structures, selected_structures


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download the nine CNDB files

        Only files needed by the selected structures are fetched, into `data/` beside the
        notebook. Complete cached files are reused, sizes are checked, and partial downloads
        do not replace valid files. NDB's certificate chain was not accepted by the standard
        CA bundle in the development environment; if that happens, the downloader retries
        these fixed NDB HTTPS URLs without certificate verification and emits a warning.
        Remove that fallback if your environment requires strict TLS verification.
        """
    )
    return


@app.cell
def _():
    import shutil
    import ssl
    import warnings
    from urllib.error import URLError
    from urllib.parse import quote
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        """Download one small CNDB file atomically, or reuse its complete cache."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size} bytes; expected "
                    f"{expected_size}. Delete it and run this cell again."
                )
            return "cached"

        request = Request(url, headers={"User-Agent": "contessoto-2023-arrow-converter/1.0"})
        try:
            response = urlopen(request, timeout=90)
        except URLError as error:
            if not isinstance(error.reason, ssl.SSLError):
                raise
            warnings.warn(
                f"TLS verification failed for {url}; retrying this fixed NDB URL "
                "without certificate verification.",
                stacklevel=2,
            )
            response = urlopen(
                request, timeout=90, context=ssl._create_unverified_context()
            )

        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with response, temporary.open("wb") as output:
                if int(response.headers.get("Content-Length", expected_size)) > 5_000_000_000:
                    raise ValueError(f"Refusing unexpectedly large file: {url}")
                shutil.copyfileobj(response, output)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size} bytes; "
                    f"expected {expected_size}."
                )
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return download_file, quote


@app.cell
def _(DATA_DIR, SOURCE_ROOT, download_file, quote, selected_structures):
    download_status = []
    selected_sources = dict.fromkeys(item["source"] for item in selected_structures)
    for _filename in selected_sources:
        item = next(item for item in selected_structures if item["source"] == _filename)
        url = SOURCE_ROOT + quote(_filename)
        status = download_file(url, DATA_DIR / _filename, item["expected_bytes"])
        download_status.append(
            {"file": _filename, "bytes": item["expected_bytes"], "status": status}
        )
    download_status
    return download_status, selected_sources


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Inspect CNDB frames and derive genomic positions

        All selected files use root-level numeric datasets (`/1`, `/2`) with one `(N, 3)`
        float32 coordinate array per frame. `/types` holds chromatin types and `/Header`
        supplies the format metadata. `genomic_position_provenance=bead_index_only` on
        every file confirms that `/genomic_position` is not a bp mapping.

        For ordinary mosquito chromosome 1 models, the final `UN` particle is a non-genomic
        helper and is removed; the remaining 3,109 beads receive starts 0, 100000, … bp.
        The full nucleus similarly has one terminal `UN` particle. Its six remaining chains
        have lengths 3,109, 4,745, 4,098, 3,109, 4,745, 4,098, separated by large coordinate
        gaps. They are labeled chromosomes 1, 2, 3, 1, 2, 3, and positions restart within
        each chain. Homolog maternal/paternal identity is not retained or guessed.

        The coarsened chromosome keeps `chr=1` but has no `coord`: its 314 geometric
        segments cannot be reconciled with a simple ten-bead grouping of 3,109 loci.
        `Human_*` files are human-MiChroM-parameter comparison chains (with the same bead
        count and A/B mask as mosquito chromosome 1), not securely mapped human-genome
        structures; their outputs therefore contain only `x`, `y`, `z`.
        """
    )
    return


@app.cell
def _(BP_PER_BEAD):
    import numpy as np

    FULL_NUCLEUS_LENGTHS = (3_109, 4_745, 4_098, 3_109, 4_745, 4_098)
    FULL_NUCLEUS_CHROMS = ("1", "2", "3", "1", "2", "3")

    def decode_types(dataset):
        values = dataset[...]
        return np.char.decode(values, "utf-8") if values.dtype.kind == "S" else values.astype(str)

    def genomic_mapping(kind, xyz, types):
        """Return retained XYZ, chromosome strings, starts, mapping note, dropped count."""
        if kind == "human_parameters":
            if len(xyz) != 3_109:
                raise ValueError(f"Unexpected human-parameter chain length: {len(xyz)}")
            return xyz, None, None, "not assigned (human-parameter comparison chain)", 0

        if kind == "chromosome1":
            if len(xyz) != 3_110 or types[-1] != "UN":
                raise ValueError("Expected 3,109 chromosome-1 beads and a terminal UN particle")
            coords = np.arange(3_109, dtype=np.int64) * BP_PER_BEAD
            return (
                xyz[:-1],
                np.full(3_109, "1", dtype=object),
                coords,
                "0-based chr1 bead starts: 100000 * bead index; terminal UN removed",
                1,
            )

        if kind == "full_nucleus":
            if len(xyz) != sum(FULL_NUCLEUS_LENGTHS) + 1 or types[-1] != "UN":
                raise ValueError("Unexpected full-nucleus bead count or terminal particle")
            retained = xyz[:-1]
            gaps = np.linalg.norm(np.diff(retained, axis=0), axis=1)
            boundaries = np.cumsum(FULL_NUCLEUS_LENGTHS)[:-1] - 1
            largest_gaps = np.sort(np.argsort(gaps)[-len(boundaries):])
            if not np.array_equal(largest_gaps, boundaries):
                raise ValueError("The five largest gaps do not match the expected chain boundaries")
            chroms = np.concatenate(
                [np.full(length, chrom, dtype=object)
                 for length, chrom in zip(FULL_NUCLEUS_LENGTHS, FULL_NUCLEUS_CHROMS)]
            )
            coords = np.concatenate(
                [np.arange(length, dtype=np.int64) * BP_PER_BEAD
                 for length in FULL_NUCLEUS_LENGTHS]
            )
            return retained, chroms, coords, "six chains 1,2,3,1,2,3; 100 kb starts reset per chain", 1

        if kind == "coarsened":
            if len(xyz) != 314:
                raise ValueError(f"Unexpected coarsened segment count: {len(xyz)}")
            return (
                xyz,
                np.full(len(xyz), "1", dtype=object),
                None,
                "chr1 only; no exact segment-to-locus lookup is stored",
                0,
            )
        raise ValueError(f"Unknown mapping kind: {kind}")

    return FULL_NUCLEUS_LENGTHS, decode_types, genomic_mapping, np


@app.cell
def _(DATA_DIR, SOURCES, decode_types, selected_sources):
    import h5py

    layout = []
    source_specs = {filename: (kind, frames) for filename, _, kind, frames in SOURCES}
    for _filename in selected_sources:
        with h5py.File(DATA_DIR / _filename, "r") as handle:
            actual_frames = sorted((key for key in handle.keys() if key.isdigit()), key=int)
            _, expected_frames = source_specs[_filename]
            if not set(expected_frames).issubset(actual_frames):
                raise ValueError(f"Missing expected frames in {_filename}: {actual_frames}")
            if handle.attrs.get("genomic_position_provenance") != "bead_index_only":
                raise ValueError(f"Unexpected genomic-position provenance in {_filename}")
            types = decode_types(handle["types"])
            layout.append(
                {
                    "file": _filename,
                    "frames": ", ".join(actual_frames),
                    "beads_per_frame": handle[actual_frames[0]].shape[0],
                    "coordinate_units": handle["Header"].attrs.get("coordinate_units", "unknown"),
                    "UN_particles": int((types == "UN").sum()),
                    "provenance": handle.attrs["genomic_position_provenance"],
                }
            )
    layout
    return h5py, layout, source_specs


@app.cell
def _(genomic_mapping, h5py, mo, np):
    import pyarrow as pa

    def convert_frame(source_path, out_dir, item):
        with h5py.File(source_path, "r") as handle:
            xyz = np.asarray(handle[item["frame"]][...], dtype=np.float64)
            if xyz.ndim != 2 or xyz.shape[1] != 3:
                raise ValueError(f"Unexpected XYZ shape in {source_path}: {xyz.shape}")
            types_values = handle["types"][...]
            types = (
                np.char.decode(types_values, "utf-8")
                if types_values.dtype.kind == "S"
                else types_values.astype(str)
            )
            units = str(handle["Header"].attrs.get("coordinate_units", "unknown"))
            provenance = str(handle.attrs["genomic_position_provenance"])

        retained, chroms, coords, mapping_note, dropped = genomic_mapping(
            item["kind"], xyz, types
        )
        if not np.isfinite(retained).all():
            raise ValueError(f"Non-finite coordinates in {source_path} frame {item['frame']}")

        arrays = [pa.array(retained[:, axis], type=pa.float64()) for axis in range(3)]
        names = ["x", "y", "z"]
        if chroms is not None:
            arrays.append(pa.array(chroms.tolist(), type=pa.string()))
            names.append("chr")
        if coords is not None:
            arrays.append(pa.array(coords, type=pa.int64()))
            names.append("coord")

        metadata = {
            b"paper_doi": b"10.1038/s41467-023-35909-2",
            b"ndb_collection": b"Contessoto_etal_NatComm_2023",
            b"source_file": source_path.name.encode(),
            b"source_frame": item["frame"].encode(),
            b"source_bead_count": str(len(xyz)).encode(),
            b"excluded_terminal_UN_particles": str(dropped).encode(),
            b"coordinate_units": units.encode(),
            b"coordinates": b"copied without scaling from CNDB",
            b"cndb_genomic_position_provenance": provenance.encode(),
            b"genomic_mapping": mapping_note.encode(),
        }
        table = pa.Table.from_arrays(arrays, names=names)
        table = table.replace_schema_metadata(metadata)
        destination = out_dir / f"{item['name']}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

        coord_range = None if coords is None else (int(coords.min()), int(coords.max()))
        return {
            "structure": item["name"],
            "source": f"{source_path.name}:/{item['frame']}",
            "source_beads": len(xyz),
            "rows": table.num_rows,
            "columns": ", ".join(table.column_names),
            "coord_range": coord_range,
            "arrow_file": destination,
        }

    return convert_frame, pa


@app.cell
def _(DATA_DIR, OUT_DIR, convert_frame, selected_structures):
    conversions = [
        convert_frame(DATA_DIR / item["source"], OUT_DIR, item)
        for item in selected_structures
    ]
    conversions
    return (conversions,)


@app.cell
def _(MAX_STRUCTURES, all_structures, conversions, mo):
    mo.vstack(
        [
            mo.md(
                f"Selected **{len(conversions)}** of **{len(all_structures)}** structures "
                f"(MAX_STRUCTURES={MAX_STRUCTURES!r})."
            ),
            mo.ui.table([{key: str(value) for key, value in row.items()} for row in conversions]),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Validate the Arrow files

        Read each IPC file back, check column types and row counts, require finite XYZ
        values, and report coordinate ranges. Genomic starts are int64 bp positions;
        coordinates remain the published source values and have not been rescaled.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    validation = []
    example_rows = None
    for record in conversions:
        path = record["arrow_file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count changed during IPC writing")
        for column in ("x", "y", "z"):
            if table.schema.field(column).type != pa.float64():
                raise TypeError(f"{path.name}: {column} is not float64")
        if "chr" in table.column_names and table.schema.field("chr").type != pa.string():
            raise TypeError(f"{path.name}: chr is not string")
        if "coord" in table.column_names and table.schema.field("coord").type != pa.int64():
            raise TypeError(f"{path.name}: coord is not int64")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} coordinates")
            ranges[column] = (float(values.min()), float(values.max()))
        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "columns": ", ".join(table.column_names),
                "x_range": f"{ranges['x'][0]:.3f} … {ranges['x'][1]:.3f}",
                "y_range": f"{ranges['y'][0]:.3f} … {ranges['y'][1]:.3f}",
                "z_range": f"{ranges['z'][0]:.3f} … {ranges['z'][1]:.3f}",
                "coord_range": record["coord_range"],
            }
        )
        if example_rows is None:
            example_rows = table.slice(0, 3).to_pylist()
    return example_rows, validation


@app.cell
def _(example_rows, mo, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow files with "
                f"**{sum(row['rows'] for row in validation):,}** retained beads in total."
            ),
            mo.ui.table(validation),
            mo.md("First three rows of the first output:"),
            mo.ui.table(example_rows or []),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
