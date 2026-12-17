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
        r"""
        # Liu et al. (2025): single-cell FOF-CT traces to Arrow

        Convert the 29 FOF-CT DNA-spot/trace CSV files associated with
        **“Tracing the evolution of single-cell 3D genomes in Kras-driven cancers”**
        ([DOI 10.1038/s41588-025-02297-w](https://doi.org/10.1038/s41588-025-02297-w))
        from the [4DN publication page](https://data.4dnucleome.org/publications/e83173f7-95e4-40ad-9748-e13b2a518fc6/#expsets-table).

        A CSV is **not one structure**: each `Trace_ID` is one chromosome trace in one
        cell. The complete deposit has **1,182,597 traces** (16,899,953 detected spots),
        so this notebook writes one Arrow IPC file per trace and leaves missing loci absent.
        Coordinates remain in the published micron units. `chr` and `coord` come directly
        from `Chrom` and `Chrom_Start` (mm10/GRCm38).
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # None converts all 1,182,597 traces. For a quick trial, use 100 or 500 first.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    S3_PREFIX = (
        "https://4dn-open-data-public.s3.amazonaws.com/"
        "fourfront-webprod/wfoutput"
    )
    return BASE_DIR, DATA_DIR, MAX_DOWNLOAD_BYTES, MAX_STRUCTURES, OUT_DIR, S3_PREFIX


@app.cell
def _(S3_PREFIX):
    from collections import namedtuple

    Source = namedtuple(
        "Source", "accession size md5 uuid original_filename"
    )

    # Accession, bytes, MD5, S3 object parent UUID, and submitter's original filename.
    # A small standard-schema file and a small GeneName-schema file come first so a
    # limited run exercises both layouts. Altogether these are 1,604,736,292 bytes.
    SOURCES = (
        Source("4DNFIS6NNMB8", 219385, "924a5cbf31cde7370f88195420e1b72e", "10846d1c-9956-4778-b002-09ac9a9318bd", "Pancreas_Mtx_dateset_PanIN_Red.csv"),
        Source("4DNFIEDZTLFH", 4077949, "209a03cd107ac483d612165952d0e0da", "2069c7db-7ded-40eb-9956-e5839fde572e", "lung_fine_scale_AdenomaR_Mtx_reupload.csv"),
        Source("4DNFI1RAST4K", 515511, "18ba5424ee79222ceae430c2fd00160d", "46b3ac2c-4b6f-4b91-976f-048339296710", "Pancreas_Mtx_dateset_PanIN_Yellow.csv"),
        Source("4DNFIYLEE3DD", 594666, "52c17204988ec4da8491f19f6e707c8a", "2c33387d-9691-4670-9bfa-77fd438fe8ae", "CellLine_Mtx_dateset5_shRnf2-3.csv"),
        Source("4DNFI98GTV84", 892160, "d608d2e67de3ac4010cfdadc28763942", "a799a416-6e0d-47cd-bd39-0b527b3b6bf7", "Pancreas_Mtx_dateset_PanIN_Green.csv"),
        Source("4DNFIGQ7OKN3", 2259510, "bc8ebe7efb484fd4b5bbbc0497150535", "fa763097-e393-4f9a-aee1-984b4f0d195e", "Pancreas_Mtx_dateset_PDAC_Green.csv"),
        Source("4DNFI6TMTKB5", 2639168, "428fc190f8c7695d334cad5f700373b2", "b8a454c2-91af-4a1d-b5f8-a38e6cfa9d72", "CellLine_Mtx_dateset4_shRnf2-1.csv"),
        Source("4DNFI9PYHEEB", 4642931, "638b8178db49b17ac6eba13a2a5fa124", "f2a12914-64f6-4ebb-a0f3-e5f2ee575ae9", "lung_large_scale_AdenomaR_Mtx.csv"),
        Source("4DNFI4QHGRUR", 5261288, "0e940c3b33711fe2d58b7cd1375d5e83", "d42471cb-46b4-4ffa-8d04-ce8505a0a083", "CellLine_Mtx_dateset2_shNTC.csv"),
        Source("4DNFIKRETM5X", 7163287, "482c301056e105f28865f7992d99c68e", "b5f13574-48c5-4cb7-a50d-14b09f6c70f3", "CellLine_Mtx_dateset6_shRnf2-3.csv"),
        Source("4DNFI72BLY59", 9138524, "81979f70d8e2d35ea7b8e45d44ffb2a1", "91b3cd00-46be-46e0-bd6b-1f94f20fb912", "Pancreas_Mtx_dateset_WT.csv"),
        Source("4DNFI4X3AQTL", 12055882, "488035e8ce0ff42f495c7da828312d13", "71ea1716-de9e-4866-98b0-0037db06b5f8", "CellLine_Mtx_dateset1_shNTC.csv"),
        Source("4DNFI2N3SWH1", 18588504, "701d44fec0e52f8c031b7e6fd9521168", "767ea379-0d4f-4550-8c99-bf4903dfae90", "lung_large_scale_AdenomaG_Mtx.csv"),
        Source("4DNFIRG8WLQ3", 20486948, "9c5093403b971b48cd91202198708fbc", "cc2e7cab-4486-4bf5-92df-7694bda1cf1e", "CellLine_Mtx_dateset14_Rnf2_dtag.csv"),
        Source("4DNFIYV18VMP", 22471465, "bc9cbee42bf08913704ef2659d02336a", "1c726a72-e0fa-4b0a-be20-9f775d33efb5", "lung_large_scale_AdenomaGR_Mtx.csv"),
        Source("4DNFI25CJ29K", 27935281, "c0a83ed07ac51473256bb09a47378d1e", "37f4b673-d613-418b-a810-2a8f5f3f4efa", "lung_fine_scale_AdenomaGR_Mtx_reupload.csv"),
        Source("4DNFICJ1A7HO", 28295245, "64388ee401dbfba6fbc5d6a059ba2d2d", "02ec4884-4ae3-4801-9de6-e0a153ffca43", "CellLine_Mtx_dateset7_shRnf2-3.csv"),
        Source("4DNFIBLLDDJH", 30815726, "a0475484dde93f421c6b51edde4f477a", "f4aec8f7-2017-475b-aa2b-d24c36cece77", "lung_fine_scale_AdenomaG_Mtx_reupload.csv"),
        Source("4DNFI74RK6U3", 37082524, "2f0a1527a11618f3c4ffbe167686b303", "3540f3df-310d-4f76-b91a-a65cc81c9761", "CellLine_Mtx_dateset3_shRnf2-1.csv"),
        Source("4DNFICOZ6XHZ", 37690562, "5c4707dacc8595a97170bc2a7b9639e3", "011c6c60-ec0b-432c-8925-6423c632cb59", "CellLine_Mtx_dateset11_shRnf2-I53S-rescue.csv"),
        Source("4DNFIHUJ2ER3", 43097187, "80e296f3574d3b9549ecc17008151917", "701d8530-c7eb-411f-8564-e421fff2d1ee", "CellLine_Mtx_dateset13_Rnf2_no-dtag.csv"),
        Source("4DNFIRXOU8YC", 49618899, "b870e2981c2aa1f8f6f398887f19aba9", "0b72d68c-5c5a-4a61-963a-7f30355554bb", "CellLine_Mtx_dateset9_shRnf2-WT-rescue.csv"),
        Source("4DNFIHSXQZIV", 58395247, "c48c6b18b4814ed2bcd767352abcc971", "7f3cedc9-2458-48c8-bdc8-95438d8f520f", "CellLine_Mtx_dateset10_shRnf2-I53S-rescue.csv"),
        Source("4DNFITZBMT6Q", 63671004, "706c6551d79a09a70f14f037088e55be", "196dec1a-72ef-478b-a714-8481470bb418", "CellLine_Mtx_dateset8_shRnf2-WT-rescue.csv"),
        Source("4DNFIUI3V498", 82053637, "f1183fa11c688cb1cfbd3d46b74d1524", "10b1d1ee-fa10-4894-a7ff-4adee60607e3", "CellLine_Mtx_dateset12_Rnf2_no-dtag.csv"),
        Source("4DNFI3LNHCTH", 83853165, "7bec9e88a88c650c33a6c43d0274f9e2", "b70df4ae-75a9-4c07-96ef-42bbc8869e5b", "lung_large_scale_WT_Mtx.csv"),
        Source("4DNFIEC1D26L", 167659405, "f34991e027e16c8856d5d5ce4e9dd0ea", "2229c9c9-2aa6-4cf1-850b-29ffefd74445", "lung_fine_scale_WT_Mtx.csv"),
        Source("4DNFIU7X8FJJ", 218824111, "a6ffa99bae9e62f4d757aa5a66add5be", "a21b73af-2ba3-42b3-9a57-e90f989668a1", "lung_large_scale_LUAD_Mtx.csv"),
        Source("4DNFI75QYDB6", 564737121, "b2c1e20ccec83ec141187f4065f32aff", "f1382ed0-0bcf-420d-a438-2366000fa6f8", "lung_fine_scale_LUAD_Mtx_reupload.csv"),
    )

    def source_url(source):
        return f"{S3_PREFIX}/{source.uuid}/{source.accession}.csv"

    inventory = [
        {
            "accession": source.accession,
            "bytes": source.size,
            "original_filename": source.original_filename,
        }
        for source in SOURCES
    ]
    if len(SOURCES) != 29 or len({source.accession for source in SOURCES}) != 29:
        raise ValueError("The checked-in 4DN manifest must contain 29 unique files")
    if sum(source.size for source in SOURCES) != 1_604_736_292:
        raise ValueError("The source sizes do not match the checked-in total")
    return SOURCES, Source, inventory, source_url


@app.cell
def _(SOURCES, inventory, mo):
    mo.vstack(
        [
            mo.md(
                f"""
                ## Source inventory

                The checked-in manifest contains **{len(SOURCES)}** files totaling
                **{sum(source.size for source in SOURCES) / 1024**3:.2f} GiB**.
                Files are named by immutable 4DN accession and fetched from their public
                S3 `open_data_url`; anonymous portal `@@download` URLs can return 403.
                Only files needed for the selected structures are downloaded.
                """
            ),
            mo.ui.table(inventory),
        ]
    )
    return


@app.cell
def _(DATA_DIR, MAX_DOWNLOAD_BYTES, S3_PREFIX, source_url):
    import hashlib
    import os
    import time
    import urllib.request

    def file_md5(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "md5").hexdigest()

    def download_file(source):
        """Reuse a valid cache, or download atomically and verify size and MD5."""
        if source.size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing {source.accession}: larger than 5 GiB")
        destination = DATA_DIR / f"{source.accession}.csv"
        if (
            destination.exists()
            and destination.stat().st_size == source.size
            and file_md5(destination) == source.md5
        ):
            print(f"Cached    {source.accession}.csv ({source.size:,} bytes)")
            return destination, "cached"

        temporary = destination.with_suffix(".csv.part")
        url = source_url(source)
        for attempt in range(1, 4):
            try:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "liu-2025-arrow-converter/1.0"}
                )
                with urllib.request.urlopen(request, timeout=180) as response:
                    with temporary.open("wb") as output:
                        while chunk := response.read(4 * 1024**2):
                            output.write(chunk)
                actual_size = temporary.stat().st_size
                if actual_size != source.size:
                    raise IOError(
                        f"{source.accession}: {actual_size:,} bytes; "
                        f"expected {source.size:,}"
                    )
                actual_md5 = file_md5(temporary)
                if actual_md5 != source.md5:
                    raise IOError(f"{source.accession}: MD5 mismatch")
                os.replace(temporary, destination)
                print(f"Downloaded {source.accession}.csv ({source.size:,} bytes)")
                return destination, "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 3:
                    raise
                print(f"Download attempt {attempt} failed; retrying {source.accession}")
                time.sleep(attempt)
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read and split FOF-CT traces

        The header is a `##columns=` comment; data rows have no separate header. The five
        fine-scale lung files insert `GeneName` between `Z` and `Chrom`, while the other
        24 files do not. Column names are therefore resolved by name, not position.

        Records are grouped by the composite identity `(Dataset ID, FOVid, CellID,
        Trace_ID)` and streamed one trace at a time. The checked sources are contiguous
        by trace and `Trace_ID` is unique within each source; the reader verifies both.
        Output names use accession plus trace ID, while all four identifying fields go
        into Arrow schema metadata. Each trace contains one chromosome, but `chr` is
        retained per bead as required by uchimata. No undetected loci are interpolated.
        """
    )
    return


