# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo>=0.26.1", "numpy", "pyarrow"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _(mo):
    mo.md(
        r"""
        # enhancer3D regional CIF models to Apache Arrow

        This notebook converts the regional 3D chromatin ensembles from
        Wlasnowolski et al., **“enhancer3D: 3D chromatin structures and
        enhancer-promoter distance profiles for archaic and modern human
        genomes”** ([DOI: 10.1093/nar/gkaf1256](https://doi.org/10.1093/nar/gkaf1256)).
        The source is the paper's [download page](https://3dgnome.mini.pw.edu.pl/download_enhancer3D/).

        Each CIF `ATOM` record is one polymer bead. The output coordinates are
        copied without rescaling (the paper describes them as arbitrary model
        units). The CIF converter discarded genomic positions, so the matching
        original `.hcm.smooth.txt` files are also downloaded. Their fourth data
        column supplies the exact hg38 bead start, with 1,000-bp spacing.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path
    import re
    import shutil
    import urllib.error
    import urllib.request
    import zipfile

    import marimo as mo
    import numpy as np
    import pyarrow as pa

    ROOT = Path(__file__).parent
    DATA_DIR = ROOT / "data"
    OUT_DIR = ROOT / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Global limit over all selected archives. None means every regional CIF.
    MAX_STRUCTURES = None
    # None means all nine regional archives. For batching, use e.g.
    # ARCHIVE_KEYS = ("HFFC6_Reference", "GM12878_Reference").
    ARCHIVE_KEYS = None
    OVERWRITE_OUTPUTS = False
    MAX_SINGLE_FILE_BYTES = 5_000_000_000  # Task limit: never fetch a larger file.
    USER_AGENT = "enhancer3D-arrow-converter/1.0"

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    return (
        ARCHIVE_KEYS,
        DATA_DIR,
        MAX_SINGLE_FILE_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        OVERWRITE_OUTPUTS,
        Path,
        USER_AGENT,
        mo,
        np,
        pa,
        re,
        shutil,
        urllib,
        zipfile,
    )


@app.cell
def _():
    SERVER = "https://3dgnome.mini.pw.edu.pl"
    DOWNLOAD_ROOT = SERVER + "/old/download/enhancer3D/download_models3D"
    POSITION_ROOT = SERVER + "/old/static/enhancer3D"

    # The position prefix intentionally has no `_mod`: the archive member root
    # below it distinguishes original (_Deni/_Nean) from modified (_mod) data.
    # Reference downloads are served from Deni and internally use a Deni root,
    # but their output names retain the download page's Reference label.
    ARCHIVE_SPECS = [
        {
            "key": "HFFC6_Reference",
            "cell": "HFFC6",
            "lineage": "Reference",
            "url": DOWNLOAD_ROOT + "/archaic/HFFC6/Deni/models3D_HFFC6_Reference.zip",
            "position_prefix": POSITION_ROOT + "/archaic/HFFC6/Deni/models3D_HFFC6_Deni",
            "size": 1_513_015_099,
            "structures": 35_100,
        },
        {
            "key": "HFFC6_Denisovan",
            "cell": "HFFC6",
            "lineage": "Denisovan",
            "url": DOWNLOAD_ROOT + "/archaic/HFFC6/Deni/models3D_HFFC6_Denisovan.zip",
            "position_prefix": POSITION_ROOT + "/archaic/HFFC6/Deni/models3D_HFFC6_Deni",
            "size": 1_597_676_963,
            "structures": 35_500,
        },
        {
            "key": "HFFC6_Neanderthal",
            "cell": "HFFC6",
            "lineage": "Neanderthal",
            "url": DOWNLOAD_ROOT + "/archaic/HFFC6/Nean/models3D_HFFC6_Neanderthal.zip",
            "position_prefix": POSITION_ROOT + "/archaic/HFFC6/Nean/models3D_HFFC6_Nean",
            "size": 1_537_281_398,
            "structures": 34_000,
        },
        {
            "key": "GM12878_Reference",
            "cell": "GM12878",
            "lineage": "Reference",
            "url": DOWNLOAD_ROOT + "/archaic/GM12878/Deni/models3D_GM12878_Reference.zip",
            "position_prefix": POSITION_ROOT + "/archaic/GM12878/Deni/models3D_GM12878_Deni",
            "size": 1_737_350_266,
            "structures": 37_100,
        },
        {
            "key": "GM12878_Denisovan",
            "cell": "GM12878",
            "lineage": "Denisovan",
            "url": DOWNLOAD_ROOT + "/archaic/GM12878/Deni/models3D_GM12878_Denisovan.zip",
            "position_prefix": POSITION_ROOT + "/archaic/GM12878/Deni/models3D_GM12878_Deni",
            "size": 1_812_343_099,
            "structures": 37_300,
        },
        {
            "key": "GM12878_Neanderthal",
            "cell": "GM12878",
            "lineage": "Neanderthal",
            "url": DOWNLOAD_ROOT + "/archaic/GM12878/Nean/models3D_GM12878_Neanderthal.zip",
            "position_prefix": POSITION_ROOT + "/archaic/GM12878/Nean/models3D_GM12878_Nean",
            "size": 1_718_498_328,
            "structures": 35_200,
        },
        {
            "key": "H1ESC_Reference",
            "cell": "H1ESC",
            "lineage": "Reference",
            "url": DOWNLOAD_ROOT + "/archaic/H1ESC/Deni/models3D_H1ESC_Reference.zip",
            "position_prefix": POSITION_ROOT + "/archaic/H1ESC/Deni/models3D_H1ESC_Deni",
            "size": 1_714_792_749,
            "structures": 36_700,
        },
        {
            "key": "H1ESC_Denisovan",
            "cell": "H1ESC",
            "lineage": "Denisovan",
            "url": DOWNLOAD_ROOT + "/archaic/H1ESC/Deni/models3D_H1ESC_Denisovan.zip",
            "position_prefix": POSITION_ROOT + "/archaic/H1ESC/Deni/models3D_H1ESC_Deni",
            "size": 1_795_469_385,
            "structures": 37_200,
        },
        {
            "key": "H1ESC_Neanderthal",
            "cell": "H1ESC",
            "lineage": "Neanderthal",
            "url": DOWNLOAD_ROOT + "/archaic/H1ESC/Nean/models3D_H1ESC_Neanderthal.zip",
            "position_prefix": POSITION_ROOT + "/archaic/H1ESC/Nean/models3D_H1ESC_Nean",
            "size": 1_711_746_843,
            "structures": 35_100,
        },
    ]

    # These were checked, not downloaded: they start with gzip magic and
    # decompress to tar, despite their .zip suffix.
    FULL_CHROMOSOME_DOWNLOADS = {
        "models3D_GM12878_full_chromosome.zip": 15_879_242_802,
        "models3D_H1ESC_full_chromosome.zip": 15_871_797_372,
        "models3D_HFFC6_full_chromosome.zip": 15_639_983_549,
    }
    return ARCHIVE_SPECS, FULL_CHROMOSOME_DOWNLOADS


@app.cell
def _(ARCHIVE_KEYS, ARCHIVE_SPECS, MAX_STRUCTURES, mo):
    known_keys = {spec["key"] for spec in ARCHIVE_SPECS}
    selected_specs = (
        list(ARCHIVE_SPECS)
        if ARCHIVE_KEYS is None
        else [spec for spec in ARCHIVE_SPECS if spec["key"] in set(ARCHIVE_KEYS)]
    )
    unknown_keys = set(ARCHIVE_KEYS or ()) - known_keys
    if unknown_keys:
        raise ValueError(f"Unknown ARCHIVE_KEYS: {sorted(unknown_keys)}")

    archive_rows = [
        {
            "key": spec["key"],
            "archive_GB": round(spec["size"] / 1e9, 3),
            "CIF_structures": spec["structures"],
            "url": spec["url"],
        }
        for spec in selected_specs
    ]
    mo.vstack(
        [
            mo.md(
                f"**Run configuration:** `MAX_STRUCTURES = {MAX_STRUCTURES!r}`. "
                "Setting `ARCHIVE_KEYS` allows conversion in smaller batches. "
                "Selecting all regional archives eventually downloads **15.14 GB** "
                "of ZIPs, plus position files and Arrow outputs. Archives are "
                "downloaded lazily, so a small global limit only needs the first archive."
            ),
            mo.ui.table(archive_rows, selection=None),
        ]
    )
    return (selected_specs,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and parsing helpers

        Downloads go beside this notebook under `data/`, use `.part` temporary
        files, and are reused only after their size has been checked. No archive
        is extracted to a directory tree: CIF members are read directly from the
        ZIP, avoiding path traversal and duplicate extracted data.
        """
    )
    return


