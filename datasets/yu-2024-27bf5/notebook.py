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
    mo.md("""
    # SnapFISH-IMPUTE structures to Arrow

    Convert the multiplexed DNA FISH coordinates deposited at
    [Zenodo 10088109](https://zenodo.org/records/10088109) for Yu et al.,
    *SnapFISH-IMPUTE: an imputation method for multiplexed DNA FISH data*
    ([doi:10.1038/s42003-024-06428-7](https://doi.org/10.1038/s42003-024-06428-7)).
    Each `(coordinate table, region, haploid)` trace is written as one
    Apache Arrow IPC file. Coordinates remain in their published units.
    """)


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"

    # Maximum traces to convert per coordinate table; None converts all 252,494.
    # A small value is useful for a quick, representative test of every table.
    MAX_STRUCTURES = None

    ARCHIVE_URL = "https://zenodo.org/api/records/10088109/files/data.zip/content"
    ARCHIVE_SIZE = 428_534_890
    ARCHIVE_MD5 = "8b2ad78bf2df232b3f413f966856c75f"
    return (
        ARCHIVE_MD5,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        DATA_DIR,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _():
    import csv
    import hashlib
    import io
    import os
    import re
    import urllib.request
    from zipfile import ZipFile

    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc

    return ZipFile, csv, hashlib, io, ipc, np, os, pa, re, urllib


@app.cell
def _(mo):
    mo.md("""
    ## Download and inventory

    The only download is `data.zip` (428.5 MB). It is skipped when the
    expected size and MD5 already match. The converter streams members from
    the ZIP directly, so the 1.71 GB of text is never extracted to disk.
    """)


@app.cell
def _(
    ARCHIVE_MD5,
    ARCHIVE_SIZE,
    ARCHIVE_URL,
    DATA_DIR,
    ZipFile,
    hashlib,
    os,
    urllib,
):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    archive_path = DATA_DIR / "data.zip"

    def md5sum(path):
        digest = hashlib.md5()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    valid_existing = (
        archive_path.exists()
        and archive_path.stat().st_size == ARCHIVE_SIZE
        and md5sum(archive_path) == ARCHIVE_MD5
    )
    if valid_existing:
        print(f"Using cached {archive_path}")
    else:
        temporary_path = archive_path.with_suffix(".zip.part")
        request = urllib.request.Request(
            ARCHIVE_URL, headers={"User-Agent": "snapfish-arrow-converter/1.0"}
        )
        with urllib.request.urlopen(request) as response, temporary_path.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        if temporary_path.stat().st_size != ARCHIVE_SIZE:
            raise ValueError("Downloaded archive has an unexpected size")
        if md5sum(temporary_path) != ARCHIVE_MD5:
            raise ValueError("Downloaded archive failed its MD5 check")
        os.replace(temporary_path, archive_path)
        print(f"Downloaded {archive_path}")

    with ZipFile(archive_path) as archive:
        # Bad CRCs are reported now rather than during an unrelated later step.
        corrupt_member = archive.testzip()
        if corrupt_member is not None:
            raise ValueError(f"Corrupt ZIP member: {corrupt_member}")
        coordinate_members = [
            item.filename
            for item in archive.infolist()
            if item.filename.endswith(".txt")
            and not item.filename.endswith("_ann.txt")
            and "/." not in item.filename
        ]
        annotation_members = [
            item.filename
            for item in archive.infolist()
            if item.filename.endswith("_ann.txt")
        ]

    print(f"Found {len(coordinate_members)} coordinate tables and {len(annotation_members)} annotations")
    return annotation_members, archive_path, coordinate_members


@app.cell
def _(mo):
    mo.md("""
    ## Genomic annotation

    Join `region` and the bin index `pos` to the annotation tables and use
    `start` (bp) as Arrow's `coord`. In the seqFISH+ tables, regions 1–19 are
    the corresponding autosomes and region 20 is chrX, following the source
    data convention. The Huang Sox2 locus is on chr3; `129` and `CAST` are
    allele labels, not chromosome names.

    The raw mouse-brain table contains chrX traces but its annotation only
    covers regions 1–19. Those chrX outputs therefore have `chr` but no
    `coord` column rather than borrowing coordinates from another dataset.
    """)


@app.cell
def _(ZipFile, annotation_members, archive_path, csv, io):
    def canonical_region(region):
        return "CAST" if region.upper() == "CAST" else region

    def chromosome_for(dataset, region):
        region = canonical_region(region)
        if dataset == "mESC_5kb_Huang_et_al":
            return "chr3" if region in {"129", "CAST"} else None
        if region == "20":
            return "chrX"
        if region.isdigit() and 1 <= int(region) <= 19:
            return f"chr{int(region)}"
        return None

    annotations = {}
    with ZipFile(archive_path) as _archive:
        for member in annotation_members:
            dataset = member.split("/")[1]
            loci = {}
            with _archive.open(member) as raw:
                _reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8"), delimiter="\t")
                for row in _reader:
                    key = (canonical_region(row["region"]), int(row["pos"]))
                    loci[key] = int(row["start"])
            annotations[dataset] = loci
            print(f"{dataset}: {len(loci):,} annotated loci")
    return annotations, canonical_region, chromosome_for


@app.cell
def _(mo):
    mo.md("""
    ## Convert traces

    Rows are already contiguous by `(region, haploid)`. The parser flushes
    one Arrow file whenever that key changes and rejects a key that appears
    again later. Blank `x`, `y`, `z` values in observed tables become nulls,
    preserving all measured loci without inventing coordinates. Extra
    source columns such as `cluster` are intentionally omitted.

    File names and Arrow schema metadata retain the dataset, imputation
    method, region/allele, and haploid/cell identifier. Raw and imputed
    versions overlap biologically and must not be treated as independent
    replicates. `MAX_STRUCTURES` applies separately to each table so a test
    run samples every dataset and method.
    """)


@app.cell
def _(
    ZipFile,
    annotations,
    canonical_region,
    chromosome_for,
    csv,
    io,
    ipc,
    np,
    os,
    pa,
    re,
):
    def safe_name(value):
        cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._")
        return cleaned or "unknown"

    def method_for(member):
        name = member.rsplit("/", 1)[-1]
        if "_coor_wnan" in name:
            return "observed"
        for prefix in ("linear", "cubic", "recover"):
            if name.startswith(prefix):
                return prefix
        raise ValueError(f"Unknown coordinate method in {member}")

    def write_trace(member, region, haploid, positions, xs, ys, zs, out_dir, used_paths):
        dataset = member.split("/")[1]
        method = method_for(member)
        region = canonical_region(region)
        starts = [annotations[dataset].get((region, int(pos))) for pos in positions]
        chromosome = chromosome_for(dataset, region)

        names = ["x", "y", "z"]
        arrays = [
            pa.array(xs, type=pa.float64()),
            pa.array(ys, type=pa.float64()),
            pa.array(zs, type=pa.float64()),
        ]
        if chromosome is not None:
            names.append("chr")
            arrays.append(pa.array([chromosome] * len(positions), type=pa.string()))
        if any(start is not None for start in starts):
            if not all(start is not None for start in starts):
                raise ValueError(f"Incomplete locus annotation for {member}, {region}, {haploid}")
            names.append("coord")
            arrays.append(pa.array(starts, type=pa.int64()))

        table = pa.Table.from_arrays(arrays, names=names)
        table = table.replace_schema_metadata(
            {
                "source": "https://zenodo.org/records/10088109",
                "source_member": member,
                "dataset": dataset,
                "method": method,
                "region": region,
                "haploid": haploid,
                "coordinate_units": "published source units; unit not documented in the archive",
            }
        )
        filename = "__".join(
            safe_name(part) for part in (dataset, method, region, haploid)
        ) + ".arrow"
        output_path = out_dir / filename
        if output_path in used_paths:
            raise ValueError(f"Output filename collision: {output_path}")
        used_paths.add(output_path)
        temporary_path = output_path.with_suffix(".arrow.part")
        with ipc.new_file(temporary_path, table.schema) as writer:
            writer.write_table(table)
        os.replace(temporary_path, output_path)

        numeric = np.asarray(
            [np.nan if value is None else value for value in xs + ys + zs],
            dtype=np.float64,
        )
        finite = numeric[np.isfinite(numeric)]
        return {
            "path": output_path,
            "dataset": dataset,
            "method": method,
            "region": region,
            "haploid": haploid,
            "rows": len(positions),
            "missing_coordinate_rows": sum(
                x is None or y is None or z is None for x, y, z in zip(xs, ys, zs)
            ),
            "coordinate_min": float(finite.min()) if finite.size else None,
            "coordinate_max": float(finite.max()) if finite.size else None,
            "has_chr": chromosome is not None,
            "has_coord": any(start is not None for start in starts),
        }

    def convert_all(archive_path, coordinate_members, out_dir, max_structures):
        if max_structures is not None and max_structures < 0:
            raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
        out_dir.mkdir(parents=True, exist_ok=True)
        manifest = []
        used_paths = set()

        with ZipFile(archive_path) as archive:
            for member in coordinate_members:
                if max_structures == 0:
                    break
                dataset = member.split("/")[1]
                method = method_for(member)
                current_key = None
                closed_keys = set()
                positions, xs, ys, zs = [], [], [], []
                group_index = 0
                stop_member = False

                with archive.open(member) as raw:
                    reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""), delimiter="\t")
                    header = next(reader)
                    indices = {name: header.index(name) for name in ("region", "haploid", "pos", "x", "y", "z")}

                    def field(row, name):
                        index = indices[name]
                        return row[index] if index < len(row) else ""

                    for line_number, row in enumerate(reader, start=2):
                        try:
                            region = field(row, "region")
                            haploid = field(row, "haploid")
                            key = (canonical_region(region), haploid)
                            if key != current_key:
                                if current_key is not None:
                                    old_region, old_haploid = current_key
                                    manifest.append(
                                        write_trace(
                                            member, old_region, old_haploid,
                                            positions, xs, ys, zs, out_dir, used_paths,
                                        )
                                    )
                                    closed_keys.add(current_key)
                                    group_index += 1
                                    if max_structures is not None and group_index >= max_structures:
                                        stop_member = True
                                        break
                                if key in closed_keys:
                                    raise ValueError(f"Non-contiguous trace {key} in {member}")
                                current_key = key
                                positions, xs, ys, zs = [], [], [], []

                            positions.append(int(field(row, "pos")))
                            coordinates = []
                            for axis in ("x", "y", "z"):
                                value = field(row, axis)
                                coordinates.append(float(value) if value else None)
                            xs.append(coordinates[0])
                            ys.append(coordinates[1])
                            zs.append(coordinates[2])
                        except Exception as error:
                            raise ValueError(f"Could not parse {member}:{line_number}") from error

                    if not stop_member and current_key is not None:
                        region, haploid = current_key
                        manifest.append(
                            write_trace(
                                member, region, haploid, positions, xs, ys, zs,
                                out_dir, used_paths,
                            )
                        )

                written_here = sum(
                    item["path"].name.startswith(f"{safe_name(dataset)}__{safe_name(method)}__")
                    for item in manifest
                )
                print(f"{dataset} / {method}: {written_here:,} Arrow files")

        return manifest

    return (convert_all,)


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, archive_path, convert_all, coordinate_members):
    manifest = convert_all(archive_path, coordinate_members, OUT_DIR, MAX_STRUCTURES)
    total_rows = sum(item["rows"] for item in manifest)
    print(f"Converted {len(manifest):,} structures ({total_rows:,} rows) into {OUT_DIR}")
    return (manifest,)


