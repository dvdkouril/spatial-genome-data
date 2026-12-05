# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "numpy", "pyarrow"]
# ///

import marimo

__generated_with = "0.19.11"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    return (mo,)


@app.cell
def _(mo):
    mo.md(
        """
        # Du et al. (2025): single-cell chromatin conformations

        Convert the 3D coordinates deposited with **“Structural basis of
        differential gene expression at eQTLs loci from high-resolution ensemble
        models of 3D single-cell chromatin conformations”**
        ([doi:10.1093/bioinformatics/btaf050](https://doi.org/10.1093/bioinformatics/btaf050))
        to Arrow IPC files for uchimata.

        The [UIC Indigo dataset](https://indigo.uic.edu/articles/dataset/Interaction_data_of_3_loci_in_GM12878_HMEC_and_IMR90/24992874)
        contains 50,000 simulated conformations for each of three loci in each of
        GM12878, HMEC, and IMR90: **450,000 structures in total**. Every bead is
        5 kb. We keep the published coordinates unchanged and derive `chr` and
        `coord` from the archive paths.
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

    # Set to an integer for a small run, or None to convert all 450,000 models.
    # A limited run is distributed across the nine cell-line/locus ensembles.
    MAX_STRUCTURES = None

    ARCHIVE_URL = "https://ndownloader.figshare.com/files/44031000"
    ARCHIVE_PATH = DATA_DIR / "3d_chromatin_data.tar.gz"
    ARCHIVE_SIZE = 322_263_458
    ARCHIVE_MD5 = "3346a81722d07175fffd75e5a5d12d71"
    README_URL = "https://ndownloader.figshare.com/files/44030892"
    README_PATH = DATA_DIR / "source_README.md"
    README_SIZE = 1_231
    README_MD5 = "0630dd359ad69d9ddb64d7cb508b80df"

    CELL_LINES = {"GM": "GM12878", "H": "HMEC", "IMR": "IMR90"}
    LOCI = (("chr2", 230_805_000, 231_690_000),
            ("chr16", 85_845_000, 86_580_000),
            ("chr18", 10_530_000, 11_160_000))
    BEAD_SIZE = 5_000
    return (
        ARCHIVE_MD5,
        ARCHIVE_PATH,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        BEAD_SIZE,
        CELL_LINES,
        LOCI,
        MAX_STRUCTURES,
        OUT_DIR,
        README_MD5,
        README_PATH,
        README_SIZE,
        README_URL,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download and verify the source archive

        Only the 307 MiB coordinate archive and the 1.2 KiB source README are
        downloaded. The separate `specific_interactions.tar.gz` contains contact
        tables, not 3D coordinates, so it is not needed. Existing files are
        reused after checking their sizes and MD5 hashes.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_MD5,
    ARCHIVE_PATH,
    ARCHIVE_SIZE,
    ARCHIVE_URL,
    README_MD5,
    README_PATH,
    README_SIZE,
    README_URL,
):
    import hashlib
    import urllib.request

    def md5sum(path):
        digest = hashlib.md5()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def download_file(url, destination, expected_size, expected_md5):
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(f"Unexpected size for existing file: {destination}")
            if md5sum(destination) != expected_md5:
                raise ValueError(f"MD5 mismatch for existing file: {destination}")
            print(f"Using existing {destination.name} ({expected_size:,} bytes)")
            return

        temporary = destination.with_name(destination.name + ".part")
        digest = hashlib.md5()
        received = 0
        print(f"Downloading {destination.name} ({expected_size:,} bytes)")
        request = urllib.request.Request(
            url, headers={"User-Agent": "marimo-dataset-converter/1.0"}
        )
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as handle:
            while chunk := response.read(8 * 1024 * 1024):
                handle.write(chunk)
                digest.update(chunk)
                received += len(chunk)
        if received != expected_size:
            raise ValueError(f"Downloaded {received:,} bytes; expected {expected_size:,}")
        if digest.hexdigest() != expected_md5:
            raise ValueError(f"MD5 mismatch for downloaded file: {destination.name}")
        temporary.replace(destination)
        print(f"Saved and verified {destination.name}")

    download_file(README_URL, README_PATH, README_SIZE, README_MD5)
    download_file(ARCHIVE_URL, ARCHIVE_PATH, ARCHIVE_SIZE, ARCHIVE_MD5)
    return


@app.cell
def _(mo, MAX_STRUCTURES):
    limit_text = "all 450,000" if MAX_STRUCTURES is None else f"at most {MAX_STRUCTURES:,}"
    mo.md(
        f"""
        ## Convert structures directly from the tarball

        This run converts **{limit_text} structures**. Files are read in streaming
        mode, so the 450,000 text files are never extracted to disk. Each output
        is named `<cell>.<chromosome>.<locus_start>.<locus_end>.<model_id>.arrow`
        and has `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64).
        `coord` is `locus_start + row_index * 5000`.

        Writing is atomic per structure. A full run creates 450,000 Arrow files;
        allow several GB of disk space and enough free inodes.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_PATH,
    BEAD_SIZE,
    CELL_LINES,
    LOCI,
    MAX_STRUCTURES,
    OUT_DIR,
):
    import math
    import re
    import tarfile

    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc

    member_pattern = re.compile(
        r"(?:^|/)posi_data/(?P<cell>GM|H|IMR)\."
        r"(?P<chr>chr[0-9]+)\.(?P<start>[0-9]+)\.(?P<end>[0-9]+)/"
        r"(?P=cell)\.(?P<model>[0-9]+)\.txt$"
    )
    group_count = len(CELL_LINES) * len(LOCI)
    models_per_group = (
        None
        if MAX_STRUCTURES is None
        else max(1, math.ceil(MAX_STRUCTURES / group_count))
    )
    expected_loci = {
        (chrom, start, end): (end - start) // BEAD_SIZE for chrom, start, end in LOCI
    }
    stats = {}

    def convert_member(tar, member, match):
        cell = match.group("cell")
        chrom = match.group("chr")
        locus_start = int(match.group("start"))
        locus_end = int(match.group("end"))
        model_id = int(match.group("model"))
        expected_rows = expected_loci.get((chrom, locus_start, locus_end))
        if expected_rows is None:
            raise ValueError(f"Unexpected locus in archive: {member.name}")

        source = tar.extractfile(member)
        if source is None:
            raise ValueError(f"Cannot read archive member: {member.name}")
        with source:
            coordinates = np.loadtxt(source, dtype=np.float64, ndmin=2)
        if coordinates.shape != (expected_rows, 3):
            raise ValueError(
                f"{member.name}: got shape {coordinates.shape}; "
                f"expected ({expected_rows}, 3)"
            )
        if not np.isfinite(coordinates).all():
            raise ValueError(f"Non-finite coordinate in {member.name}")

        group = f"{cell}.{chrom}.{locus_start}.{locus_end}"
        output_path = OUT_DIR / f"{group}.{model_id:05d}.arrow"
        temporary_path = output_path.with_name(output_path.name + ".tmp")
        genomic_starts = locus_start + np.arange(expected_rows, dtype=np.int64) * BEAD_SIZE
        table = pa.table(
            {
                "x": pa.array(coordinates[:, 0], type=pa.float64()),
                "y": pa.array(coordinates[:, 1], type=pa.float64()),
                "z": pa.array(coordinates[:, 2], type=pa.float64()),
                "chr": pa.array([chrom] * expected_rows, type=pa.string()),
                "coord": pa.array(genomic_starts, type=pa.int64()),
            }
        )
        try:
            with ipc.new_file(temporary_path, table.schema) as writer:
                writer.write_table(table)
            temporary_path.replace(output_path)
        finally:
            temporary_path.unlink(missing_ok=True)

        group_stats = stats.setdefault(
            group,
            {
                "cell_code": cell,
                "cell_line": CELL_LINES[cell],
                "chr": chrom,
                "locus_start": locus_start,
                "locus_end": locus_end,
                "structures": 0,
                "rows_per_structure": expected_rows,
                "x_min": math.inf, "x_max": -math.inf,
                "y_min": math.inf, "y_max": -math.inf,
                "z_min": math.inf, "z_max": -math.inf,
            },
        )
        group_stats["structures"] += 1
        for axis, name in enumerate(("x", "y", "z")):
            group_stats[f"{name}_min"] = min(
                group_stats[f"{name}_min"], float(coordinates[:, axis].min())
            )
            group_stats[f"{name}_max"] = max(
                group_stats[f"{name}_max"], float(coordinates[:, axis].max())
            )
        return output_path, expected_rows, coordinates

    converted = 0
    previews = []
    with tarfile.open(ARCHIVE_PATH, mode="r|gz") as tar:
        for member in tar:
            if not member.isfile():
                continue
            match = member_pattern.search(member.name)
            if match is None:
                continue
            if models_per_group is not None and int(match.group("model")) >= models_per_group:
                continue
            output_path, row_count, coordinates = convert_member(tar, member, match)
            converted += 1
            if len(previews) < 12:
                previews.append(
                    {
                        "file": output_path.name,
                        "rows": row_count,
                        "x_min": float(coordinates[:, 0].min()),
                        "x_max": float(coordinates[:, 0].max()),
                        "y_min": float(coordinates[:, 1].min()),
                        "y_max": float(coordinates[:, 1].max()),
                        "z_min": float(coordinates[:, 2].min()),
                        "z_max": float(coordinates[:, 2].max()),
                    }
                )
            if converted % 10_000 == 0:
                print(f"Converted {converted:,} structures")
            if MAX_STRUCTURES is not None and converted >= MAX_STRUCTURES:
                break

    if converted == 0:
        raise RuntimeError("No coordinate files matching the documented layout were found")
    if MAX_STRUCTURES is None:
        unexpected = {
            group: values["structures"]
            for group, values in stats.items()
            if values["structures"] != 50_000
        }
        if len(stats) != group_count or unexpected:
            raise RuntimeError(
                f"Expected 50,000 structures in each of {group_count} ensembles; "
                f"found counts: {unexpected}"
            )

    conversion_summary = pa.Table.from_pylist(
        [dict(group=group, **values) for group, values in sorted(stats.items())]
    )
    preview_table = pa.Table.from_pylist(previews)
    print(f"Converted {converted:,} structures into {OUT_DIR}")
    return conversion_summary, preview_table


@app.cell
def _(conversion_summary, mo, preview_table):
    for row in conversion_summary.to_pylist():
        print(row)
    mo.vstack(
        [
            mo.md("## Conversion summary"),
            conversion_summary,
            mo.md("### Coordinate ranges for the first structures"),
            preview_table,
        ]
    )
    return


if __name__ == "__main__":
    app.run()