@app.cell
def _():
    import csv
    import math

    REQUIRED_COLUMNS = (
        "Spot_ID", "Trace_ID", "X", "Y", "Z", "Chrom", "Chrom_Start",
        "Chrom_End", "CellID", "FOVid", "Dataset ID",
    )

    def read_traces(path):
        """Yield (composite identity, parsed rows, source metadata, has_gene)."""
        columns = None
        index = {}
        source_metadata = {}
        current_key = None
        current_rows = []
        seen_keys = set()
        trace_owners = {}

        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            for line_number, row in enumerate(csv.reader(stream, skipinitialspace=True), 1):
                if not row or not any(field.strip() for field in row):
                    continue
                first = row[0].strip()
                if first.startswith("#"):
                    if first.startswith("##columns="):
                        columns = [first.split("=", 1)[1].strip()] + [
                            field.strip() for field in row[1:]
                        ]
                        while columns and not columns[-1]:
                            columns.pop()
                        index = {name: position for position, name in enumerate(columns)}
                        missing = set(REQUIRED_COLUMNS) - set(index)
                        if missing:
                            raise ValueError(f"{path.name}: missing columns {sorted(missing)}")
                    elif first.startswith("##") and "=" in first:
                        key, value = first[2:].split("=", 1)
                        source_metadata[key.strip()] = value.strip()
                    elif first.startswith("#description:"):
                        source_metadata["description"] = first.split(":", 1)[1].strip()
                    continue

                if columns is None:
                    raise ValueError(f"{path.name}:{line_number}: data before ##columns")
                while row and not row[-1].strip():
                    row.pop()
                if len(row) != len(columns):
                    raise ValueError(
                        f"{path.name}:{line_number}: {len(row)} fields, "
                        f"expected {len(columns)}"
                    )

                values = {name: row[position].strip() for name, position in index.items()}
                key = (
                    values["Dataset ID"], values["FOVid"],
                    values["CellID"], values["Trace_ID"],
                )
                if not all(key):
                    raise ValueError(f"{path.name}:{line_number}: blank trace identity")
                if key != current_key:
                    if current_key is not None:
                        yield current_key, current_rows, source_metadata, "GeneName" in index
                    if key in seen_keys:
                        raise ValueError(f"{path.name}: non-contiguous trace {key}")
                    previous_owner = trace_owners.get(key[3])
                    if previous_owner is not None and previous_owner != key[:3]:
                        raise ValueError(f"{path.name}: Trace_ID {key[3]} is reused")
                    seen_keys.add(key)
                    trace_owners[key[3]] = key[:3]
                    current_key = key
                    current_rows = []

                xyz = tuple(float(values[axis]) for axis in ("X", "Y", "Z"))
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"{path.name}:{line_number}: non-finite coordinate")
                chrom_start = int(values["Chrom_Start"])
                chrom_end = int(values["Chrom_End"])
                if chrom_start < 0 or chrom_end < chrom_start:
                    raise ValueError(f"{path.name}:{line_number}: invalid genomic interval")
                current_rows.append(
                    (
                        *xyz,
                        values["Chrom"],
                        chrom_start,
                        chrom_end,
                        int(values["Spot_ID"]),
                        values.get("GeneName"),
                    )
                )

        if columns is None:
            raise ValueError(f"{path.name}: no ##columns declaration")
        if source_metadata.get("XYZ_unit") != "micron":
            raise ValueError(f"{path.name}: expected micron coordinates")
        if source_metadata.get("genome_assembly") != "mm10":
            raise ValueError(f"{path.name}: expected mm10 genomic coordinates")
        if current_key is not None:
            yield current_key, current_rows, source_metadata, "GeneName" in index

    return REQUIRED_COLUMNS, read_traces


