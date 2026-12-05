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

        Convert the `.3dg.gz` structures in GEO
        [GSE280482](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE280482),
        the SDS-procedure subseries accompanying **“Single-cell Micro-C profiles 3D genome
        structures at high resolution and characterizes multi-enhancer hubs”**
        ([DOI: 10.1038/s41588-025-02247-6](https://doi.org/10.1038/s41588-025-02247-6)).

        Each input is one haplotype-resolved, diploid, whole-genome GM12878 cell model.
        The deposit contains original models and `dip-c clean3`-filtered models at 5, 10,
        and 20 kb resolution. Each selected input becomes one Arrow IPC file in `out/`,
        readable by uchimata. Coordinates are copied exactly as published.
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

    # None converts all 1,002 files. Set a small integer to try the first N models;
    # selection starts with 20 kb original/clean pairs, then proceeds to finer resolutions.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download only the selected structures

        GEO's `filelist.txt` is a small catalog with exact source filenames and compressed
        byte sizes. The notebook constructs the corresponding per-sample HTTPS URLs. It
        deliberately does **not** download `GSE280482_RAW.tar` (about 31 GiB, including
        contacts and other data). All 1,002 structure files total 10.23 GB (9.53 GiB);
        individual files are only 3.95–19.15 MB.

        Complete cached files are reused, downloads are atomic, and an unexpected cached
        or downloaded size raises an error rather than converting a truncated file.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    CATALOG_URL = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE280nnn/"
        "GSE280482/suppl/filelist.txt"
    )
    CATALOG_SIZE = 96_737
    MAX_SINGLE_DOWNLOAD = 5 * 1024**3

    def download_file(url, destination, expected_size):
        """Download a file atomically, retrying transient failures up to three times."""
        if expected_size > MAX_SINGLE_DOWNLOAD:
            raise ValueError(f"Refusing to download a file larger than 5 GiB: {destination}")
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and run this cell again."
                )
            return "cached"

        temporary = destination.with_name(destination.name + ".part")
        for attempt in range(1, 4):
            try:
                request = Request(
                    url, headers={"User-Agent": "wu-2025-arrow-converter/1.0"}
                )
                with urlopen(request, timeout=120) as response, temporary.open("wb") as out:
                    shutil.copyfileobj(response, out, length=1024 * 1024)
                actual_size = temporary.stat().st_size
                if actual_size != expected_size:
                    raise ValueError(
                        f"Downloaded {destination.name} has {actual_size:,} bytes; "
                        f"expected {expected_size:,}."
                    )
                os.replace(temporary, destination)
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
        raise AssertionError("unreachable")

    return CATALOG_SIZE, CATALOG_URL, download_file


@app.cell
def _(CATALOG_SIZE, CATALOG_URL, DATA_DIR, download_file):
    catalog_path = DATA_DIR / "filelist.txt"
    catalog_download_status = download_file(CATALOG_URL, catalog_path, CATALOG_SIZE)
    print(f"GEO catalog: {catalog_download_status} ({catalog_path})")
    return catalog_download_status, catalog_path


@app.cell
def _():
    import re

    STRUCTURE_PATTERN = re.compile(
        r"(?P<gsm>GSM\d+)_(?P<sample>.+)_(?P<resolution>5|10|20)kb_"
        r"(?P<replicate>\d+)(?P<clean>\.clean)?\.3dg\.gz"
    )

    def load_structure_catalog(path):
        records = []
        with path.open(encoding="utf-8") as source:
            for line in source:
                # The header starts with '#'; data rows have five tab-delimited fields.
                fields = line.removeprefix("#").rstrip("\n").split("\t")
                if len(fields) != 5 or fields[0] != "File":
                    continue
                name = fields[1]
                if not name.endswith(".3dg.gz"):
                    continue
                match = STRUCTURE_PATTERN.fullmatch(name)
                if match is None:
                    raise ValueError(f"Unexpected structure filename: {name}")
                gsm = match.group("gsm")
                records.append(
                    {
                        "name": name,
                        "size": int(fields[3]),
                        "gsm": gsm,
                        "sample": match.group("sample"),
                        "resolution_bp": int(match.group("resolution")) * 1000,
                        "replicate": int(match.group("replicate")),
                        "clean": match.group("clean") is not None,
                        "url": (
                            "https://ftp.ncbi.nlm.nih.gov/geo/samples/"
                            f"{gsm[:-3]}nnn/{gsm}/suppl/{name}"
                        ),
                    }
                )
        if not records:
            raise ValueError("No .3dg.gz structures found in the GEO catalog")
        names = [record["name"] for record in records]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate source filenames in the GEO catalog")
        # Coarse models first makes a small MAX_STRUCTURES run quick and exercises both
        # header/label conventions. Within a replicate, original precedes clean.
        records.sort(
            key=lambda r: (
                r["gsm"],
                -r["resolution_bp"],
                r["replicate"],
                r["clean"],
                r["name"],
            )
        )
        return records

    return (load_structure_catalog,)


