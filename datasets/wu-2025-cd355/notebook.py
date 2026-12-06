# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.18.2"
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

        This notebook converts the diploid 3D genome models in
        [NCBI GEO GSE279479](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE279479)
        accompanying **“Single-cell Micro-C profiles 3D genome structures at high
        resolution and characterizes multi-enhancer hubs”**
        ([DOI: 10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)).
        Each published `.3dg.txt` model becomes one Arrow IPC file for uchimata.

        The 96 human GM12878 cell archives contain an expected **2,628 models**: numbered
        hickit structures at 5-, 10-, and 20-kb resolution, each with a standard and a
        `.clean` version. Only the 3D models are converted; contacts, contact matrices,
        and nucleosome-occupancy tracks in the same archives are left untouched.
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

    # Set to a small integer for a trial; None converts every model in every archive.
    MAX_STRUCTURES = None

    # Archives total 50.82 GiB. Delete an archive only after all its Arrow outputs exist.
    # Set True to retain the original per-cell archives in data/ instead.
    KEEP_ARCHIVES = False

    # PyArrow CSV block size in bytes, not a limit on the number of input or output rows.
    CSV_BLOCK_SIZE = 8 * 1024 * 1024
    return BASE_DIR, CSV_BLOCK_SIZE, DATA_DIR, KEEP_ARCHIVES, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download the per-cell archives

        GEO offers a 54,567,618,560-byte series TAR, but it is far too large to be a useful
        download. Its `filelist.txt` instead gives names and exact sizes for 96 individual
        cell archives. These total **50.82 GiB**; each is about 403–658 MiB. The notebook
        downloads only the archive currently needed, reuses complete cached files, and (by
        default) removes one only after all of its models have been converted.

        A small `data/model_manifest.json` remembers each completed archive's model names.
        Together with the existing Arrow files, it makes a later full run resumable without
        downloading an already processed archive again. An unrestricted run still transfers
        all 50.82 GiB and produces **many tens of GiB of Arrow output**; use the limit above
        for a small trial and check that sufficient disk space is available.
        """
    )
    return


@app.cell
def _():
    import os as _os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        """Atomically download one file, or reuse a cached file of the expected size."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size} bytes; expected "
                    f"{expected_size}. Delete it and run the notebook again."
                )
            return "cached"

        request = Request(url, headers={"User-Agent": "wu-2025-cd355-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size} bytes; "
                    f"expected {expected_size}."
                )
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(DATA_DIR, download_file):
    import re

    FILELIST_URL = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE279nnn/"
        "GSE279479/suppl/filelist.txt"
    )
    filelist_path = DATA_DIR / "GSE279479_filelist.txt"
    filelist_status = download_file(FILELIST_URL, filelist_path, expected_size=7_680)

    ARCHIVES = []
    for line in filelist_path.read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        if len(fields) != 5 or fields[0] != "File":
            continue
        filename = fields[1]
        match = re.match(r"(GSM\d+)_.*_processed\.tar\.gz$", filename)
        if match is None:
            raise ValueError(f"Unexpected per-cell archive name: {filename}")
        gsm = match.group(1)
        # NCBI groups sample directories as, for example, GSM8572nnn/GSM8572115.
        url = (
            f"https://ftp.ncbi.nlm.nih.gov/geo/samples/{gsm[:-4]}nnn/"
            f"{gsm}/suppl/{filename}"
        )
        ARCHIVES.append(
            {"gsm": gsm, "name": filename, "size": int(fields[3]), "url": url}
        )

    assert len(ARCHIVES) == 96, f"Expected 96 cell archives, found {len(ARCHIVES)}"
    assert all(item["size"] < 5 * 1024**3 for item in ARCHIVES)
    return ARCHIVES, filelist_status


