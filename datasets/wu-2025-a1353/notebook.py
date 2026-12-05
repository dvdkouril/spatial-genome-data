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

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        r"""
        # Wu et al. (2025): single-cell Micro-C structures to Arrow

        Convert hickit `.3dg` models from
        [GSE281150](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE281150),
        the SuperSeries for **“Single-cell Micro-C profiles 3D genome structures at
        high resolution and characterizes multi-enhancer hubs”**
        ([10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)).
        Each source model becomes one Apache Arrow IPC file for uchimata.

        GSE281150 is a SuperSeries, not just the SDS experiment. The GEO index lists
        **3,804 directly downloadable models** (2,802 at 1000U and 1,002 SDS models)
        and **288 per-cell processed archives** at 200U/600U/800U. The notebook reads
        both kinds of source. It does not download the 568 GB SuperSeries TAR.

        The earlier GM12878 subseries GSE192759 also has a
        **102,110,011,821-byte (102.1 GB)** `GSE192759_5kb_10kb_20kb_3dg_files.tar.gz`.
        This exceeds the 5 GB single-file limit used here and is therefore documented
        but not downloaded. Seven large 800U per-cell archives are skipped for the
        same reason. See the caveats in `README.md`.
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

    # Set to a small integer for a trial. None processes every accessible model.
    MAX_STRUCTURES = None

    # Optional filters, useful when trying a subset. Examples:
    # SERIES_FILTER = ("GSE280482",)              # only the SDS models
    # SOURCE_NAME_GLOB = "*20kb_1.clean*"         # matching direct files/archives
    SERIES_FILTER = None
    SOURCE_NAME_GLOB = None
    INCLUDE_CELL_ARCHIVES = True

    # A task constraint, not a suggestion: never fetch a file larger than 5 GB.
    MAX_SINGLE_FILE_BYTES = 5_000_000_000
    return (
        BASE_DIR,
        DATA_DIR,
        INCLUDE_CELL_ARCHIVES,
        MAX_SINGLE_FILE_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SERIES_FILTER,
        SOURCE_NAME_GLOB,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## 1. Download and index the GEO manifest

        The small series-level `filelist.txt` provides authoritative byte sizes. For
        ordinary models, the accession in each filename determines its per-sample
        HTTPS URL. For `*_processed.tar.gz` sources, `.3dg.txt` members are read
        directly from the local archive; contacts, bigWigs, and Hi-C matrices are
        never extracted. Existing files with the expected size are reused, downloads
        go to `data/`, and outputs go to `out/` beside this notebook.
        """
    )
    return


@app.cell
def _(DATA_DIR):
    import fnmatch
    import os
    import re
    import time
    import urllib.request

    MANIFEST_URL = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/"
        "GSE281nnn/GSE281150/suppl/filelist.txt"
    )
    MANIFEST_SIZE = 537_260

    def download(url, destination, expected_size, max_bytes):
        """Fetch with an atomic temporary file; reuse only a complete cache entry."""
        destination = DATA_DIR / destination
        if destination.exists() and destination.stat().st_size == expected_size:
            return destination
        if expected_size > max_bytes:
            raise ValueError(
                f"Refusing {expected_size:,}-byte download (limit {max_bytes:,}): {url}"
            )

        temporary = destination.with_name(destination.name + ".part")
        for attempt in range(3):
            try:
                if destination.exists():
                    destination.unlink()
                temporary.unlink(missing_ok=True)
                request = urllib.request.Request(
                    url, headers={"User-Agent": "wu-2025-a1353-arrow-converter/1.0"}
                )
                with urllib.request.urlopen(request, timeout=90) as response, open(
                    temporary, "wb"
                ) as handle:
                    while chunk := response.read(1024 * 1024):
                        handle.write(chunk)
                actual_size = temporary.stat().st_size
                if actual_size != expected_size:
                    raise OSError(
                        f"Short download for {destination.name}: "
                        f"{actual_size:,} != {expected_size:,} bytes"
                    )
                os.replace(temporary, destination)
                return destination
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        raise AssertionError("unreachable")

    manifest_path = download(
        MANIFEST_URL,
        "GSE281150_filelist.txt",
        MANIFEST_SIZE,
        10_000_000,
    )

    def sample_series(accession):
        number = int(accession.removeprefix("GSM"))
        ranges = (
            (8541473, 8541568, "GSE278191"),  # 1000U, direct .3dg.txt.gz
            (8572115, 8572210, "GSE279479"),  # 600U, per-cell archives
            (8576413, 8576508, "GSE279583"),  # 800U, per-cell archives
            (8579245, 8579340, "GSE279732"),  # 200U, per-cell archives
            (8599029, 8599099, "GSE280482"),  # SDS, direct .3dg.gz
        )
        for lower, upper, series in ranges:
            if lower <= number <= upper:
                return series
        raise ValueError(f"No structure subseries recorded for {accession}")

    def read_sources(path):
        sources = []
        for line in path.read_text().splitlines()[1:]:
            fields = line.split("\t")
            if len(fields) != 5 or fields[0] != "File":
                continue
            name, size = fields[1], int(fields[3])
            if re.search(r"\.3dg(?:\.txt)?\.gz$", name):
                kind = "direct"
            elif name.endswith("_processed.tar.gz"):
                kind = "archive"
            else:
                continue
            accession = name.split("_", 1)[0]
            bucket = accession[:-3] + "nnn"
            url = (
                f"https://ftp.ncbi.nlm.nih.gov/geo/samples/{bucket}/"
                f"{accession}/suppl/{name}"
            )
            sources.append(
                {
                    "name": name,
                    "size": size,
                    "kind": kind,
                    "gsm": accession,
                    "series": sample_series(accession),
                    "url": url,
                }
            )
        return sorted(sources, key=lambda s: (s["series"], s["kind"], s["name"]))

    all_sources = read_sources(manifest_path)
    return (
        MANIFEST_URL,
        all_sources,
        download,
        fnmatch,
        manifest_path,
        re,
        sample_series,
    )