@app.cell
def _(
    DATA_DIR,
    MAX_SINGLE_FILE_BYTES,
    Path,
    USER_AGENT,
    shutil,
    urllib,
):
    def download_file(url, destination, expected_size=None):
        """Download one file atomically, reusing a complete cached copy."""
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)

        if expected_size is not None and expected_size > MAX_SINGLE_FILE_BYTES:
            raise ValueError(
                f"Refusing {url}: declared size {expected_size:,} bytes exceeds "
                f"the {MAX_SINGLE_FILE_BYTES:,}-byte single-file limit"
            )

        if destination.exists():
            actual_size = destination.stat().st_size
            if expected_size is not None and actual_size != expected_size:
                raise ValueError(
                    f"Cached file {destination} has {actual_size:,} bytes; "
                    f"expected {expected_size:,}. Remove it to download again."
                )
            print(f"Using cached {destination.relative_to(DATA_DIR)} ({actual_size:,} bytes)")
            return destination

        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        temporary = destination.with_name(destination.name + ".part")
        temporary.unlink(missing_ok=True)
        print(f"Downloading {url}\n  -> {destination}")
        try:
            # urlopen returns after response headers, so the size can be rejected
            # before any response body is copied to disk.
            with urllib.request.urlopen(request, timeout=180) as response:
                content_length = response.headers.get("Content-Length")
                remote_size = int(content_length) if content_length else None
                size = expected_size if expected_size is not None else remote_size
                if size is not None and size > MAX_SINGLE_FILE_BYTES:
                    raise ValueError(
                        f"Refusing {url}: size {size:,} bytes exceeds the "
                        f"{MAX_SINGLE_FILE_BYTES:,}-byte single-file limit"
                    )
                if (
                    expected_size is not None
                    and remote_size is not None
                    and remote_size != expected_size
                ):
                    raise ValueError(
                        f"Remote size changed for {url}: got {remote_size:,}, "
                        f"expected {expected_size:,}"
                    )
                with temporary.open("wb") as handle:
                    shutil.copyfileobj(response, handle, length=8 * 1024 * 1024)

            actual_size = temporary.stat().st_size
            if size is not None and actual_size != size:
                raise OSError(
                    f"Incomplete download for {url}: {actual_size:,} of {size:,} bytes"
                )
            temporary.replace(destination)
            print(f"Finished {destination.name} ({actual_size:,} bytes)")
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        return destination

    return (download_file,)