@app.cell
def _(ARCHIVES, filelist_status, mo):
    total_gib = sum(item["size"] for item in ARCHIVES) / 1024**3
    mo.md(
        f"""
        The file list was **{filelist_status}**. It describes **{len(ARCHIVES)}**
        per-cell archives, **{total_gib:.2f} GiB** in total. GSM accessions are used
        both for their download URLs and as unique prefixes for output filenames.
        Archive size checks reject truncated cached downloads.
        """
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the hickit `.3dg` format

        Non-comment rows have exactly five tab-separated fields:

        ```
        chromosome    genomic_start_bp    x    y    z
        ```

        Standard models start with `#chromosome` length declarations and a `#unit` line;
        PyArrow skips these comments. Clean models usually have no header. Coordinates are
        written unchanged in their published model units—the optional `#unit` value is not
        applied. Genomic starts are explicit integers, rather than inferred from bead number.

        The assembly is **hg38**. Labels are retained verbatim, including `chr1a`/`chr1b`
        in standard models and `chr1(mat)`/`chr1(pat)` in clean models. There are two haploid
        copies per autosome and chrX. No centromere filtering, chromosome-name normalization,
        smoothing, recentering, or scaling is added by this conversion.
        """
    )
    return


@app.cell
def _(CSV_BLOCK_SIZE):
    from pathlib import PurePosixPath

    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.csv as csv
    import pyarrow.ipc as ipc

    INPUT_COLUMNS = ["chr", "coord", "x", "y", "z"]
    OUTPUT_SCHEMA = pa.schema(
        [
            pa.field("x", pa.float64()),
            pa.field("y", pa.float64()),
            pa.field("z", pa.float64()),
            pa.field("chr", pa.string()),
            pa.field("coord", pa.int64()),
        ],
        metadata={
            b"source": b"NCBI GEO GSE279479",
            b"reference_genome": b"hg38",
            b"method": b"single-cell Micro-C; hickit v0.1.1",
            b"coordinate_note": b"Published hickit model coordinates; no rescaling applied",
        },
    )

    def output_name(gsm, member_name):
        basename = PurePosixPath(member_name).name
        if not basename.endswith(".3dg.txt"):
            raise ValueError(f"Not a .3dg model: {member_name}")
        return f"{gsm}_{basename.removesuffix('.3dg.txt')}.arrow"

    def skip_comment_rows(row):
        """Let standard-model #chromosome/#unit lines pass through the CSV parser."""
        if row.text.startswith("#"):
            return "skip"
        raise ValueError(f"Malformed .3dg row: {row.text!r}")

    def convert_member(archive, member, gsm, output_dir):
        """Stream one gzip-compressed tar member directly into one Arrow IPC file."""
        destination = output_dir / output_name(gsm, member.name)
        temporary = destination.with_suffix(".arrow.part")
        source = archive.extractfile(member)
        if source is None:
            raise ValueError(f"Cannot read {member.name} from {archive.name}")

        reader = csv.open_csv(
            source,
            read_options=csv.ReadOptions(
                column_names=INPUT_COLUMNS,
                block_size=CSV_BLOCK_SIZE,
                use_threads=True,
            ),
            parse_options=csv.ParseOptions(
                delimiter="\t", invalid_row_handler=skip_comment_rows
            ),
            convert_options=csv.ConvertOptions(
                column_types={
                    "chr": pa.string(),
                    "coord": pa.int64(),
                    "x": pa.float64(),
                    "y": pa.float64(),
                    "z": pa.float64(),
                }
            ),
        )

        rows = 0
        ranges = {axis: [float("inf"), float("-inf")] for axis in ("x", "y", "z")}
        try:
            with source, temporary.open("wb") as sink:
                with ipc.new_file(sink, OUTPUT_SCHEMA) as writer:
                    for input_batch in reader:
                        batch = pa.RecordBatch.from_arrays(
                            [input_batch[name] for name in OUTPUT_SCHEMA.names],
                            schema=OUTPUT_SCHEMA,
                        )
                        writer.write_batch(batch)
                        rows += batch.num_rows
                        for axis in ("x", "y", "z"):
                            extrema = pc.min_max(batch[axis]).as_py()
                            if extrema["min"] is not None:
                                ranges[axis][0] = min(ranges[axis][0], extrema["min"])
                                ranges[axis][1] = max(ranges[axis][1], extrema["max"])
            if rows == 0:
                raise ValueError(f"No coordinates found in {member.name}")
            temporary.replace(destination)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

        return {
            "structure": destination.stem,
            "variant": "clean" if ".clean." in member.name else "standard",
            "rows": rows,
            "x_min": ranges["x"][0],
            "x_max": ranges["x"][1],
            "y_min": ranges["y"][0],
            "y_max": ranges["y"][1],
            "z_min": ranges["z"][0],
            "z_max": ranges["z"][1],
            "MiB": round(destination.stat().st_size / 1024**2, 2),
            "path": destination,
        }

    return convert_member, output_name


@app.cell
def _(ARCHIVES, DATA_DIR, KEEP_ARCHIVES, MAX_STRUCTURES, OUT_DIR, convert_member, output_name, download_file):
    import json
    import os as _os
    import tarfile as _tarfile

    manifest_path = DATA_DIR / "model_manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {}

    conversion_log = []
    archive_log = []
    already_present = 0
    remaining = MAX_STRUCTURES

    for info in ARCHIVES:
        if remaining == 0:
            break

        archive_path = DATA_DIR / info["name"]
        cached_models = manifest.get(info["name"], {}).get("models", [])
        if cached_models and all((OUT_DIR / row["output"]).exists() for row in cached_models):
            already_present += len(cached_models)
            archive_log.append({"archive": info["name"], "status": "outputs cached", "models": len(cached_models)})
            continue

        print(f"Reading {info['name']} ({info['size'] / 1024**2:.1f} MiB)", flush=True)
        status = download_file(info["url"], archive_path, info["size"])
        converted_before = len(conversion_log)
        present_before = already_present
        models = []
        scan_complete = True

        # Iterate sequentially: no member is extracted to disk and no gzip member is read twice.
        with _tarfile.open(archive_path, mode="r:gz") as archive:
            for member in archive:
                if not member.isfile() or not member.name.endswith(".3dg.txt"):
                    continue

                model_filename = output_name(info["gsm"], member.name)
                models.append({"member": member.name, "output": model_filename})
                if (OUT_DIR / model_filename).exists():
                    already_present += 1
                    continue
                if remaining is not None and len(conversion_log) - converted_before >= remaining:
                    scan_complete = False
                    break

                result = convert_member(archive, member, info["gsm"], OUT_DIR)
                conversion_log.append(result)

        if scan_complete:
            manifest[info["name"]] = {"gsm": info["gsm"], "models": models}
            temporary_manifest = manifest_path.with_suffix(".json.part")
            temporary_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            _os.replace(temporary_manifest, manifest_path)

            all_outputs_exist = models and all(
                (OUT_DIR / row["output"]).exists() for row in models
            )
            if all_outputs_exist and not KEEP_ARCHIVES:
                archive_path.unlink()

        if remaining is not None:
            remaining -= len(conversion_log) - converted_before
        archive_log.append(
            {
                "archive": info["name"],
                "status": (
                    f"{status}; {len(conversion_log) - converted_before} converted; "
                    f"{already_present - present_before} cached"
                    + ("; complete" if scan_complete else "; limit reached")
                ),
                "models": len(models),
            }
        )
        print(archive_log[-1]["status"], flush=True)

    return already_present, archive_log, conversion_log, remaining


@app.cell
def _(MAX_STRUCTURES, conversion_log, mo):
    mo.md(
        f"""
        ## Conversion results

        The current limit is **{MAX_STRUCTURES!r}** (where `None` means all). Models are
        visited in archive order; a limited run is a format/output check, not a balanced
        sample of cells or resolutions. Existing outputs are reused. A partially used
        archive is retained so increasing the limit does not force another download.

        `out/<GSM>_<cell>_<resolution>_<replicate>[.clean].arrow` contains one structure,
        with columns `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64).
        Files are written through `pyarrow.ipc.new_file`, streamed in record batches, and
        atomically renamed only after successful completion.
        """
    )
    return


@app.cell
def _(OUT_DIR, already_present, archive_log, conversion_log, mo, remaining):
    output_files = sorted(OUT_DIR.glob("*.arrow"))
    summary = {
        "arrow_files_in_out": len(output_files),
        "written_this_run": len(conversion_log),
        "rows_written_this_run": sum(row["rows"] for row in conversion_log),
        "cached_models_skipped": already_present,
        "archives_inspected_this_run": len(archive_log),
        "output_size_GiB": round(sum(path.stat().st_size for path in output_files) / 1024**3, 3),
        "remaining_conversion_allowance": remaining,
    }
    print(summary, flush=True)
    if conversion_log:
        display_rows = [
            {key: value for key, value in row.items() if key != "path"}
            for row in conversion_log
        ]
        result_view = mo.vstack(
            [mo.md(f"```text\n{summary}\n```"), mo.ui.table(display_rows)]
        )
    else:
        result_view = mo.vstack(
            [mo.md(f"```text\n{summary}\n```"), mo.md("No new models were converted.")]
        )
    result_view
    return output_files, summary


@app.cell
def _(conversion_log, mo, output_files):
    import pyarrow as _pa
    import pyarrow.ipc as _ipc

    # Read only the first record batch, not potentially million-row whole structures.
    preferred = [row["path"] for row in conversion_log[:3]]
    preview_paths = preferred or output_files[:3]
    previews = []
    expected_names = ["x", "y", "z", "chr", "coord"]
    expected_types = [_pa.float64(), _pa.float64(), _pa.float64(), _pa.string(), _pa.int64()]
    for path in preview_paths:
        with _pa.OSFile(str(path), "rb") as source:
            with _ipc.open_file(source) as reader:
                assert reader.schema.names == expected_names
                assert list(reader.schema.types) == expected_types
                first_batch = reader.get_record_batch(0)
                previews.append(
                    {
                        "file": path.name,
                        "schema": "x/y/z float64; chr string; coord int64",
                        "first_3_beads": str(first_batch.slice(0, 3).to_pylist()),
                    }
                )

    if previews:
        for preview in previews:
            print(preview, flush=True)
        preview_view = mo.ui.table(previews)
    else:
        preview_view = mo.md("No Arrow files are available to preview yet.")
    preview_view
    return (previews,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ### Full-run checklist

        Set `MAX_STRUCTURES = None` and ensure enough space for the 50.82-GiB download
        stream and the much larger collection of uncompressed Arrow outputs. A complete
        manifest should contain 96 archives and the final `out/` directory should contain
        2,628 files if the deposit inventory is unchanged. Standard and clean models have
        different bead counts: clean models omit some bins, so this difference is expected.
        """
    )
    return


if __name__ == "__main__":
    app.run()