@app.cell
def _(OUT_DIR, source_url):
    import re

    import numpy as np
    import pyarrow as pa

    def write_trace(source, key, rows, source_metadata, has_gene):
        dataset_id, fov_id, cell_id, trace_id = key
        trace_token = (
            f"{int(trace_id):06d}" if trace_id.isdecimal()
            else re.sub(r"[^A-Za-z0-9._-]+", "_", trace_id)
        )
        destination = OUT_DIR / f"{source.accession}__trace-{trace_token}.arrow"

        xyz = np.asarray([row[:3] for row in rows], dtype=np.float64)
        arrays = [
            pa.array(xyz[:, axis], type=pa.float64()) for axis in range(3)
        ] + [
            pa.array([row[3] for row in rows], type=pa.string()),
            pa.array([row[4] for row in rows], type=pa.int64()),
            pa.array([row[5] for row in rows], type=pa.int64()),
            pa.array([row[6] for row in rows], type=pa.int64()),
        ]
        fields = [
            pa.field("x", pa.float64(), nullable=False),
            pa.field("y", pa.float64(), nullable=False),
            pa.field("z", pa.float64(), nullable=False),
            pa.field("chr", pa.string(), nullable=False),
            pa.field("coord", pa.int64(), nullable=False),
            pa.field("chrom_end", pa.int64(), nullable=False),
            pa.field("spot_id", pa.int64(), nullable=False),
        ]
        if has_gene:
            arrays.append(pa.array([row[7] or None for row in rows], type=pa.string()))
            fields.append(pa.field("gene_name", pa.string()))

        text_metadata = {
            "paper_doi": "10.1038/s41588-025-02297-w",
            "source_4dn_accession": source.accession,
            "source_original_filename": source.original_filename,
            "source_open_data_url": source_url(source),
            "source_md5": source.md5,
            "source_description": source_metadata.get("description", ""),
            "genome_assembly": "mm10/GRCm38",
            "coordinate_units": "micron; values copied unchanged",
            "coord": "FOF-CT Chrom_Start, in bp; chrom_end is Chrom_End",
            "structure_definition": "one Trace_ID within Dataset ID, FOVid and CellID",
            "Dataset_ID": dataset_id,
            "FOVid": fov_id,
            "CellID": cell_id,
            "Trace_ID": trace_id,
            "missing_loci": "undetected spots are absent; no imputation",
        }
        schema = pa.schema(
            fields,
            metadata={key.encode(): value.encode() for key, value in text_metadata.items()},
        )
        table = pa.Table.from_arrays(arrays, schema=schema)
        temporary = destination.with_suffix(".arrow.part")
        try:
            with pa.ipc.new_file(temporary, schema=schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

        return {
            "path": destination,
            "rows": len(rows),
            "x_min": float(xyz[:, 0].min()), "x_max": float(xyz[:, 0].max()),
            "y_min": float(xyz[:, 1].min()), "y_max": float(xyz[:, 1].max()),
            "z_min": float(xyz[:, 2].min()), "z_max": float(xyz[:, 2].max()),
            "chromosomes": frozenset(table["chr"].to_pylist()),
        }, table

    return np, pa, write_trace


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and convert

        Sources are processed on demand, so a small `MAX_STRUCTURES` does not download
        the whole deposit. Each Arrow file starts with `x`, `y`, `z`, `chr`, and `coord`,
        followed by `chrom_end` and `spot_id`; fine-scale traces also have `gene_name`.
        A full run writes **1,182,597 small files** and can take substantial time and
        filesystem inodes. Existing outputs with the same names are atomically replaced.
        """
    )
    return


@app.cell
def _(
    MAX_STRUCTURES, SOURCES, download_file, mo, read_traces, write_trace,
):
    if MAX_STRUCTURES is not None and (
        type(MAX_STRUCTURES) is not int or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    def empty_summary(source="ALL"):
        return {
            "source": source,
            "structures": 0,
            "spots": 0,
            "min_rows": None,
            "max_rows": None,
            "chromosomes": set(),
            "x_range": None,
            "y_range": None,
            "z_range": None,
        }

    def update_summary(summary, record):
        summary["structures"] += 1
        summary["spots"] += record["rows"]
        summary["min_rows"] = (
            record["rows"] if summary["min_rows"] is None
            else min(summary["min_rows"], record["rows"])
        )
        summary["max_rows"] = (
            record["rows"] if summary["max_rows"] is None
            else max(summary["max_rows"], record["rows"])
        )
        summary["chromosomes"].update(record["chromosomes"])
        for axis in ("x", "y", "z"):
            low, high = record[f"{axis}_min"], record[f"{axis}_max"]
            if summary[f"{axis}_range"] is None:
                summary[f"{axis}_range"] = [low, high]
            else:
                summary[f"{axis}_range"][0] = min(summary[f"{axis}_range"][0], low)
                summary[f"{axis}_range"][1] = max(summary[f"{axis}_range"][1], high)

    conversion_summary = []
    conversion_totals = empty_summary()
    sample_outputs = []
    stop = False
    for source in SOURCES:
        if MAX_STRUCTURES is not None and conversion_totals["structures"] >= MAX_STRUCTURES:
            break
        source_path, download_status = download_file(source)
        summary = empty_summary(source.accession)
        summary["download"] = download_status
        summary["original_filename"] = source.original_filename
        samples_for_source = 0

        for key, rows, source_metadata, has_gene in read_traces(source_path):
            if MAX_STRUCTURES is not None and conversion_totals["structures"] >= MAX_STRUCTURES:
                stop = True
                break
            _record, _table = write_trace(source, key, rows, source_metadata, has_gene)
            update_summary(summary, _record)
            update_summary(conversion_totals, _record)
            if samples_for_source < 3:
                sample_outputs.append(
                    {
                        "path": _record["path"],
                        "rows": _record["rows"],
                        "source": source.accession,
                        "trace_id": key[3],
                        "first_rows": _table.slice(0, 3).to_pylist(),
                    }
                )
                samples_for_source += 1

        if summary["structures"]:
            summary["chromosomes"] = ", ".join(sorted(summary["chromosomes"]))
            conversion_summary.append(summary)
            print(
                f"{source.accession}: wrote {summary['structures']:,} traces "
                f"with {summary['spots']:,} spots"
            )
        if stop:
            break

    conversion_totals["chromosomes"] = ", ".join(sorted(conversion_totals["chromosomes"]))
    print(
        f"Total: {conversion_totals['structures']:,} Arrow files, "
        f"{conversion_totals['spots']:,} spots; MAX_STRUCTURES={MAX_STRUCTURES!r}"
    )
    return conversion_summary, conversion_totals, sample_outputs


@app.cell
def _(MAX_STRUCTURES, conversion_summary, conversion_totals, mo):
    mo.vstack(
        [
            mo.md(
                f"""
                Converted **{conversion_totals['structures']:,} structures** containing
                **{conversion_totals['spots']:,} spots** (`MAX_STRUCTURES={MAX_STRUCTURES!r}`).
                Ranges below cover only structures written in this run, not necessarily
                every trace in a partially used source CSV.
                """
            ),
            mo.ui.table([conversion_totals] + conversion_summary),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Check readable Arrow IPC and preview beads

        Read several results back with `pyarrow.ipc.open_file`, verify required names,
        types, row counts, finite coordinates, and trace metadata, and show their first
        three rows. Immediate write-time checks cover every converted coordinate; this
        final read-back is sampled to avoid doubling a million-file full run's I/O.
        """
    )
    return