@app.cell
def _(np, re):
    CIF_PATTERN = re.compile(
        r"^loops_(?P<chr>chr[^_]+)_(?P<start>\d+)_(?P<end>\d+)_"
        r"(?P<model>\d+)\.hcm\.smooth\.cif$"
    )

    def parse_cif(raw):
        """Read xyz columns from cudaMMC's one-bead-per-ATOM mmCIF layout."""
        coordinates = []
        for line in raw.decode("ascii").splitlines():
            if line.startswith("ATOM "):
                fields = line.split()
                if len(fields) < 13 or fields[3] != "CA":
                    raise ValueError(f"Unexpected CIF ATOM record: {line}")
                coordinates.append(tuple(map(float, fields[10:13])))
        xyz = np.asarray(coordinates, dtype=np.float64)
        if xyz.ndim != 2 or xyz.shape[1] != 3 or xyz.shape[0] == 0:
            raise ValueError("CIF contains no bead ATOM coordinates")
        if not np.isfinite(xyz).all():
            raise ValueError("CIF contains non-finite coordinates")
        return xyz

    def parse_positions(raw):
        """Return n, xyz and exact genomic starts from a smoothing text file."""
        lines = [line.split() for line in raw.decode("ascii").splitlines() if line.strip()]
        if len(lines) < 2 or len(lines[0]) != 1:
            raise ValueError("Smoothing file lacks its bead-count header")
        bead_count = int(lines[0][0])
        rows = lines[1:]
        if bead_count != len(rows) or any(len(row) != 4 for row in rows):
            raise ValueError(
                f"Smoothing file header says {bead_count} beads but has {len(rows)} data rows"
            )
        xyz = np.asarray(
            [[float(value) for value in row[:3]] for row in rows], dtype=np.float64
        )
        coord = np.asarray([int(row[3]) for row in rows], dtype=np.int64)
        if not np.isfinite(xyz).all() or (coord < 0).any():
            raise ValueError("Invalid values in smoothing file")
        if len(coord) > 1 and not np.all(np.diff(coord) == 1000):
            raise ValueError("Genomic positions are not a contiguous 1,000-bp grid")
        return bead_count, xyz, coord

    def ensemble_key(member_name):
        """Group models whose names differ only by the final model number."""
        return re.sub(r"_\d+\.hcm\.smooth\.cif$", "", member_name)

    return CIF_PATTERN, ensemble_key, parse_cif, parse_positions


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert regional ensembles

        Archives and members are visited in a deterministic order, with small CIFs
        first, so a test limit is cheap. A representative smoothing file is cached
        once per ensemble and its bead grid is reused for the other models. For
        that representative model, XYZ must match the CIF exactly (tolerance
        `1e-6`); every model must have the same bead count, and every grid must
        advance by exactly 1,000 bp. These checks avoid guessing positions from
        the approximate interval in a filename.

        Outputs are `out/<cell>_<lineage>_<interval>_model<N>.arrow`. Each is an
        Arrow IPC **file** (not a stream), with `x`, `y`, `z` (`float64`),
        `chr` (`string`) and `coord` (`int64`, genomic start in bp).
        """
    )
    return


@app.cell
def _(
    ARCHIVE_SPECS,
    CIF_PATTERN,
    DATA_DIR,
    MAX_SINGLE_FILE_BYTES,
    MAX_STRUCTURES,
    OUT_DIR,
    OVERWRITE_OUTPUTS,
    Path,
    download_file,
    ensemble_key,
    np,
    pa,
    parse_cif,
    parse_positions,
    selected_specs,
    zipfile,
):
    position_grids = {}
    manifest = []
    output_names = set()

    def table_stats(table):
        arrays = [table[name].to_numpy(zero_copy_only=False) for name in ("x", "y", "z")]
        return {
            "rows": table.num_rows,
            "x_min": float(arrays[0].min()),
            "x_max": float(arrays[0].max()),
            "y_min": float(arrays[1].min()),
            "y_max": float(arrays[1].max()),
            "z_min": float(arrays[2].min()),
            "z_max": float(arrays[2].max()),
            "coord_start": int(table["coord"][0].as_py()),
            "coord_end": int(table["coord"][-1].as_py()),
        }

    for spec in selected_specs:
        if MAX_STRUCTURES is not None and len(manifest) >= MAX_STRUCTURES:
            break

        archive_path = DATA_DIR / spec["url"].rsplit("/", 1)[1]
        download_file(spec["url"], archive_path, spec["size"])

        with zipfile.ZipFile(archive_path) as archive:
            members = sorted(
                (
                    info
                    for info in archive.infolist()
                    if not info.is_dir() and info.filename.endswith(".hcm.smooth.cif")
                ),
                key=lambda info: (info.file_size, info.filename),
            )
            if not members:
                raise ValueError(f"No CIF structures found in {archive_path}")
            if len(members) != spec["structures"]:
                raise ValueError(
                    f"{spec['key']} has {len(members):,} CIFs; expected "
                    f"{spec['structures']:,}. The remote archive may have changed."
                )
            print(f"{spec['key']}: {len(members):,} CIF structures")

            for info in members:
                if MAX_STRUCTURES is not None and len(manifest) >= MAX_STRUCTURES:
                    break
                if info.file_size > MAX_SINGLE_FILE_BYTES:
                    raise ValueError(f"CIF member unexpectedly exceeds size limit: {info.filename}")

                match = CIF_PATTERN.fullmatch(Path(info.filename).name)
                if match is None:
                    raise ValueError(f"Cannot parse CIF member name: {info.filename}")
                chrom = match["chr"]
                output_name = (
                    f"{spec['key']}_{chrom}_{match['start']}_{match['end']}_"
                    f"model{int(match['model'])}.arrow"
                )
                if output_name in output_names:
                    raise ValueError(f"Output filename collision: {output_name}")
                output_names.add(output_name)
                output_path = OUT_DIR / output_name
                source_member = info.filename

                if output_path.exists() and not OVERWRITE_OUTPUTS:
                    with pa.ipc.open_file(output_path) as _reader:
                        table = _reader.read_all()
                    if table.column_names != ["x", "y", "z", "chr", "coord"]:
                        raise ValueError(f"Unexpected existing Arrow schema: {output_path}")
                    record = {
                        "output": output_name,
                        "archive": spec["key"],
                        "status": "reused",
                        "chr": chrom,
                        **table_stats(table),
                    }
                    manifest.append(record)
                    print(f"Reusing {output_name}")
                    continue

                xyz = parse_cif(archive.read(info))
                group = ensemble_key(info.filename)
                cache_key = (spec["key"], group)
                if cache_key not in position_grids:
                    position_url = (
                        spec["position_prefix"]
                        + "/"
                        + info.filename[: -len(".cif")]
                        + ".txt"
                    )
                    position_path = (
                        DATA_DIR
                        / "positions"
                        / spec["key"]
                        / info.filename[: -len(".cif")]
                    ).with_suffix(".txt")
                    download_file(position_url, position_path)
                    bead_count, position_xyz, coord = parse_positions(
                        position_path.read_bytes()
                    )
                    if bead_count != len(xyz):
                        raise ValueError(
                            f"Bead mismatch for {info.filename}: CIF={len(xyz)}, "
                            f"positions={bead_count}"
                        )
                    if not np.allclose(xyz, position_xyz, rtol=0, atol=1e-6):
                        raise ValueError(
                            f"CIF and smoothing XYZ differ for {info.filename}; "
                            "refusing to attach genomic positions"
                        )
                    position_grids[cache_key] = {
                        "coord": coord,
                        "url": position_url,
                    }

                coord = position_grids[cache_key]["coord"]
                if len(coord) != len(xyz):
                    raise ValueError(
                        f"Ensemble bead count changed for {info.filename}: "
                        f"CIF={len(xyz)}, representative={len(coord)}"
                    )

                schema = pa.schema(
                    [
                        pa.field("x", pa.float64(), nullable=False),
                        pa.field("y", pa.float64(), nullable=False),
                        pa.field("z", pa.float64(), nullable=False),
                        pa.field("chr", pa.string(), nullable=False),
                        pa.field("coord", pa.int64(), nullable=False),
                    ],
                    metadata={
                        b"genome": b"hg38",
                        b"source_archive_url": spec["url"].encode(),
                        b"source_member": source_member.encode(),
                        b"position_source_url": position_grids[cache_key]["url"].encode(),
                        b"coordinate_units": b"arbitrary model units, as published",
                    },
                )
                table = pa.Table.from_arrays(
                    [
                        pa.array(xyz[:, axis], type=pa.float64())
                        for axis in range(3)
                    ]
                    + [
                        pa.array([chrom] * len(xyz), type=pa.string()),
                        pa.array(coord, type=pa.int64()),
                    ],
                    schema=schema,
                )
                temporary = output_path.with_suffix(".arrow.part")
                temporary.unlink(missing_ok=True)
                try:
                    with pa.ipc.new_file(temporary, schema) as writer:
                        writer.write_table(table)
                    temporary.replace(output_path)
                except Exception:
                    temporary.unlink(missing_ok=True)
                    raise

                manifest.append(
                    {
                        "output": output_name,
                        "archive": spec["key"],
                        "status": "written",
                        "chr": chrom,
                        **table_stats(table),
                    }
                )
                print(f"Wrote {output_name}: {len(xyz):,} beads")

    run_counts = {
        "structures": len(manifest),
        "written": sum(row["status"] == "written" for row in manifest),
        "reused": sum(row["status"] == "reused" for row in manifest),
        "position_files_used_this_run": len(position_grids),
    }
    print("Run counts:", run_counts)
    return manifest, position_grids, run_counts, table_stats


@app.cell
def _(MAX_STRUCTURES, manifest, mo, run_counts):
    coordinate_ranges = None
    if manifest:
        coordinate_ranges = {
            axis: (
                min(row[f"{axis}_min"] for row in manifest),
                max(row[f"{axis}_max"] for row in manifest),
            )
            for axis in ("x", "y", "z")
        }
        summary = (
            f"**{run_counts['structures']} structures in this run** "
            f"({run_counts['written']} written, {run_counts['reused']} reused); "
            f"rows per structure: {min(row['rows'] for row in manifest):,}–"
            f"{max(row['rows'] for row in manifest):,}. "
            f"Coordinate min/max ranges: `{coordinate_ranges}`. "
            "All converted rows have `chr` and exact 1-kb `coord` values."
        )
    else:
        summary = "No structures selected (the global limit may be zero)."

    mo.vstack(
        [
            mo.md(summary),
            mo.md(
                f"The table shows up to 50 of {len(manifest):,} outputs. "
                f"`MAX_STRUCTURES` is currently `{MAX_STRUCTURES!r}`."
            ),
            mo.ui.table(manifest[:50], selection=None),
        ]
    )
    return (coordinate_ranges,)


@app.cell
def _(OUT_DIR, manifest, mo, pa):
    # Independently reopen an IPC file and inspect its schema and first rows.
    verification_table = None
    if manifest:
        first_output = OUT_DIR / manifest[0]["output"]
        with pa.ipc.open_file(first_output) as _reader:
            verification_table = _reader.read_all()
            verification_schema = _reader.schema
        assert verification_table.num_rows == manifest[0]["rows"]
        assert verification_table.column_names == ["x", "y", "z", "chr", "coord"]
        verification = mo.vstack(
            [
                mo.md(f"### Reopened `{first_output.name}`\n\n`{verification_schema}`"),
                mo.ui.table(verification_table.slice(0, 5).to_pylist(), selection=None),
            ]
        )
    else:
        verification = mo.md("No Arrow file to reopen.")
    verification
    return (verification_table,)


@app.cell
def _(FULL_CHROMOSOME_DOWNLOADS, mo):
    full_rows = [
        {"archive": name, "size_GB": round(size / 1e9, 3), "action": "skipped"}
        for name, size in FULL_CHROMOSOME_DOWNLOADS.items()
    ]
    mo.vstack(
        [
            mo.md(
                r"""
                ## Full-chromosome archives: not converted here

                The three full-chromosome links exceed the 5 GB single-file limit.
                Their bytes also start with gzip magic and decompress to a tar
                stream, despite the `.zip` suffix, so ZIP range access cannot
                rescue individual members. They are deliberately never requested
                by this notebook. Converting them needs a separately reviewed
                streaming approach (and knowledge of their matching genomic
                positions), not an accidental 15–16 GB download.

                The regional deposits are fully supported. The BED/BEDPE/BigBed/
                TSV links on the download page are annotations or distance tables,
                not additional coordinate structures, and are not downloaded.
                """
            ),
            mo.ui.table(full_rows, selection=None),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