@app.cell
def _(mo):
    mo.md("""
    ## Check the Arrow files

    Re-open every file produced in this run, verify its row count and required
    types, and preview representative records. `coord` is the annotated bin
    start, not the source's bin index. For all-locus-missing traces, coordinate
    ranges are empty; this is expected for observed data with null values.
    """)


@app.cell
def _(ipc, manifest, mo, pa):
    checked = []
    examples = []
    for item in manifest:
        with ipc.open_file(item["path"]) as _reader:
            table = _reader.read_all()
        assert table.num_rows == item["rows"]
        assert table.column_names[:3] == ["x", "y", "z"]
        assert all(table.schema.field(axis).type == pa.float64() for axis in ("x", "y", "z"))
        if "chr" in table.column_names:
            assert table.schema.field("chr").type == pa.string()
        if "coord" in table.column_names:
            assert table.schema.field("coord").type == pa.int64()
        checked.append(
            {
                "file": item["path"].name,
                "rows": table.num_rows,
                "missing_xyz_rows": item["missing_coordinate_rows"],
                "xyz_min": item["coordinate_min"],
                "xyz_max": item["coordinate_max"],
                "chr": item["has_chr"],
                "coord": item["has_coord"],
            }
        )
        if len(examples) < 3:
            examples.append((item["path"].name, table.slice(0, 3).to_pylist()))

    for name, rows in examples:
        print(f"\n{name}\n{rows}")
    summary = pa.Table.from_pylist(checked) if checked else pa.table({"status": ["No structures requested"]})
    summary_view = mo.ui.table(checked[:500]) if checked else mo.md("No structures requested.")
    summary_view


if __name__ == "__main__":
    app.run()