@app.cell
def _(np, pa, sample_outputs):
    validation_samples = []
    preview_rows = []
    for _record in sample_outputs:
        path = _record["path"]
        with pa.ipc.open_file(path) as reader:
            _table = reader.read_all()
        expected_names = ["x", "y", "z", "chr", "coord"]
        if _table.column_names[:5] != expected_names:
            raise ValueError(f"{path.name}: required columns are not first/in order")
        for name in ("x", "y", "z"):
            if _table.schema.field(name).type != pa.float64():
                raise TypeError(f"{path.name}: {name} is not float64")
        if _table.schema.field("chr").type != pa.string():
            raise TypeError(f"{path.name}: chr is not string")
        if _table.schema.field("coord").type != pa.int64():
            raise TypeError(f"{path.name}: coord is not int64")
        if _table.num_rows != _record["rows"]:
            raise ValueError(f"{path.name}: row count changed after IPC round trip")
        metadata = _table.schema.metadata
        if metadata[b"source_4dn_accession"].decode() != _record["source"]:
            raise ValueError(f"{path.name}: source metadata mismatch")
        if metadata[b"Trace_ID"].decode() != _record["trace_id"]:
            raise ValueError(f"{path.name}: trace metadata mismatch")

        ranges = {}
        for name in ("x", "y", "z"):
            values = _table[name].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {name}")
            ranges[name] = (float(values.min()), float(values.max()))
        if _table.slice(0, 3).to_pylist() != _record["first_rows"]:
            raise ValueError(f"{path.name}: values changed after IPC round trip")
        validation_samples.append(
            {
                "file": path.name,
                "rows": _table.num_rows,
                "columns": ", ".join(_table.column_names),
                **{f"{name}_range": value for name, value in ranges.items()},
            }
        )
        preview_rows.extend(
            {"file": path.name, **row} for row in _table.slice(0, 3).to_pylist()
        )

    print(f"Read back and validated {len(validation_samples)} sample Arrow files")
    for row in preview_rows[:6]:
        print(row)
    return preview_rows, validation_samples


@app.cell
def _(conversion_totals, mo, preview_rows, validation_samples):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation_samples)}** sample files; "
                f"**{conversion_totals['structures']:,}** files were written in this run."
            ),
            mo.ui.table(validation_samples),
            mo.md("### First rows from the sampled structures"),
            mo.ui.table(preview_rows),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
