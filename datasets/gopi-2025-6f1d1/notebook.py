# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import hashlib
    import io
    import urllib.request
    import zipfile
    from collections import Counter
    from pathlib import Path

    import marimo as mo
    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc

    return Counter, Path, hashlib, io, ipc, mo, np, pa, urllib, zipfile


@app.cell
def _(mo):
    mo.md(r"""
    # In silico nanoscope: reduced Nanog-locus structures to Arrow

    This notebook converts the six reduced 200 kb *Nanog*-locus models in
    [Zenodo record 13958906](https://doi.org/10.5281/zenodo.13958906),
    accompanying Gopi et al., [*In silico* nanoscope to study the interplay
    of genome organization and transcription regulation](https://doi.org/10.1093/nar/gkaf189)
    (Nucleic Acids Research, 2025).

    Each output contains the 10,000 DNA pseudoatoms from mmCIF chain A at
    20 bp resolution. Coordinates remain in the published Ångström units.
    The 525 pre-initiation-complex centers of mass in the other chains are
    deliberately omitted because they are not sequential genomic bins.

    Set `MAX_STRUCTURES` to a small integer for a quick trial, or `None`
    to convert all six models (clusters 1, 1*, 2, 3, 4, and 5).
    """)


@app.cell
def _(Path):
    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"

    MAX_STRUCTURES = None

    ARCHIVE_NAME = "Insilico_Nanoscope.zip"
    ARCHIVE_URL = (
        "https://zenodo.org/api/records/13958906/files/"
        "Insilico_Nanoscope.zip/content"
    )
    ARCHIVE_SIZE = 1_163_865_555
    ARCHIVE_MD5 = "54e71d795a3a7a8e5e6244a56bf2251e"

    CHROMOSOME = "chr6"  # mm10
    LOCUS_START = 122_600_000  # 0-based start of the 200 kb modeled interval
    LOCUS_SIZE = 200_000
    BEAD_BP = 20

    MODEL_PREFIX = "Insilico_Nanoscope/200kb_Nanog_CG_models"
    ALL_MODELS = [
        ("cluster1", f"{MODEL_PREFIX}/Reduced_Representation_Cluster1.cif"),
        ("cluster1_star", f"{MODEL_PREFIX}/Reduced_Representation_Cluster1_.cif"),
        ("cluster2", f"{MODEL_PREFIX}/Reduced_Representation_Cluster2.cif"),
        ("cluster3", f"{MODEL_PREFIX}/Reduced_Representation_Cluster3.cif"),
        ("cluster4", f"{MODEL_PREFIX}/Reduced_Representation_Cluster4.cif"),
        ("cluster5", f"{MODEL_PREFIX}/Reduced_Representation_Cluster5.cif"),
    ]
    return (
        ALL_MODELS,
        ARCHIVE_MD5,
        ARCHIVE_NAME,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        BEAD_BP,
        CHROMOSOME,
        DATA_DIR,
        LOCUS_SIZE,
        LOCUS_START,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _(mo):
    mo.md(r"""
    ## 1. Download and verify the source archive

    The Zenodo archive is 1.164 GB (about 1.084 GiB). Downloading uses a
    temporary `.part` file, skips a verified existing download, and checks
    both the published byte count and MD5 checksum. Only this archive is
    downloaded; reduced models are read directly from the ZIP later.
    """)


@app.cell
def _(
    ARCHIVE_MD5,
    ARCHIVE_NAME,
    ARCHIVE_SIZE,
    ARCHIVE_URL,
    DATA_DIR,
    hashlib,
    urllib,
):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    archive_path = DATA_DIR / ARCHIVE_NAME

    def md5sum(path):
        digest = hashlib.md5()
        with path.open("rb") as source:
            while chunk := source.read(8 * 1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()

    download_needed = True
    if archive_path.exists():
        if (
            archive_path.stat().st_size == ARCHIVE_SIZE
            and md5sum(archive_path) == ARCHIVE_MD5
        ):
            print(f"Using verified download: {archive_path}")
            download_needed = False
        else:
            print("Existing archive is incomplete or fails verification; replacing it.")
            archive_path.unlink()

    if download_needed:
        request = urllib.request.Request(
            ARCHIVE_URL,
            method="HEAD",
            headers={"User-Agent": "gopi-2025-arrow-converter/1.0"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            remote_size = int(response.headers.get("Content-Length", "0"))
        if remote_size != ARCHIVE_SIZE:
            raise RuntimeError(
                f"Zenodo reports {remote_size:,} bytes; expected {ARCHIVE_SIZE:,}. "
                "The record may have changed, so verify before converting."
            )
        if remote_size > 5 * 1024**3:
            raise RuntimeError("Refusing to download a file larger than 5 GiB")

        temporary_path = archive_path.with_suffix(archive_path.suffix + ".part")
        request = urllib.request.Request(
            ARCHIVE_URL, headers={"User-Agent": "gopi-2025-arrow-converter/1.0"}
        )
        with (
            urllib.request.urlopen(request, timeout=120) as response,
            temporary_path.open("wb") as target,
        ):
            downloaded = 0
            next_report = 128 * 1024**2
            while chunk := response.read(8 * 1024**2):
                target.write(chunk)
                downloaded += len(chunk)
                if downloaded >= next_report:
                    print(f"Downloaded {downloaded / 1024**3:.2f} GiB", flush=True)
                    next_report += 128 * 1024**2

        if downloaded != ARCHIVE_SIZE or md5sum(temporary_path) != ARCHIVE_MD5:
            temporary_path.unlink(missing_ok=True)
            raise RuntimeError("Downloaded archive failed size or MD5 verification")
        temporary_path.replace(archive_path)
        print(f"Downloaded and verified {archive_path} ({downloaded:,} bytes)")
    return (archive_path,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 2. Inspect the archive inventory

    The six reduced models are present alongside much larger energy-minimized
    and equilibrated all-residue models. The large models mix DNA, histones,
    and regulatory proteins, so mapping every atom to a genomic bead would
    be misleading. This notebook targets the reduced DNA representation.

    The deposit README specifies mm10 `chr6:122600000–122800000`, chain A
    as 20 bp DNA, and coordinates in Ångström. It identifies `Cluster1_`
    as “Model 1*” in the manuscript.
    """)


@app.cell
def _(ALL_MODELS, MAX_STRUCTURES, archive_path, mo, zipfile):
    if MAX_STRUCTURES is not None and MAX_STRUCTURES < 0:
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_models = (
        ALL_MODELS if MAX_STRUCTURES is None else ALL_MODELS[:MAX_STRUCTURES]
    )

    with zipfile.ZipFile(archive_path) as _source_zip:
        archive_names = set(_source_zip.namelist())
        missing = [member for _, member in ALL_MODELS if member not in archive_names]
        if missing:
            raise FileNotFoundError(f"Reduced models missing from archive: {missing}")
        inventory = [
            {
                "structure": name,
                "compressed_bytes": _source_zip.getinfo(member).compress_size,
                "uncompressed_bytes": _source_zip.getinfo(member).file_size,
                "selected": (name, member) in selected_models,
            }
            for name, member in ALL_MODELS
        ]

    print(f"Selected {len(selected_models)} of {len(ALL_MODELS)} reduced models")
    display = mo.ui.table(inventory)
    display
    return (selected_models,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. Convert DNA pseudoatoms to Arrow IPC

    The parser reads the `_atom_site` loop by column name and keeps only
    `auth_asym_id == "A"`. It takes Cartesian coordinates as published and
    assigns 0-based, half-open 20 bp intervals in DNA record order:

    `coord = 122600000 + 20 * record_index`.

    All six files contain exactly 10,000 DNA records but their supplied
    sequence indices end `…, 9997, 9998, 10000` (index 9999 is absent).
    Multiplying those labels directly would place the last bead at
    122800000, outside the modeled interval. Record-order mapping instead
    yields starts from 122600000 through 122799980, exactly covering the
    200 kb locus. This is an inference from the locus size and bead size;
    the deposit does not independently state strand orientation.

    Each `out/<structure>.arrow` is written with `pyarrow.ipc.new_file` and
    has columns `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64).
    The H3K27Ac values stored as mmCIF B-factors are not part of this basic
    structural schema and are not copied.
    """)


@app.cell
def _(
    BEAD_BP,
    CHROMOSOME,
    Counter,
    LOCUS_SIZE,
    LOCUS_START,
    OUT_DIR,
    archive_path,
    io,
    ipc,
    mo,
    np,
    pa,
    selected_models,
    zipfile,
):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    expected_beads = LOCUS_SIZE // BEAD_BP
    conversion_summary = []
    written_files = []

    def read_dna(source_zip, member):
        """Read only chain-A atom records from one reduced mmCIF member."""
        coordinates = []
        source_indices = []
        model_numbers = set()
        chain_counts = Counter()

        with source_zip.open(member) as raw:
            with io.TextIOWrapper(raw, encoding="utf-8") as lines:
                iterator = iter(lines)
                headers = []
                for line in iterator:
                    if line.strip() == "_atom_site.group_PDB":
                        headers = [line.strip()]
                        break
                if not headers:
                    raise ValueError(f"No _atom_site loop found in {member}")

                first_row = None
                for line in iterator:
                    stripped = line.strip()
                    if stripped.startswith("_atom_site."):
                        headers.append(stripped)
                    elif stripped:
                        first_row = stripped
                        break
                columns = {name: index for index, name in enumerate(headers)}
                required = {
                    "_atom_site.auth_asym_id",
                    "_atom_site.auth_seq_id",
                    "_atom_site.Cartn_x",
                    "_atom_site.Cartn_y",
                    "_atom_site.Cartn_z",
                    "_atom_site.pdbx_PDB_model_num",
                }
                if not required.issubset(columns):
                    raise ValueError(f"Missing required mmCIF columns in {member}")

                def process_row(row):
                    fields = row.split()
                    if len(fields) != len(headers):
                        raise ValueError(f"Malformed _atom_site row in {member}: {row}")
                    chain = fields[columns["_atom_site.auth_asym_id"]]
                    chain_counts[chain] += 1
                    if chain != "A":
                        return
                    coordinates.append(
                        [
                            float(fields[columns["_atom_site.Cartn_x"]]),
                            float(fields[columns["_atom_site.Cartn_y"]]),
                            float(fields[columns["_atom_site.Cartn_z"]]),
                        ]
                    )
                    source_indices.append(
                        int(fields[columns["_atom_site.auth_seq_id"]])
                    )
                    model_numbers.add(
                        fields[columns["_atom_site.pdbx_PDB_model_num"]]
                    )

                if first_row is None:
                    raise ValueError(f"Empty _atom_site loop in {member}")
                process_row(first_row)
                for line in iterator:
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        break
                    process_row(stripped)

        if len(coordinates) != expected_beads:
            raise ValueError(
                f"{member}: found {len(coordinates)} DNA beads, "
                f"expected {expected_beads}"
            )
        if model_numbers != {"1"}:
            raise ValueError(f"{member}: expected one model, found {model_numbers}")
        xyz = np.asarray(coordinates, dtype=np.float64)
        if not np.isfinite(xyz).all():
            raise ValueError(f"{member}: non-finite DNA coordinates")
        return xyz, source_indices, chain_counts

    with zipfile.ZipFile(archive_path) as _source_zip:
        for structure_name, member in selected_models:
            xyz, source_indices, chain_counts = read_dna(_source_zip, member)
            bead_count = xyz.shape[0]
            genomic_starts = LOCUS_START + BEAD_BP * np.arange(
                bead_count, dtype=np.int64
            )
            metadata = {
                b"title": f"200 kb Nanog locus, {structure_name}".encode(),
                b"paper_doi": b"10.1093/nar/gkaf189",
                b"data_doi": b"10.5281/zenodo.13958906",
                b"source_file": member.encode(),
                b"genome_assembly": b"mm10",
                b"locus": b"chr6:122600000-122800000 (0-based, half-open)",
                b"bead_size_bp": str(BEAD_BP).encode(),
                b"coordinate_units": b"angstrom",
                b"mapping": b"chain A DNA pseudoatoms in file record order",
                b"excluded_chains": b"PIC centers of mass (non-genomic-bin particles)",
            }
            _table = pa.Table.from_arrays(
                [
                    pa.array(xyz[:, 0], type=pa.float64()),
                    pa.array(xyz[:, 1], type=pa.float64()),
                    pa.array(xyz[:, 2], type=pa.float64()),
                    pa.array([CHROMOSOME] * bead_count, type=pa.string()),
                    pa.array(genomic_starts, type=pa.int64()),
                ],
                names=["x", "y", "z", "chr", "coord"],
                metadata=metadata,
            )

            output_path = OUT_DIR / f"{structure_name}.arrow"
            temporary_output = output_path.with_suffix(".arrow.tmp")
            with ipc.new_file(str(temporary_output), _table.schema) as writer:
                writer.write_table(_table)
            temporary_output.replace(output_path)
            written_files.append(output_path)

            summary = {
                "structure": structure_name,
                "rows": bead_count,
                "x_range_A": f"{xyz[:, 0].min():.2f} … {xyz[:, 0].max():.2f}",
                "y_range_A": f"{xyz[:, 1].min():.2f} … {xyz[:, 1].max():.2f}",
                "z_range_A": f"{xyz[:, 2].min():.2f} … {xyz[:, 2].max():.2f}",
                "first_coord": int(genomic_starts[0]),
                "last_coord": int(genomic_starts[-1]),
                "last_source_index": source_indices[-1],
                "excluded_PIC_rows": sum(chain_counts.values()) - bead_count,
                "arrow_bytes": output_path.stat().st_size,
            }
            conversion_summary.append(summary)
            print(
                f"Wrote {output_path.name}: {bead_count:,} DNA beads; "
                f"x={summary['x_range_A']} Å, y={summary['y_range_A']} Å, "
                f"z={summary['z_range_A']} Å"
            )

    conversion_display = mo.vstack(
        [
            mo.md(f"### Converted {len(written_files)} structures"),
            mo.ui.table(conversion_summary),
        ]
    )
    conversion_display
    return (written_files,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 4. Read back and validate the Arrow files

    This checks the IPC schema, row counts, finite coordinates, chromosome,
    and inferred genomic starts. A preview of the first converted structure
    is shown below; the printed ranges above make script runs easy to inspect.
    """)


@app.cell
def _(
    BEAD_BP,
    CHROMOSOME,
    LOCUS_SIZE,
    LOCUS_START,
    ipc,
    mo,
    np,
    pa,
    written_files,
):
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
    }
    preview_rows = []
    validated_summaries = []

    for path in written_files:
        with pa.memory_map(str(path), "r") as source:
            _table = ipc.open_file(source).read_all()
        if _table.schema.names != list(expected_types):
            raise ValueError(f"Unexpected columns in {path}: {_table.schema.names}")
        for name, expected_type in expected_types.items():
            if _table.schema.field(name).type != expected_type:
                raise TypeError(f"{path}: {name} is not {expected_type}")

        expected_rows = LOCUS_SIZE // BEAD_BP
        if _table.num_rows != expected_rows:
            raise ValueError(f"{path}: {_table.num_rows} rows, expected {expected_rows}")
        coordinates = np.column_stack(
            [_table[name].to_numpy(zero_copy_only=False) for name in ("x", "y", "z")]
        )
        if not np.isfinite(coordinates).all():
            raise ValueError(f"{path}: non-finite coordinates")
        if set(_table["chr"].to_pylist()) != {CHROMOSOME}:
            raise ValueError(f"{path}: unexpected chromosome values")
        expected_starts = LOCUS_START + BEAD_BP * np.arange(
            expected_rows, dtype=np.int64
        )
        if not np.array_equal(
            _table["coord"].to_numpy(zero_copy_only=False), expected_starts
        ):
            raise ValueError(f"{path}: genomic starts do not match 20 bp record order")

        validated_summaries.append(
            {
                "file": path.name,
                "rows": _table.num_rows,
                "coord_start": int(expected_starts[0]),
                "coord_end": int(expected_starts[-1] + BEAD_BP),
                "units": _table.schema.metadata[b"coordinate_units"].decode(),
            }
        )
        if not preview_rows:
            preview_rows = _table.slice(0, 5).to_pylist()

    print(f"Read back and validated {len(written_files)} Arrow IPC files")
    validation_display = mo.vstack(
        [
            mo.ui.table(validated_summaries),
            mo.md("**First five rows of the first structure**"),
            mo.ui.table(preview_rows),
        ]
    )
    validation_display


if __name__ == "__main__":
    app.run()