@app.cell
def _(MAX_STRUCTURES, catalog_path, load_structure_catalog, mo):
    from collections import Counter

    catalog = load_structure_catalog(catalog_path)
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected = catalog if MAX_STRUCTURES is None else catalog[:MAX_STRUCTURES]
    resolution_counts = Counter(record["resolution_bp"] for record in catalog)
    clean_count = sum(record["clean"] for record in catalog)
    catalog_summary = [
        {"property": "structures", "value": len(catalog)},
        {"property": "single-cell samples", "value": len({r["gsm"] for r in catalog})},
        {"property": "original models", "value": len(catalog) - clean_count},
        {"property": "clean models", "value": clean_count},
        {
            "property": "models by resolution",
            "value": ", ".join(
                f"{bp // 1000} kb: {resolution_counts[bp]}"
                for bp in sorted(resolution_counts, reverse=True)
            ),
        },
        {
            "property": "compressed structures total",
            "value": f"{sum(r['size'] for r in catalog) / 1e9:.2f} GB",
        },
    ]
    mo.vstack(
        [
            mo.md(
                f"Selected **{len(selected):,}** of **{len(catalog):,}** structures "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`), requiring at most "
                f"**{sum(r['size'] for r in selected) / 1e9:.3f} GB** of new source data."
            ),
            mo.ui.table(catalog_summary),
        ]
    )
    return catalog, selected


@app.cell
def _(DATA_DIR, download_file, mo, selected):
    downloads = []
    for _index, _record in enumerate(selected, start=1):
        destination = DATA_DIR / _record["name"]
        status = download_file(_record["url"], destination, _record["size"])
        downloads.append({"file": _record["name"], "bytes": _record["size"], "status": status})
        print(
            f"[{_index}/{len(selected)}] {status}: {_record['name']} "
            f"({_record['size'] / 1e6:.1f} MB)"
        )
    if downloads:
        mo.ui.table(downloads)
    else:
        mo.md("No structures selected; only the GEO catalog was downloaded.")
    return (downloads,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse `.3dg` and write Arrow

        Non-comment rows are tab-delimited `chromosome/haplotype`, genomic bin start,
        `x`, `y`, `z`. The output columns are `x`, `y`, `z` (float64), `chr` (string),
        and `coord` (int64, bin start in bp). `chr` intentionally retains the complete
        haplotype label: original files use `chr1a`/`chr1b`, whereas clean files use
        `chr1(mat)`/`chr1(pat)`. Clean files may omit repetitive or abnormal bins.

        Original files include `#chromosome:` lengths and a `#unit:` value; clean files
        have no header. The notebook does not infer a physical unit or rescale either
        variant. Source unit, assembly (hg38), resolution, replicate, and provenance are
        stored in Arrow schema metadata. No bin end is invented.
        """
    )
    return


@app.cell
def _():
    import gzip

    import numpy as np
    import pyarrow as pa

    ROW_DTYPE = np.dtype(
        [
            ("chr", "U16"),
            ("coord", "i8"),
            ("x", "f8"),
            ("y", "f8"),
            ("z", "f8"),
        ]
    )

    def read_3dg(path):
        """Read both header variants, ignoring comment lines during table parsing."""
        headers = []
        first_data_line = None
        with gzip.open(path, "rt", encoding="utf-8", newline="") as source:
            for line in source:
                if line.startswith("#"):
                    headers.append(line.rstrip("\n"))
                elif line.strip():
                    first_data_line = line
                    break
        if first_data_line is None:
            raise ValueError(f"No coordinate rows in {path}")
        with gzip.open(path, "rt", encoding="utf-8", newline="") as source:
            rows = np.loadtxt(
                source,
                delimiter="\t",
                comments="#",
                dtype=ROW_DTYPE,
                ndmin=1,
            )
        source_unit = next(
            (
                line.removeprefix("#unit:").strip()
                for line in headers
                if line.startswith("#unit:")
            ),
            None,
        )
        return rows, headers, source_unit

    def convert_structure(record, data_dir, out_dir):
        source_path = data_dir / record["name"]
        rows, headers, source_unit = read_3dg(source_path)
        if rows.size == 0:
            raise ValueError(f"Empty structure: {source_path}")
        for axis in ("x", "y", "z"):
            if not np.isfinite(rows[axis]).all():
                raise ValueError(f"Non-finite {axis} coordinate in {source_path}")
        if (rows["coord"] < 0).any() or (rows["coord"] % record["resolution_bp"] != 0).any():
            raise ValueError(f"Invalid or off-grid genomic starts in {source_path}")

        structure_name = record["name"].removesuffix(".3dg.gz")
        metadata = {
            b"geo_series": b"GSE280482",
            b"paper_doi": b"10.1038/s41588-025-02247-6",
            b"genome_assembly": b"hg38",
            b"sample": record["sample"].encode(),
            b"geo_sample": record["gsm"].encode(),
            b"source_filename": record["name"].encode(),
            b"source_url": record["url"].encode(),
            b"resolution_bp": str(record["resolution_bp"]).encode(),
            b"model_replicate": str(record["replicate"]).encode(),
            b"processing": b"clean (dip-c clean3)" if record["clean"] else b"original",
            b"chr_semantics": (
                b"source chromosome and haplotype label; original uses a/b, clean uses (mat)/(pat)"
            ),
            b"coord_semantics": b"genomic bin start in bp (hg38)",
            b"coordinate_units": b"as published; not rescaled",
            b"source_header_count": str(len(headers)).encode(),
        }
        if source_unit is not None:
            metadata[b"source_unit"] = source_unit.encode()
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array(rows[axis], type=pa.float64())
                for axis in ("x", "y", "z")
            ]
            + [
                pa.array(rows["chr"].tolist(), type=pa.string()),
                pa.array(rows["coord"], type=pa.int64()),
            ],
            schema=schema,
        )

        destination = out_dir / f"{structure_name}.arrow"
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table, max_chunksize=262_144)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "structure": structure_name,
            "arrow_file": destination,
            "rows": table.num_rows,
            "resolution_bp": record["resolution_bp"],
            "clean": record["clean"],
            "haplotype_labels": len(set(rows["chr"])),
            "source_unit": source_unit or "not declared",
        }

    return convert_structure, np, pa, read_3dg


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, OUT_DIR, convert_structure, mo, selected):
    conversions = []
    for _index, _record in enumerate(selected, start=1):
        result = convert_structure(_record, DATA_DIR, OUT_DIR)
        conversions.append(result)
        print(
            f"[{_index}/{len(selected)}] wrote {result['arrow_file'].name}: "
            f"{result['rows']:,} beads"
        )
    mo.vstack(
        [
            mo.md(
                f"Converted **{len(conversions):,}** structures with "
                f"`MAX_STRUCTURES={MAX_STRUCTURES!r}`."
            ),
            mo.ui.table([{k: str(v) for k, v in row.items()} for row in conversions]),
        ]
    )
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate results

        Read each Arrow file back, check column names/types and row counts, require finite
        XYZ values and valid genomic starts, and report coordinate ranges. The final table
        shows the first five beads of the first selected structure as a quick spot-check.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    validation = []
    preview = []
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
    }
    for _record in conversions:
        path = _record["arrow_file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"Unexpected columns in {path}: {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")
        if table.num_rows != _record["rows"]:
            raise ValueError(f"{path.name}: row count changed after IPC round trip")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column}")
            ranges[column] = (float(values.min()), float(values.max()))
        coords = table["coord"].to_numpy(zero_copy_only=False)
        if (coords < 0).any() or (coords % _record["resolution_bp"] != 0).any():
            raise ValueError(f"{path.name}: invalid genomic starts")

        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "coord_range": (int(coords.min()), int(coords.max())),
                "chr_and_coord": True,
                "bytes": path.stat().st_size,
            }
        )
        if not preview:
            preview = [
                {"structure": path.stem, **row}
                for row in table.slice(0, 5).to_pylist()
            ]
    return preview, validation


@app.cell
def _(MAX_STRUCTURES, mo, preview, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation):,}** files and "
                f"**{sum(row['rows'] for row in validation):,}** beads. "
                f"The full run (`MAX_STRUCTURES=None`) writes all 1,002 published models; "
                f"the current setting is `{MAX_STRUCTURES!r}`."
            ),
            mo.ui.table(validation),
            mo.md("### First five beads of the first selected structure"),
            mo.ui.table(preview),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