@app.cell
def _(
    INCLUDE_CELL_ARCHIVES,
    MAX_SINGLE_FILE_BYTES,
    SERIES_FILTER,
    SOURCE_NAME_GLOB,
    all_sources,
    fnmatch,
    mo,
):
    direct_sources = [s for s in all_sources if s["kind"] == "direct"]
    archive_sources = [s for s in all_sources if s["kind"] == "archive"]
    oversized_archives = [
        s for s in archive_sources if s["size"] > MAX_SINGLE_FILE_BYTES
    ]
    selected_sources = [
        s
        for s in all_sources
        if (INCLUDE_CELL_ARCHIVES or s["kind"] == "direct")
        and (SERIES_FILTER is None or s["series"] in SERIES_FILTER)
        and (
            SOURCE_NAME_GLOB is None
            or fnmatch.fnmatch(s["name"], SOURCE_NAME_GLOB)
        )
    ]
    inventory_text = f"""
    The manifest contains **{len(direct_sources):,} direct models**
    ({sum(s['size'] for s in direct_sources) / 1e9:.2f} GB compressed) and
    **{len(archive_sources):,} per-cell archives**
    ({sum(s['size'] for s in archive_sources) / 1e9:.2f} GB compressed).
    **{len(oversized_archives)}** archives exceed 5 GB and will be skipped.
    After the optional filters, **{len(selected_sources):,} input sources** remain;
    each archive normally contains 30 models (3 resolutions × 5 models ×
    standard/clean). The model limit is applied after archive members are discovered.
    """
    mo.md(inventory_text)
    return direct_sources, inventory_text, oversized_archives, selected_sources


@app.cell
def _(mo):
    mo.md(
        r"""
        ## 2. Parse hickit text and write Arrow IPC

        Every data row has five tab-separated fields: a haplotagged chromosome
        (`chr1(mat)` or `chr1a`), bin start, X, Y, Z. Some standard models start
        with `#chromosome:` length declarations; these comment lines are skipped.
        The output retains both haplotypes in one diploid model and has:

        - `x`, `y`, `z` (`float64`): copied unchanged; coordinate units are unspecified.
        - `chr` (`string`): chromosome without the haplotype suffix.
        - `coord` (`int64`): genomic bin start in bp (hg38).
        - `haplotype` (`string`): `mat`/`pat` or the published `a`/`b` code.
          The notebook does not guess which of `a`/`b` is maternal or paternal.
        - `end` (`int64`): `coord + resolution`, derived from the filename.

        Sample accession, experiment, cell, model, resolution, clean status, source,
        and assembly are also encoded in the output name and Arrow schema metadata.
        A `.clean` model is never merged with its standard counterpart. Writes are
        atomic and existing Arrow outputs are read back for the summary, not rebuilt.
        """
    )
    return


