# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    mo.md(
        """
        # Dinoflagellate chromosome structures → Arrow

        Convert the 3D coordinates in
        [Zenodo 14285613](https://doi.org/10.5281/zenodo.14285613), accompanying
        Philipp *et al.*, **3D Reconstruction of Dinoflagellate Chromosomes from
        Hi-C Data Challenges the Cholesteric Liquid Crystal Hypothesis**
        ([10.1038/s41467-026-78064-0](https://doi.org/10.1038/s41467-026-78064-0)).

        The deposit contains *F. kawagutii* and *S. microadriaticum* CSynth
        models, simulated cholesteric liquid-crystal (CLC) chromosomes, and a
        human IMR90 chromosome 21 control set. The controls include both CSynth
        parameter sweeps and Su *et al.* sequential DNA-FISH structures. Each
        output is one structure in Apache Arrow IPC format, with `x`, `y`, `z`
        and, where available, `chr` and the genomic start `coord` in bp.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path

    import numpy as np
    import pyarrow as pa

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"

    # Convert everything by default. Any non-negative integer is a global cap;
    # selection is balanced across the seven structure groups below.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    ARCHIVES = (
        {
            "filename": "CSynth 3D skawagutii.zip",
            "size": 1_187_343_711,
            "md5": "06ca120e766a94def3996501d2725e2a",
        },
        {
            "filename": "CSynth 3D smicroadriaticum.zip",
            "size": 1_322_535_116,
            "md5": "bd7bae4c2e8d4411022515867a31a669",
        },
        {
            "filename": "Simulated CLC Chromosomes.zip",
            "size": 13_976_358,
            "md5": "a21b9be7ef86558401a116f6425feaea",
        },
        {
            "filename": "Positive_Control_Su_Cell_2020.zip",
            "size": 76_754_438,
            "md5": "25a7a9f106181f196fe4884de6294b6e",
        },
    )
    ZENODO_API = "https://zenodo.org/api/records/14285613/files"
    EXPECTED_GROUP_COUNTS = {
        "kawagutii_csynth_5kb": 95,
        "kawagutii_csynth_100kb": 50,
        "microadriaticum_csynth_5kb": 94,
        "microadriaticum_csynth_100kb": 50,
        "simulated_clc": 225,
        "imr90_csynth": 60,
        # The FISH table has 7,591 contiguous copy groups of 651 probe rows.
        "imr90_fish": 7_591,
    }

    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)
    return (
        ARCHIVES,
        DATA_DIR,
        EXPECTED_GROUP_COUNTS,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        Path,
        ZENODO_API,
        np,
        pa,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## 1. Download the four structure-bearing archives

        Downloads go to `data/` beside this notebook and are skipped when the
        complete, checksum-verified file is already present. Together they are
        about **2.60 GB**. Most of the two large CSynth archives is Hi-C contact
        data; the notebook reads only coordinate members directly from each ZIP
        and does not unpack the archives. The 5.35 GB raw Hi-C archive and other
        non-structure files in the Zenodo record are deliberately not downloaded.
        """
    )
    return


