# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.17.0"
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

        Convert the 3D genome coordinates in
        [GSE279583](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE279583),
        accompanying **“Single-cell Micro-C profiles 3D genome structures at high
        resolution and characterizes multi-enhancer hubs”**
        ([DOI](https://doi.org/10.1038/s41588-025-02247-6)). Each Arrow IPC file
        contains one haplotype-resolved structure from one GM12878 cell.

        The deposit is large: 96 per-cell archives total **274.9 GB**. By default the
        notebook processes every cell, but `CELL_IDS` and `MAX_STRUCTURES` below make
        a small trial possible. Downloads and outputs are cached beside this notebook.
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

    # Examples: CELL_IDS = [4] selects the smallest archive (cell GM-800U_004).
    # None selects all 96 cells. IDs are the integers at the ends of the cell names.
    CELL_IDS = None
    # Set to a small integer for a trial; None means no structure-count limit.
    MAX_STRUCTURES = None
    # Full conversion needs space not only for outputs but also for 274.9 GB of archives.
    # Set True to remove each archive after its structures have been processed.
    DELETE_ARCHIVES_AFTER_CONVERSION = False
    CHUNK_ROWS = 100_000
    return (
        BASE_DIR,
        CELL_IDS,
        CHUNK_ROWS,
        DATA_DIR,
        DELETE_ARCHIVES_AFTER_CONVERSION,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download the GEO manifest and selected cell archives

        `filelist.txt` supplies exact names and byte sizes for all 96 individual sample
        archives. Using these URLs avoids downloading the equally large aggregate TAR.
        Downloads are atomic and resumable; complete cached files are checked by size.
        The other archive members (FASTQ, contacts, bigWig, `.hic`, and `.mcool`) are
        never extracted.
        """
    )
    return


@app.cell
def _():
    import os
    import re
    import shutil
    from urllib.request import Request, urlopen

    FILELIST_URL = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE279nnn/"
        "GSE279583/suppl/filelist.txt"
    )
    FILELIST_SIZE = 7_775
    ARCHIVE_NAME_RE = re.compile(
        r"(?P<gsm>GSM\d+)_(?P<cell>GM-800U_(?P<cell_id>\d{3}))_processed\.tar\.gz$"
    )

    def download_file(url, destination, expected_size):
        """Download to data/ with a resumable .part file, then atomically rename."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if expected_size is not None and actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Remove it and rerun to replace the file."
                )
            print(f"Using cached {destination.name} ({actual_size / 1e9:.3f} GB)")
            return "cached"

        temporary = destination.with_name(destination.name + ".part")
        offset = temporary.stat().st_size if temporary.exists() else 0
        headers = {"User-Agent": "wu-2025-arrow-converter/1.0"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        print(
            f"Downloading {destination.name}"
            + (f" (resuming at {offset:,} bytes)" if offset else "")
            + (
                f"; expected {expected_size / 1e9:.3f} GB"
                if expected_size is not None
                else ""
            )
        )
        request = Request(url, headers=headers)
        with urlopen(request, timeout=120) as response:
            # A server that ignores Range must not append a complete response to .part.
            mode = "ab" if offset and response.status == 206 else "wb"
            if mode == "wb":
                offset = 0
            with temporary.open(mode) as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)

        actual_size = temporary.stat().st_size
        if expected_size is not None and actual_size != expected_size:
            raise ValueError(
                f"Incomplete download {temporary}: {actual_size:,} bytes; expected "
                f"{expected_size:,}. Rerun to resume."
            )
        os.replace(temporary, destination)
        return "downloaded"

    def read_archive_manifest(text):
        records = []
        for line in text.splitlines():
            fields = line.split("\t")
            if len(fields) != 5 or fields[0] != "File":
                continue
            _, filename, _, size, _ = fields
            match = ARCHIVE_NAME_RE.fullmatch(filename)
            if match is None:
                continue
            gsm = match.group("gsm")
            records.append(
                {
                    "gsm": gsm,
                    "cell": match.group("cell"),
                    "cell_id": int(match.group("cell_id")),
                    "filename": filename,
                    "size": int(size),
                    "url": (
                        f"https://ftp.ncbi.nlm.nih.gov/geo/samples/{gsm[:-3]}nnn/"
                        f"{gsm}/suppl/{filename}"
                    ),
                }
            )
        return sorted(records, key=lambda record: record["cell_id"])

    return ARCHIVE_NAME_RE, FILELIST_SIZE, FILELIST_URL, download_file, read_archive_manifest


@app.cell
def _(CELL_IDS, DATA_DIR, FILELIST_SIZE, FILELIST_URL, download_file, read_archive_manifest):
    filelist_path = DATA_DIR / "GSE279583_filelist.txt"
    download_file(FILELIST_URL, filelist_path, FILELIST_SIZE)
    all_archives = read_archive_manifest(filelist_path.read_text(encoding="utf-8"))
    if len(all_archives) != 96:
        raise ValueError(f"Expected 96 cell archives in the GEO manifest; found {len(all_archives)}")

    selected_ids = set(CELL_IDS) if CELL_IDS is not None else None
    selected_archives = [
        record
        for record in all_archives
        if selected_ids is None or record["cell_id"] in selected_ids
    ]
    if selected_ids is not None:
        found_ids = {record["cell_id"] for record in selected_archives}
        if found_ids != selected_ids:
            raise ValueError(f"Unknown CELL_IDS: {sorted(selected_ids - found_ids)}")

    selected_download_bytes = sum(record["size"] for record in selected_archives)
    print(
        f"Selected {len(selected_archives)} archives, "
        f"{selected_download_bytes / 1e9:.1f} GB before Arrow outputs."
    )
    archive_preview = [
        {
            "cell": record["cell"],
            "gsm": record["gsm"],
            "download_GB": round(record["size"] / 1e9, 3),
        }
        for record in selected_archives[:10]
    ]
    archive_preview
    return all_archives, archive_preview, selected_archives, selected_download_bytes


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the two published 3DG layouts

        Members are discovered with a filename expression rather than GEO's incomplete
        file descriptions. The inspected cell has five random-seed replicates at each
        resolution (5, 10, and 20 kb), both before and after `dip-c clean3`: 30 files.

        Every numeric row is `chromosome/haplotype, bin start, x, y, z`. Original files
        begin with `#chromosome:` length declarations and use labels such as `chr1a`;
        cleaned files have no headers and use labels such as `chr1(mat)`. Both are
        supported, comments are omitted, labels are copied verbatim into `chr`, and
        coordinates are neither rescaled nor aligned. The paper identifies **hg38** but
        the files do not declare coordinate units.

        Outputs are named by cell, bin size, replicate, and variant. One record batch is
        written per 100,000 source rows, so a whole 5 kb model need not fit in memory.
        """
    )
    return


@app.cell
def _(CHUNK_ROWS, OUT_DIR, os, re):
    import io
    import tarfile

    import numpy as np
    import pyarrow as pa

    STRUCTURE_NAME_RE = re.compile(
        r"(?P<cell>GM-800U_(?P<cell_id>\d{3}))_"
        r"(?P<resolution_kb>\d+)kb_(?P<replicate>\d+)"
        r"(?P<cleaned>\.clean)?\.3dg\.txt$"
    )

    def structure_info(member_name, archive_record):
        match = STRUCTURE_NAME_RE.fullmatch(member_name.rsplit("/", 1)[-1])
        if match is None:
            return None
        variant = "clean" if match.group("cleaned") else "original"
        resolution_bp = int(match.group("resolution_kb")) * 1_000
        info = {
            "cell": match.group("cell"),
            "resolution_bp": resolution_bp,
            "replicate": int(match.group("replicate")),
            "variant": variant,
            "source_member": member_name,
        }
        info["output_name"] = (
            f"{archive_record['gsm']}_{info['cell']}_"
            f"{resolution_bp // 1000}kb_{info['replicate']}_{variant}.arrow"
        )
        return info

    def existing_output_summary(output_path, info):
        schema_names = ["x", "y", "z", "chr", "coord"]
        with pa.memory_map(str(output_path), "rb") as source:
            reader = pa.ipc.open_file(source)
            if reader.schema.names != schema_names:
                raise ValueError(
                    f"Unexpected schema in cached {output_path}; remove it and rerun."
                )
            rows = sum(
                reader.get_batch(index).num_rows
                for index in range(reader.num_record_batches)
            )
        return {
            **info,
            "output": output_path.name,
            "status": "cached",
            "rows": rows,
            "chromosomes": None,
            "nonfinite_values": None,
            "coordinate_min": None,
            "coordinate_max": None,
            "arrow_bytes": output_path.stat().st_size,
        }

    def convert_structure(archive, member, info, output_path):
        schema = pa.schema(
            [
                pa.field("x", pa.float64()),
                pa.field("y", pa.float64()),
                pa.field("z", pa.float64()),
                pa.field("chr", pa.string()),
                pa.field("coord", pa.int64()),
            ],
            metadata={
                b"source": b"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE279583",
                b"source_member": member.name.encode(),
                b"genome_assembly": b"hg38",
                b"cell": info["cell"].encode(),
                b"resolution_bp": str(info["resolution_bp"]).encode(),
                b"replicate": str(info["replicate"]).encode(),
                b"variant": info["variant"].encode(),
                b"coordinate_units": b"not declared in source; values copied unchanged",
            },
        )
        temporary = output_path.with_name(output_path.name + ".part")
        chromosomes = set()
        chrom_column = []
        coord_column = []
        xyz_column = []
        rows = 0
        comment_lines = 0
        nonfinite_values = 0
        min_xyz = np.full(3, np.inf)
        max_xyz = np.full(3, -np.inf)
        min_coord = None
        max_coord = None

        try:
            with temporary.open("wb") as sink:
                with pa.ipc.new_file(sink, schema) as writer:
                    def flush_batch():
                        nonlocal rows, nonfinite_values, min_coord, max_coord
                        nonlocal min_xyz, max_xyz
                        if not xyz_column:
                            return
                        xyz = np.asarray(xyz_column, dtype=np.float64)
                        coords = np.asarray(coord_column, dtype=np.int64)
                        batch = pa.RecordBatch.from_arrays(
                            [
                                pa.array(xyz[:, 0], type=pa.float64()),
                                pa.array(xyz[:, 1], type=pa.float64()),
                                pa.array(xyz[:, 2], type=pa.float64()),
                                pa.array(chrom_column, type=pa.string()),
                                pa.array(coords, type=pa.int64()),
                            ],
                            schema=schema,
                        )
                        writer.write_batch(batch)
                        rows += len(xyz)
                        chromosomes.update(chrom_column)
                        nonfinite_values += int((~np.isfinite(xyz)).sum())
                        for axis in range(3):
                            finite = xyz[np.isfinite(xyz[:, axis]), axis]
                            if finite.size:
                                min_xyz[axis] = min(min_xyz[axis], float(finite.min()))
                                max_xyz[axis] = max(max_xyz[axis], float(finite.max()))
                        batch_min = int(coords.min())
                        batch_max = int(coords.max())
                        min_coord = batch_min if min_coord is None else min(min_coord, batch_min)
                        max_coord = batch_max if max_coord is None else max(max_coord, batch_max)
                        chrom_column.clear()
                        coord_column.clear()
                        xyz_column.clear()

                    extracted = archive.extractfile(member)
                    if extracted is None:
                        raise ValueError(f"Cannot read {member.name}")
                    with io.TextIOWrapper(extracted, encoding="utf-8") as lines:
                        for line_number, line in enumerate(lines, start=1):
                            if not line.strip() or line.lstrip().startswith("#"):
                                comment_lines += 1
                                continue
                            fields = line.split()
                            if len(fields) != 5:
                                raise ValueError(
                                    f"{member.name}:{line_number}: expected 5 fields, "
                                    f"found {len(fields)}"
                                )
                            chromosome, coord = fields[:2]
                            try:
                                position = int(coord)
                                xyz = [float(value) for value in fields[2:]]
                            except ValueError as error:
                                raise ValueError(
                                    f"Cannot parse {member.name}:{line_number}: {line!r}"
                                ) from error
                            if position < 0:
                                raise ValueError(
                                    f"Negative genomic position at {member.name}:{line_number}"
                                )
                            chrom_column.append(chromosome)
                            coord_column.append(position)
                            xyz_column.append(xyz)
                            if len(xyz_column) >= CHUNK_ROWS:
                                flush_batch()
                        flush_batch()
            if rows == 0:
                raise ValueError(f"No coordinate rows found in {member.name}")
            os.replace(temporary, output_path)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

        return {
            **info,
            "output": output_path.name,
            "status": "converted",
            "rows": rows,
            "chromosomes": len(chromosomes),
            "comment_lines": comment_lines,
            "nonfinite_values": nonfinite_values,
            "coordinate_min": min_xyz.tolist(),
            "coordinate_max": max_xyz.tolist(),
            "coord_min": min_coord,
            "coord_max": max_coord,
            "source_bytes": member.size,
            "arrow_bytes": output_path.stat().st_size,
        }

    return (
        STRUCTURE_NAME_RE,
        convert_structure,
        existing_output_summary,
        np,
        pa,
        structure_info,
        tarfile,
    )


@app.cell
def _(
    DATA_DIR,
    DELETE_ARCHIVES_AFTER_CONVERSION,
    MAX_STRUCTURES,
    OUT_DIR,
    convert_structure,
    download_file,
    existing_output_summary,
    selected_archives,
    structure_info,
    tarfile,
):
    conversion_log = []
    structures_seen = 0
    for archive_record in selected_archives:
        if MAX_STRUCTURES is not None and structures_seen >= MAX_STRUCTURES:
            break
        archive_path = DATA_DIR / archive_record["filename"]
        download_file(archive_record["url"], archive_path, archive_record["size"])
        print(f"Reading structures from {archive_path.name}")
        with tarfile.open(archive_path, mode="r:gz") as archive:
            for member in archive:
                if not member.isfile():
                    continue
                info = structure_info(member.name, archive_record)
                if info is None:
                    continue
                if MAX_STRUCTURES is not None and structures_seen >= MAX_STRUCTURES:
                    break
                structures_seen += 1
                output_path = OUT_DIR / info["output_name"]
                if output_path.exists():
                    item_summary = existing_output_summary(output_path, info)
                else:
                    print(f"Converting {member.name} ({member.size / 1e6:.1f} MB uncompressed)")
                    item_summary = convert_structure(archive, member, info, output_path)
                conversion_log.append(item_summary)
                print(
                    f"  {item_summary['status']}: {item_summary['output']} — "
                    f"{item_summary['rows']:,} beads"
                )
        if DELETE_ARCHIVES_AFTER_CONVERSION:
            archive_path.unlink()
            print(f"Removed source archive {archive_path.name}")

    if not conversion_log:
        raise RuntimeError("No .3dg.txt structures were found in the selected archives")
    conversion_log
    return (conversion_log,)


@app.cell
def _(conversion_log, mo):
    converted = sum(item["status"] == "converted" for item in conversion_log)
    beads = sum(item["rows"] for item in conversion_log)
    arrow_bytes = sum(item["arrow_bytes"] for item in conversion_log)
    summary_message = mo.md(
        f"""
        ## Conversion summary

        This run produced or reused **{len(conversion_log)} Arrow files**
        ({converted} newly converted), containing **{beads:,} beads** and
        **{arrow_bytes / 1e6:.1f} MB** in total. The table above includes row counts,
        coordinate ranges, and source/output provenance for newly converted files.

        All files have the columns `x`, `y`, `z` (float64), `chr` (string), and
        `coord` (int64). The final cell previews the first output. Existing `.arrow`
        files are reused after checking their IPC schema; delete one to reconvert it.
        """
    )
    summary_message
    return arrow_bytes, beads, converted, summary_message


@app.cell
def _(OUT_DIR, conversion_log, pa):
    first_output = OUT_DIR / conversion_log[0]["output"]
    with pa.memory_map(str(first_output), "rb") as source:
        reader = pa.ipc.open_file(source)
        first_batch = reader.get_batch(0)
        first_rows = first_batch.slice(0, 5).to_pylist()
        schema_metadata = reader.schema.metadata
    print(first_output.name)
    first_rows
    return first_batch, first_output, first_rows, reader, schema_metadata


if __name__ == "__main__":
    app.run()