@app.cell
def _(DATA_DIR, OUT_DIR, mo, re):
    import gzip
    import io
    import tarfile

    import numpy as np
    import pyarrow as pa

    STRUCTURE_NAME = re.compile(
        r"^(?P<sample>GSM\d+)_(?P<experiment>[A-Za-z0-9-]+)_"
        r"(?P<cell>\d+)_(?P<resolution>\d+)kb_(?P<model>\d+)"
        r"(?P<clean>\.clean)?\.3dg(?:\.txt)?(?:\.gz)?$"
    )

    def structure_info(name, series, source_url, source_member=None):
        match = STRUCTURE_NAME.fullmatch(name)
        if match is None:
            raise ValueError(f"Unrecognised structure filename: {name}")
        fields = match.groupdict()
        fields.update(
            resolution=int(fields["resolution"]) * 1000,
            model=int(fields["model"]),
            clean=fields["clean"] is not None,
            series=series,
            source_url=source_url,
            source_member=source_member,
        )
        stem = (
            f"{fields['sample']}_{fields['experiment']}_{fields['cell']}_"
            f"{fields['resolution'] // 1000}kb_{fields['model']}"
            f"{'.clean' if fields['clean'] else ''}"
        )
        fields["output_path"] = OUT_DIR / f"{stem}.arrow"
        return fields

    def parse_3dg(lines, info):
        chromosomes, starts, haplotypes = [], [], []
        xs, ys, zs = [], [], []
        for line_number, line in enumerate(lines, 1):
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) != 5:
                raise ValueError(
                    f"{info['output_path'].name}: line {line_number} has "
                    f"{len(fields)} fields, expected 5"
                )
            label, start, x, y, z = fields
            label_match = re.fullmatch(r"([^()]+)\(([^()]+)\)", label)
            if label_match:
                chromosome, haplotype = label_match.groups()
            else:
                haplotype_match = re.fullmatch(
                    r"(chr(?:[0-9]+|X|Y|M))([ab])", label
                )
                if haplotype_match:
                    chromosome, haplotype = haplotype_match.groups()
                else:
                    chromosome, haplotype = label, None
            chromosomes.append(chromosome)
            haplotypes.append(haplotype)
            starts.append(int(start))
            xs.append(float(x))
            ys.append(float(y))
            zs.append(float(z))
        if not starts:
            raise ValueError(f"{info['output_path'].name}: no coordinate rows")

        coord = np.asarray(starts, dtype=np.int64)
        metadata = {
            "genome_assembly": "hg38",
            "series": info["series"],
            "sample_accession": info["sample"],
            "experiment": info["experiment"],
            "cell": info["cell"],
            "resolution_bp": str(info["resolution"]),
            "model": str(info["model"]),
            "clean": str(info["clean"]).lower(),
            "source_url": info["source_url"],
            "source_member": info["source_member"] or "",
            "coordinate_units": "not specified by GEO",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string()),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("haplotype", pa.string()),
                pa.field("end", pa.int64(), nullable=False),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )
        table = pa.Table.from_arrays(
            [
                pa.array(np.asarray(xs, dtype=np.float64)),
                pa.array(np.asarray(ys, dtype=np.float64)),
                pa.array(np.asarray(zs, dtype=np.float64)),
                pa.array(chromosomes, type=pa.string()),
                pa.array(coord),
                pa.array(haplotypes, type=pa.string()),
                pa.array(coord + info["resolution"]),
            ],
            schema=schema,
        )
        return table

    def write_arrow(table, path):
        temporary = path.with_suffix(".arrow.tmp")
        temporary.unlink(missing_ok=True)
        try:
            with pa.OSFile(str(temporary), "wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    def summarise(table, info, status):
        arrays = {
            name: table[name].to_numpy(zero_copy_only=False)
            for name in ("x", "y", "z", "coord")
        }
        result = {
            "file": info["output_path"].name,
            "status": status,
            "series": info["series"],
            "sample": info["sample"],
            "experiment": info["experiment"],
            "resolution_bp": info["resolution"],
            "model": info["model"],
            "clean": info["clean"],
            "rows": table.num_rows,
            "coord_min": int(arrays["coord"].min()),
            "coord_max": int(arrays["coord"].max()),
        }
        for axis in ("x", "y", "z"):
            values = arrays[axis]
            result[f"{axis}_min"] = float(np.nanmin(values))
            result[f"{axis}_max"] = float(np.nanmax(values))
        return result

    def convert_lines(lines, info):
        table = parse_3dg(lines, info)
        write_arrow(table, info["output_path"])
        return summarise(table, info, "converted")

    def existing_result(info):
        with pa.ipc.open_file(str(info["output_path"])) as reader:
            table = reader.read_all()
        return summarise(table, info, "cached")

    return convert_lines, existing_result, gzip, io, structure_info, tarfile


@app.cell
def _(
    DATA_DIR,
    INCLUDE_CELL_ARCHIVES,
    MAX_SINGLE_FILE_BYTES,
    MAX_STRUCTURES,
    SERIES_FILTER,
    SOURCE_NAME_GLOB,
    convert_lines,
    download,
    existing_result,
    gzip,
    io,
    mo,
    selected_sources,
    structure_info,
    tarfile,
):
    results, warnings = [], []

    for source in selected_sources:
        if MAX_STRUCTURES is not None and len(results) >= MAX_STRUCTURES:
            break
        if source["size"] > MAX_SINGLE_FILE_BYTES:
            message = (
                f"Skipped {source['name']}: {source['size']:,} bytes exceeds "
                f"the {MAX_SINGLE_FILE_BYTES:,}-byte single-file limit."
            )
            warnings.append(message)
            print(message)
            continue

        if source["kind"] == "direct":
            info = structure_info(source["name"], source["series"], source["url"])
            if info["output_path"].exists():
                results.append(existing_result(info))
                print(f"Cached {info['output_path'].name}")
                continue

        print(f"Downloading/reusing {source['name']} ({source['size'] / 1e6:.1f} MB)")
        local_path = download(
            source["url"],
            source["name"],
            source["size"],
            MAX_SINGLE_FILE_BYTES,
        )

        if source["kind"] == "direct":
            with gzip.open(local_path, "rt", encoding="utf-8") as lines:
                result = convert_lines(lines, info)
            results.append(result)
            print(f"  wrote {result['file']}: {result['rows']:,} rows")
            continue

        # Read only structure members. The original member name lacks the GSM
        # accession, so prefix it before parsing to make globally unique outputs.
        with tarfile.open(local_path, "r:gz") as archive:
            for member in archive:
                if MAX_STRUCTURES is not None and len(results) >= MAX_STRUCTURES:
                    break
                if not member.isfile() or not member.name.endswith(
                    (".3dg", ".3dg.txt")
                ):
                    continue
                original_name = member.name.rsplit("/", 1)[-1]
                qualified_name = f"{source['gsm']}_{original_name}"
                info = structure_info(
                    qualified_name,
                    source["series"],
                    source["url"],
                    source_member=member.name,
                )
                if info["output_path"].exists():
                    results.append(existing_result(info))
                    print(f"  cached {info['output_path'].name}")
                    continue
                extracted = archive.extractfile(member)
                if extracted is None:
                    raise OSError(f"Cannot read {member.name} in {local_path.name}")
                with extracted, io.TextIOWrapper(extracted, encoding="utf-8") as lines:
                    result = convert_lines(lines, info)
                results.append(result)
                print(f"  wrote {result['file']}: {result['rows']:,} rows")

    if not results:
        print("No models converted; check the filters and download warnings above.")
    return results, warnings


@app.cell
def _(MAX_STRUCTURES, mo, results, warnings):
    if results:
        coordinate_note = (
            f"Showing {len(results):,} converted/cached model(s); "
            f"row counts range from {min(r['rows'] for r in results):,} to "
            f"{max(r['rows'] for r in results):,}. `chr` and `coord` are populated "
            "for every row. Ranges below are in the published, unspecified units."
        )
        output = mo.vstack(
            [
                mo.md("## 3. Conversion summary\n\n" + coordinate_note),
                mo.ui.table(results, page_size=20),
            ]
        )
    else:
        output = mo.md(
            "## 3. Conversion summary\n\nNo models were converted. "
            "Check `MAX_STRUCTURES`, the optional filters, and any warnings."
        )
    if warnings:
        print("\n".join(warnings))
    output
    return (output,)


if __name__ == "__main__":
    app.run()