@app.cell
def _(ARCHIVES, DATA_DIR, MAX_DOWNLOAD_BYTES, ZENODO_API):
    import hashlib
    import urllib.parse
    import urllib.request

    def md5sum(path):
        with path.open("rb") as source:
            return hashlib.file_digest(source, "md5").hexdigest()

    def download_archive(spec):
        filename = spec["filename"]
        expected_size = spec["size"]
        if expected_size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing a file over 5 GiB: {filename}")
        destination = DATA_DIR / filename
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"{destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Remove the incomplete file and rerun."
                )
            if md5sum(destination) != spec["md5"]:
                raise ValueError(f"MD5 mismatch for existing file: {destination}")
            print(f"Already downloaded and verified: {filename}")
            return destination

        url = f"{ZENODO_API}/{urllib.parse.quote(filename)}/content"
        partial = destination.with_name(destination.name + ".part")
        for attempt in range(1, 4):
            try:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "philipp-2026-arrow-converter/1.0"}
                )
                with urllib.request.urlopen(request, timeout=120) as response:
                    with partial.open("wb") as output:
                        while chunk := response.read(8 * 1024**2):
                            output.write(chunk)
                actual_size = partial.stat().st_size
                if actual_size != expected_size:
                    raise IOError(
                        f"Incomplete download: {actual_size:,}/{expected_size:,} bytes"
                    )
                if md5sum(partial) != spec["md5"]:
                    raise IOError(f"MD5 mismatch after downloading {filename}")
                partial.replace(destination)
                print(f"Downloaded and verified: {filename} ({actual_size:,} bytes)")
                return destination
            except Exception:
                if attempt == 3:
                    raise
                print(f"Download attempt {attempt} failed for {filename}; retrying")
        raise AssertionError("unreachable")

    downloaded_archives = {
        spec["filename"]: download_archive(spec) for spec in ARCHIVES
    }
    print(f"Archives ready: {len(downloaded_archives)}")
    return (downloaded_archives,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 2. Inventory coordinate members

        CSynth `.xyz` files are headerless tab-delimited text, not molecular XYZ:
        the columns are genomic start, x, y, z. The two dinoflagellate archives
        hold separate 5 kb and 100 kb models. Note that the *S. microadriaticum*
        5 kb directory name has a trailing space; directory names are stripped
        before matching. CLC text files contain only x, y, z. macOS resource-fork
        entries, contact matrices, and images are excluded.

        `Positive_Control_Su_Cell_2020.zip` adds 60 CSynth models and a
        `chromosome21.tsv` table with 7,591 imaged chromosomal copies. The latter
        are real structures too, so they are included rather than silently
        dropping the control archive.
        """
    )
    return


@app.cell
def _(EXPECTED_GROUP_COUNTS, MAX_STRUCTURES, downloaded_archives):
    import re
    import zipfile
    from pathlib import PurePosixPath

    def is_real_file(info):
        path = PurePosixPath(info.filename)
        return (
            not info.is_dir()
            and "__MACOSX" not in path.parts
            and not path.name.startswith("._")
        )

    groups = {name: [] for name in EXPECTED_GROUP_COUNTS if name != "imr90_fish"}
    for _archive_name, _archive_path in downloaded_archives.items():
        with zipfile.ZipFile(_archive_path) as _archive:
            for info in _archive.infolist():
                if not is_real_file(info):
                    continue
                member = info.filename
                parent = PurePosixPath(member).parent.name.strip()
                stem = PurePosixPath(member).stem
                entry = None
                if "/structures/" in member and member.endswith(".xyz"):
                    if _archive_name == "CSynth 3D skawagutii.zip":
                        organism = "Fugacium kawagutii"
                        prefix = "kawagutii"
                    else:
                        organism = "Symbiodinium microadriaticum"
                        prefix = "microadriaticum"
                    if parent == "5 kb per monomer":
                        resolution = 5_000
                    elif parent == "100 kb per monomer":
                        resolution = 100_000
                    else:
                        raise ValueError(f"Unexpected structure directory: {parent!r}")
                    group = f"{prefix}_csynth_{resolution // 1000}kb"
                    entry = {
                        "group": group,
                        "kind": "csynth",
                        "archive": _archive_name,
                        "member": member,
                        "output": f"{prefix}_{resolution // 1000}kb__{stem}",
                        "organism": organism,
                        "method": "CSynth / Hi-C",
                        "coordinate_units": "arbitrary CSynth units",
                        "resolution_bp": resolution,
                        "chr": re.sub(r"_3D$", "", stem),
                    }
                elif (
                    _archive_name == "Simulated CLC Chromosomes.zip"
                    and member.endswith(".txt")
                ):
                    entry = {
                        "group": "simulated_clc",
                        "kind": "clc",
                        "archive": _archive_name,
                        "member": member,
                        "output": f"clc__{stem}",
                        "organism": "none (synthetic polymer)",
                        "method": "simulated cholesteric liquid crystal",
                        "coordinate_units": "micrometres (from simulation source)",
                        "resolution_bp": 5_000,
                        "chr": None,
                    }
                elif _archive_name == "Positive_Control_Su_Cell_2020.zip" and member.endswith(
                    ".xyz"
                ):
                    entry = {
                        "group": "imr90_csynth",
                        "kind": "csynth",
                        "archive": _archive_name,
                        "member": member,
                        "output": f"imr90_csynth__{stem}",
                        "organism": "Homo sapiens IMR90 (hg38)",
                        "method": "CSynth / Hi-C parameter control",
                        "coordinate_units": "arbitrary CSynth units",
                        "resolution_bp": None,
                        "chr": "chr21",
                    }
                if entry is not None:
                    groups[entry["group"]].append(entry)

    for _entries in groups.values():
        _entries.sort(key=lambda entry: entry["member"])
    actual_counts = {name: len(entries) for name, entries in groups.items()}
    expected_regular = {
        name: count
        for name, count in EXPECTED_GROUP_COUNTS.items()
        if name != "imr90_fish"
    }
    if actual_counts != expected_regular:
        raise ValueError(f"Archive inventory changed: {actual_counts} != {expected_regular}")

    # Allocate a global cap round-robin, so a small test covers every source.
    counts = {**actual_counts, "imr90_fish": EXPECTED_GROUP_COUNTS["imr90_fish"]}
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    if MAX_STRUCTURES is None:
        group_limits = counts
    else:
        group_limits = dict.fromkeys(counts, 0)
        remaining = min(MAX_STRUCTURES, sum(counts.values()))
        while remaining:
            for name, count in counts.items():
                if remaining and group_limits[name] < count:
                    group_limits[name] += 1
                    remaining -= 1
    print("Selected structures per group:")
    for name, count in counts.items():
        print(f"  {name}: {group_limits[name]} of {count}")
    return group_limits, groups, re, zipfile


@app.cell
def _(mo):
    mo.md(
        """
        ## 3. Convert one model at a time

        Dinoflagellate `chr` values retain the full assembly sequence names from
        the filenames, and `coord` is copied exactly from column 1. Human CSynth
        controls use `chr21` and their published 1-based bp starts. No coordinate
        rescaling or centering is performed.

        For CLC models, the authors'
        [`iter_Cholesteric_HiC.m`](https://github.com/lucasphilipp1/3D-Reconstruction-of-Dinoflagellate-Chromosomes-from-Hi-C-Data/blob/main/3.%20Simulating%20CLCs/iter_Cholesteric_HiC.m)
        specifies 5,000 bp per monomer. I therefore add **synthetic model-sequence
        positions** `coord = 5000, 10000, ...` in row order. These are useful for
        displaying the polymer trace but are not alignments to a biological
        chromosome, so `chr` is omitted. The MATLAB source describes its spatial
        grid in micrometres. Assembled-model row counts vary because stochastic
        loops change the number of monomers.

        Provenance, method, units and resolution are stored as UTF-8 Arrow schema
        metadata as well as encoded in unique output filenames.
        """
    )
    return


@app.cell
def _(OUT_DIR, Path, np, pa):
    def schema_metadata(entry, member=None):
        metadata = {
            "dataset_doi": "10.5281/zenodo.14285613",
            "paper_doi": "10.1038/s41467-026-78064-0",
            "source_archive": entry["archive"],
            "source_member": member or entry["member"],
            "group": entry["group"],
            "organism": entry["organism"],
            "method": entry["method"],
            "coordinate_units": entry["coordinate_units"],
        }
        if entry.get("resolution_bp") is not None:
            metadata["resolution_bp"] = str(entry["resolution_bp"])
        if entry["kind"] == "clc":
            metadata["coord_note"] = (
                "Synthetic model-sequence position: one-based row index times "
                "5000 bp; not an assembly alignment"
            )
        return {key.encode(): str(value).encode() for key, value in metadata.items()}

    def make_table(xyz, entry, chromosomes=None, coordinates=None, member=None):
        xyz = np.asarray(xyz, dtype=np.float64)
        if xyz.ndim != 2 or xyz.shape[1] != 3 or xyz.shape[0] == 0:
            raise ValueError(f"Expected a non-empty n by 3 array, got {xyz.shape}")
        if not np.isfinite(xyz).all():
            raise ValueError("Non-finite spatial coordinates")
        arrays = [pa.array(xyz[:, axis], type=pa.float64()) for axis in range(3)]
        names = ["x", "y", "z"]
        fields = [pa.field(name, pa.float64()) for name in names]
        if chromosomes is not None:
            arrays.append(pa.array(chromosomes, type=pa.string()))
            names.append("chr")
            fields.append(pa.field("chr", pa.string()))
        if coordinates is not None:
            coord_array = np.asarray(coordinates, dtype=np.int64)
            if coord_array.shape != (xyz.shape[0],):
                raise ValueError("Genomic coordinate count differs from XYZ rows")
            arrays.append(pa.array(coord_array, type=pa.int64()))
            names.append("coord")
            fields.append(pa.field("coord", pa.int64()))
        schema = pa.schema(fields, metadata=schema_metadata(entry, member))
        return pa.Table.from_arrays(arrays, schema=schema)

    def write_arrow(table, output_name):
        destination = OUT_DIR / f"{output_name}.arrow"
        partial = OUT_DIR / f"{output_name}.arrow.part"
        with pa.OSFile(str(partial), "wb") as sink:
            with pa.ipc.new_file(sink, table.schema) as writer:
                writer.write_table(table)
        partial.replace(destination)
        return destination

    def coordinate_stats(table):
        return {
            axis + suffix: float(value)
            for axis in ("x", "y", "z")
            for suffix, value in (
                ("_min", np.min(table[axis].to_numpy())),
                ("_max", np.max(table[axis].to_numpy())),
            )
        }

    def result_record(table, entry, output_path, source_rows=None, missing_rows=0):
        return {
            "output": output_path.name,
            "group": entry["group"],
            "rows": table.num_rows,
            "source_rows": source_rows or table.num_rows,
            "missing_rows": missing_rows,
            "has_chr": "chr" in table.column_names,
            "has_coord": "coord" in table.column_names,
            **coordinate_stats(table),
        }

    def convert_zip_member(entry, archive):
        with archive.open(entry["member"]) as source:
            values = np.loadtxt(source, delimiter="\t", ndmin=2)
        if entry["kind"] == "csynth":
            if values.shape[1] != 4:
                raise ValueError(f"Expected four CSynth columns in {entry['member']}")
            coordinates_as_float = values[:, 0]
            coordinates = coordinates_as_float.astype(np.int64)
            if not np.equal(coordinates_as_float, coordinates).all():
                raise ValueError(f"Non-integer genomic start in {entry['member']}")
            table = make_table(
                values[:, 1:4],
                entry,
                chromosomes=[entry["chr"]] * values.shape[0],
                coordinates=coordinates,
            )
        elif entry["kind"] == "clc":
            if values.shape[1] != 3:
                raise ValueError(f"Expected three CLC columns in {entry['member']}")
            coordinates = np.arange(1, values.shape[0] + 1, dtype=np.int64) * 5_000
            table = make_table(values, entry, coordinates=coordinates)
        else:
            raise ValueError(f"Unknown member kind: {entry['kind']}")
        output_path = write_arrow(table, entry["output"])
        return result_record(table, entry, output_path)

    return convert_zip_member, make_table, result_record, write_arrow


@app.cell
def _(mo):
    mo.md(
        """
        ### Stream the imaged control structures

        `chromosome21.tsv` has one row per probe and copy: `Z(nm)`, `X(nm)`,
        `Y(nm)`, `Genomic coordinate`, and `Chromosome copy number`. Rows are
        contiguous by copy, allowing conversion without loading the 261 MB table
        at once. I map X→x, Y→y, Z→z, parse `chr21:start-end` to `chr` and the
        start position, and preserve source row order within each copy.

        Every copy has 651 probe rows, but some probes were not detected. Rows
        with non-finite XYZ are omitted and counted in `missing_rows`; the output
        retains only measured positions. No interpolation is used. These data
        originate from Su *et al.* (2020),
        [10.1016/j.cell.2020.07.032](https://doi.org/10.1016/j.cell.2020.07.032),
        and are included here because they are redistributed in this deposit and
        used as the paper's positive control.
        """
    )
    return


@app.cell
def _(
    downloaded_archives,
    make_table,
    re,
    result_record,
    write_arrow,
    zipfile,
):
    def convert_fish_copies(limit):
        if limit == 0:
            return []
        archive_name = "Positive_Control_Su_Cell_2020.zip"
        member = "Positive_Control_Su_Cell_2020/chromosome21.tsv"
        entry = {
            "kind": "fish",
            "group": "imr90_fish",
            "archive": archive_name,
            "member": member,
            "organism": "Homo sapiens IMR90 (hg38)",
            "method": "sequential DNA-FISH (Su et al. 2020)",
            "coordinate_units": "nanometres",
            "resolution_bp": 50_000,
        }
        results = []
        expected_copy = 1
        with zipfile.ZipFile(downloaded_archives[archive_name]) as archive:
            with archive.open(member) as raw:
                import csv
                import io
                import itertools
                import math

                text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                reader = csv.DictReader(text, delimiter="\t")
                required = {
                    "Z(nm)",
                    "X(nm)",
                    "Y(nm)",
                    "Genomic coordinate",
                    "Chromosome copy number",
                }
                if not required.issubset(reader.fieldnames or []):
                    raise ValueError(f"Unexpected FISH header: {reader.fieldnames}")
                by_copy = itertools.groupby(
                    reader, key=lambda row: int(row["Chromosome copy number"])
                )
                for copy_number, rows in by_copy:
                    if copy_number != expected_copy:
                        raise ValueError(
                            f"Non-contiguous copy IDs: expected {expected_copy}, got {copy_number}"
                        )
                    expected_copy += 1
                    xyz = []
                    chromosomes = []
                    coordinates = []
                    source_rows = 0
                    missing_rows = 0
                    for row in rows:
                        source_rows += 1
                        match = re.fullmatch(
                            r"([^:]+):(\d+)-(\d+)", row["Genomic coordinate"]
                        )
                        if match is None:
                            raise ValueError(
                                f"Unrecognized genomic coordinate: {row['Genomic coordinate']!r}"
                            )
                        point = [
                            float(row["X(nm)"]),
                            float(row["Y(nm)"]),
                            float(row["Z(nm)"]),
                        ]
                        if not all(math.isfinite(value) for value in point):
                            missing_rows += 1
                            continue
                        xyz.append(point)
                        chromosomes.append(match.group(1))
                        coordinates.append(int(match.group(2)))
                    table = make_table(
                        xyz,
                        entry,
                        chromosomes=chromosomes,
                        coordinates=coordinates,
                        member=f"{member}#copy={copy_number}",
                    )
                    output_path = write_arrow(
                        table, f"imr90_fish__copy_{copy_number:04d}"
                    )
                    results.append(
                        result_record(
                            table,
                            entry,
                            output_path,
                            source_rows=source_rows,
                            missing_rows=missing_rows,
                        )
                    )
                    if len(results) % 500 == 0:
                        print(f"  Converted {len(results)} FISH copies")
                    if limit is not None and len(results) == limit:
                        break
        print(f"Converted {len(results)} FISH copies")
        return results

    return (convert_fish_copies,)


@app.cell
def _(
    MAX_STRUCTURES,
    convert_fish_copies,
    convert_zip_member,
    downloaded_archives,
    group_limits,
    groups,
    zipfile,
):
    conversion_results = []
    for _group_name, _entries in groups.items():
        selected = _entries[: group_limits[_group_name]]
        print(f"Converting {_group_name}: {len(selected)} structures")
        if not selected:
            continue
        # A group never mixes archives, and one ZIP handle serves all its members.
        archive_names = {entry["archive"] for entry in selected}
        if len(archive_names) != 1:
            raise AssertionError(f"Group mixes archives: {archive_names}")
        _archive_name = archive_names.pop()
        with zipfile.ZipFile(downloaded_archives[_archive_name]) as _archive:
            for _entry in selected:
                conversion_results.append(convert_zip_member(_entry, _archive))

    conversion_results.extend(convert_fish_copies(group_limits["imr90_fish"]))
    expected_total = sum(group_limits.values())
    if len(conversion_results) != expected_total:
        raise AssertionError(
            f"Wrote {len(conversion_results)} structures; expected {expected_total}"
        )
    print(
        f"Finished: {len(conversion_results)} Arrow structures "
        f"(MAX_STRUCTURES={MAX_STRUCTURES!r})"
    )
    return (conversion_results,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 4. Read back and validate

        The final check opens every generated Arrow IPC file, verifies its schema
        and finite coordinates, and summarizes row counts and coordinate ranges.
        CLC files intentionally have `coord` but no `chr`; every other group has
        both. Rerun with a small `MAX_STRUCTURES` for a quick demonstration, or
        `None` (the checked-in default) to regenerate all 8,165 structures.
        Existing outputs beyond the current selection are not deleted; the
        summary below describes only files written in the current run.
        """
    )
    return


@app.cell
def _(OUT_DIR, conversion_results, mo, np, pa):
    from collections import defaultdict

    for record in conversion_results:
        path = OUT_DIR / record["output"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        expected_columns = ["x", "y", "z"]
        if record["group"] != "simulated_clc":
            expected_columns.append("chr")
        expected_columns.append("coord")
        if table.column_names != expected_columns:
            raise ValueError(f"Wrong schema in {path}: {table.column_names}")
        if table.num_rows != record["rows"]:
            raise ValueError(f"Row count changed in {path}")
        for axis in ("x", "y", "z"):
            if not np.isfinite(table[axis].to_numpy()).all():
                raise ValueError(f"Non-finite {axis} in {path}")

    grouped = defaultdict(list)
    for record in conversion_results:
        grouped[record["group"]].append(record)
    print("Validated group summaries (ranges are over all beads in selected files):")
    for _group_name, records in grouped.items():
        summary = {
            "files": len(records),
            "rows_min": min(item["rows"] for item in records),
            "rows_max": max(item["rows"] for item in records),
            "rows_total": sum(item["rows"] for item in records),
            "missing_probe_rows": sum(item["missing_rows"] for item in records),
            "x_range": (
                min(item["x_min"] for item in records),
                max(item["x_max"] for item in records),
            ),
            "y_range": (
                min(item["y_min"] for item in records),
                max(item["y_max"] for item in records),
            ),
            "z_range": (
                min(item["z_min"] for item in records),
                max(item["z_max"] for item in records),
            ),
            "chr": records[0]["has_chr"],
            "coord": records[0]["has_coord"],
        }
        print(f"  {_group_name}: {summary}")

    preview_columns = [
        "output",
        "group",
        "rows",
        "missing_rows",
        "has_chr",
        "has_coord",
        "x_min",
        "x_max",
        "y_min",
        "y_max",
        "z_min",
        "z_max",
    ]
    preview = pa.Table.from_pylist(
        [
            {name: record[name] for name in preview_columns}
            for record in conversion_results[:20]
        ]
    )
    print(f"Read back and validated {len(conversion_results)} Arrow files in {OUT_DIR}")
    preview
    return (preview,)


if __name__ == "__main__":
    app.run()
