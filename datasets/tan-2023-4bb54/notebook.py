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
        # Tan et al. (2023): Dip-C mouse cerebellum structures to Arrow

        Convert the single-cell 3D genome models in
        [GEO GSE246785](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE246785)
        ([BioProject PRJNA933352](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA933352)),
        accompanying **“Lifelong restructuring of 3D genome architecture in cerebellar
        granule cells”** ([DOI 10.1126/science.adh3253](https://doi.org/10.1126/science.adh3253)).
        Each output is one hickit `.3dg` structure in Apache Arrow IPC format, readable
        by uchimata.

        By default this converts **all 1,871 models at 1 Mb resolution**: 935 female and
        936 male. The GEO series has no human `3d_model` archives. Other resolutions of
        the mouse models are available through the configuration below.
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

    # Global limit across all selected archives; None converts every model in them.
    MAX_STRUCTURES = None

    # The default is all models at the smallest-download resolution, in both sexes.
    # Add any other keys from ARCHIVE_SPECS to select higher-resolution/clean variants.
    SELECTED_ARCHIVES = ("female_1m", "male_1m")
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR, Path, SELECTED_ARCHIVES


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Source archives and download size

        These exact byte sizes were checked against the GEO HTTPS directory. Complete
        cached files are reused. The default two downloads total **159,708,597 bytes**
        (about 160 MB); their uncompressed `.3dg` text totals about 433 MB. All ten
        model archives together total 17.35 GB before conversion, so they are not all
        downloaded by default. Selecting high-resolution archives also produces much
        larger Arrow output; try a small `MAX_STRUCTURES` first.
        """
    )
    return


@app.cell
def _():
    GEO_SUPPLEMENT = (
        "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE246nnn/GSE246785/suppl"
    )

    def archive_spec(filename, expected_bytes, sex, resolution_bp):
        return {
            "url": f"{GEO_SUPPLEMENT}/{filename}",
            "expected_bytes": expected_bytes,
            "sex": sex,
            "resolution_bp": resolution_bp,
        }

    ARCHIVE_SPECS = {
        "female_1m": archive_spec(
            "GSE246785_mouse.3d_model_female.1m.tar.gz", 80_435_907, "female", 1_000_000
        ),
        "male_1m": archive_spec(
            "GSE246785_mouse.3d_model_male.1m.tar.gz", 79_272_690, "male", 1_000_000
        ),
        "female_200k": archive_spec(
            "GSE246785_mouse.3d_model_female.200k.tar.gz", 390_313_722, "female", 200_000
        ),
        "male_200k": archive_spec(
            "GSE246785_mouse.3d_model_male.200k.tar.gz", 384_692_827, "male", 200_000
        ),
        "female_50k": archive_spec(
            "GSE246785_mouse.3d_model_female.50k.tar.gz", 1_528_639_824, "female", 50_000
        ),
        "male_50k": archive_spec(
            "GSE246785_mouse.3d_model_male.50k.tar.gz", 1_506_434_276, "male", 50_000
        ),
        "female_20k": archive_spec(
            "GSE246785_mouse.3d_model_female.20k.tar.gz", 3_799_965_729, "female", 20_000
        ),
        "male_20k": archive_spec(
            "GSE246785_mouse.3d_model_male.20k.tar.gz", 3_744_565_615, "male", 20_000
        ),
        "female_clean_20k": archive_spec(
            "GSE246785_mouse.3d_model_female_clean.20k.tar.gz",
            3_090_303_859,
            "female",
            20_000,
        ),
        "male_clean_20k": archive_spec(
            "GSE246785_mouse.3d_model_male_clean.20k.tar.gz",
            2_749_028_622,
            "male",
            20_000,
        ),
    }
    return ARCHIVE_SPECS, GEO_SUPPLEMENT


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_bytes):
        """Download atomically, or reuse a cached file with the expected size."""
        if destination.exists():
            actual_bytes = destination.stat().st_size
            if actual_bytes != expected_bytes:
                raise ValueError(
                    f"Cached {destination} has {actual_bytes:,} bytes; expected "
                    f"{expected_bytes:,}. Delete the incomplete file and run again."
                )
            return "cached"

        temporary = destination.with_name(destination.name + ".part")
        request = Request(url, headers={"User-Agent": "tan-2023-arrow-converter/1.0"})
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            actual_bytes = temporary.stat().st_size
            if actual_bytes != expected_bytes:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_bytes:,} bytes; "
                    f"expected {expected_bytes:,}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(
    ARCHIVE_SPECS,
    DATA_DIR,
    MAX_STRUCTURES,
    SELECTED_ARCHIVES,
    download_file,
    mo,
):
    if not SELECTED_ARCHIVES:
        raise ValueError("SELECTED_ARCHIVES must contain at least one archive key")
    unknown = set(SELECTED_ARCHIVES) - set(ARCHIVE_SPECS)
    if unknown:
        raise ValueError(f"Unknown archive keys: {sorted(unknown)}")
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    downloads = []
    for _key in SELECTED_ARCHIVES:
        _spec = ARCHIVE_SPECS[_key]
        if _spec["expected_bytes"] > 5_000_000_000:
            raise ValueError(f"Refusing to download an archive over 5 GB: {_key}")
        _filename = _spec["url"].rsplit("/", 1)[-1]
        _status = download_file(
            _spec["url"], DATA_DIR / _filename, _spec["expected_bytes"]
        )
        print(f"{_status}: {_filename}")
        downloads.append(
            {
                "archive": _key,
                "file": _filename,
                "bytes": _spec["expected_bytes"],
                "status": _status,
            }
        )
    mo.ui.table(downloads)
    return (downloads,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Interpret and convert `.3dg`

        Each non-comment row is tab-delimited `chromosome, position, x, y, z`. XYZ values
        are copied unchanged as float64. `coord` is the genomic **bin start** in bp (int64);
        its bin width is the resolution in `resolution_bp` schema metadata. No artificial
        bin-end column is added. Chromosomes and chromosome lengths are mouse **mm10**.

        Hickit writes `a`/`b` suffixes for paternal/maternal homologs. The converter removes
        that suffix from `chr` and writes a separate `haplotype` column (`pat` or `mat`).
        Following the Dip-C project's hickit conversion script, unsuffixed male X and Y are
        maternal and paternal respectively. Source names and header chromosome lengths are
        retained in schema metadata.

        `#unit` is hickit's model distance unit. The Dip-C project provides a script that
        optionally divides XYZ by it to obtain one-unit particle radii, but this is not a
        stated physical unit. Therefore **no rescaling is applied**; the original `#unit`
        value is retained as `source_unit` metadata. Files are streamed directly from each
        tar archive, without extracting a second copy to disk.
        """
    )
    return


@app.cell
def _(Path):
    import io
    import json
    import math
    import re
    import tarfile

    import pyarrow as pa

    CHROMOSOME_RE = re.compile(r"^(chr(?:[0-9]+|X|Y|M|MT))([ab])?$")

    def split_chromosome(raw_chromosome, sex):
        match = CHROMOSOME_RE.fullmatch(raw_chromosome)
        if match is None:
            raise ValueError(f"Unrecognized hickit chromosome name: {raw_chromosome!r}")
        chromosome, suffix = match.groups()
        haplotype = {"a": "pat", "b": "mat"}.get(suffix)
        if haplotype is None and sex == "male" and chromosome == "chrX":
            haplotype = "mat"
        elif haplotype is None and sex == "male" and chromosome == "chrY":
            haplotype = "pat"
        if haplotype is None:
            haplotype = "unspecified"
        return chromosome, haplotype

    def read_3dg(stream, member_name, sex, resolution_bp):
        xs, ys, zs, chromosomes, coordinates, haplotypes = [], [], [], [], [], []
        chromosome_lengths = {}
        source_unit = None

        with io.TextIOWrapper(stream, encoding="ascii") as lines:
            for line_number, line in enumerate(lines, start=1):
                if not line.strip():
                    continue
                if line.startswith("#"):
                    if chromosomes:
                        raise ValueError(f"Header after data in {member_name}:{line_number}")
                    if line.startswith("#chromosome:"):
                        fields = line.partition(":")[2].split()
                        if len(fields) != 2:
                            raise ValueError(f"Bad chromosome header in {member_name}")
                        raw_chromosome, length_text = fields
                        split_chromosome(raw_chromosome, sex)  # validate the name
                        chromosome_lengths[raw_chromosome] = int(length_text)
                    elif line.startswith("#unit:"):
                        source_unit = line.partition(":")[2].strip()
                        if not math.isfinite(float(source_unit)) or float(source_unit) <= 0:
                            raise ValueError(f"Bad #unit in {member_name}: {source_unit!r}")
                    continue

                fields = line.rstrip("\r\n").split("\t")
                if len(fields) != 5:
                    raise ValueError(
                        f"Expected five tab-delimited fields in {member_name}:{line_number}; "
                        f"found {len(fields)}"
                    )
                raw_chromosome, coordinate_text, x_text, y_text, z_text = fields
                if raw_chromosome not in chromosome_lengths:
                    raise ValueError(f"Missing chromosome header for {raw_chromosome}")
                chromosome, haplotype = split_chromosome(raw_chromosome, sex)
                coordinate = int(coordinate_text)
                xyz = (float(x_text), float(y_text), float(z_text))
                if coordinate < 0 or coordinate >= chromosome_lengths[raw_chromosome]:
                    raise ValueError(f"Out-of-range coordinate in {member_name}:{line_number}")
                if coordinate % resolution_bp:
                    raise ValueError(
                        f"Coordinate {coordinate} is not aligned to {resolution_bp} bp "
                        f"in {member_name}:{line_number}"
                    )
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"Non-finite XYZ in {member_name}:{line_number}")

                chromosomes.append(chromosome)
                haplotypes.append(haplotype)
                coordinates.append(coordinate)
                xs.append(xyz[0])
                ys.append(xyz[1])
                zs.append(xyz[2])

        if not chromosomes:
            raise ValueError(f"No coordinates in {member_name}")
        if not chromosome_lengths or source_unit is None:
            raise ValueError(f"Missing #chromosome or #unit header in {member_name}")

        metadata = {
            b"paper_doi": b"10.1126/science.adh3253",
            b"bioproject": b"PRJNA933352",
            b"geo_series": b"GSE246785",
            b"genome_assembly": b"mm10",
            b"sex": sex.encode(),
            b"resolution_bp": str(resolution_bp).encode(),
            b"coordinate_semantics": b"genomic bin start; bin width is resolution_bp",
            b"coordinate_units": b"as published in hickit .3dg; not rescaled",
            b"source_unit": source_unit.encode(),
            b"source_chromosome_lengths_json": json.dumps(
                chromosome_lengths, sort_keys=True, separators=(",", ":")
            ).encode(),
            b"haplotype_labels": b"a=pat, b=mat; unsuffixed male X=mat and Y=pat",
        }
        return xs, ys, zs, chromosomes, coordinates, haplotypes, metadata

    def write_structure(archive_path, member, extracted, spec, out_dir):
        values = read_3dg(
            extracted, member.name, spec["sex"], spec["resolution_bp"]
        )
        *columns, metadata = values
        metadata[b"source_archive"] = archive_path.name.encode()
        metadata[b"source_member"] = member.name.encode()
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("haplotype", pa.string(), nullable=False),
            ],
            metadata=metadata,
        )
        arrays = [
            pa.array(columns[0], type=pa.float64()),
            pa.array(columns[1], type=pa.float64()),
            pa.array(columns[2], type=pa.float64()),
            pa.array(columns[3], type=pa.string()),
            pa.array(columns[4], type=pa.int64()),
            pa.array(columns[5], type=pa.string()),
        ]
        table = pa.Table.from_arrays(arrays, schema=schema)

        structure_name = Path(member.name).stem
        destination = out_dir / f"{structure_name}.arrow"
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "structure": structure_name,
            "arrow_file": destination,
            "rows": table.num_rows,
            "source_archive": archive_path.name,
            "source_member": member.name,
            "sex": spec["sex"],
            "resolution_bp": spec["resolution_bp"],
            "source_unit": float(metadata[b"source_unit"]),
        }

    def convert_archive(archive_path, spec, out_dir, max_to_convert, used_names):
        records = []
        discovered = 0
        with tarfile.open(archive_path, mode="r:gz") as archive:
            for member in archive:
                if not member.isfile() or not member.name.endswith(".3dg"):
                    continue
                discovered += 1
                if max_to_convert is not None and len(records) >= max_to_convert:
                    continue
                structure_name = Path(member.name).stem
                if structure_name in used_names:
                    raise ValueError(f"Duplicate output structure name: {structure_name}")
                extracted = archive.extractfile(member)
                if extracted is None:
                    raise ValueError(f"Cannot read {member.name} from {archive_path}")
                with extracted:
                    records.append(
                        write_structure(archive_path, member, extracted, spec, out_dir)
                    )
                used_names.add(structure_name)
        return records, discovered

    return CHROMOSOME_RE, convert_archive, pa, read_3dg, split_chromosome


@app.cell
def _(
    ARCHIVE_SPECS,
    DATA_DIR,
    MAX_STRUCTURES,
    OUT_DIR,
    SELECTED_ARCHIVES,
    convert_archive,
    mo,
):
    conversions = []
    archive_runs = []
    used_names = set()

    for _key in SELECTED_ARCHIVES:
        _spec = ARCHIVE_SPECS[_key]
        _filename = _spec["url"].rsplit("/", 1)[-1]
        _remaining = (
            None if MAX_STRUCTURES is None else MAX_STRUCTURES - len(conversions)
        )
        _records, _discovered = convert_archive(
            DATA_DIR / _filename, _spec, OUT_DIR, _remaining, used_names
        )
        conversions.extend(_records)
        archive_runs.append(
            {
                "archive": _key,
                "discovered": _discovered,
                "converted": len(_records),
                "rows": sum(record["rows"] for record in _records),
            }
        )
        print(
            f"{_key}: converted {len(_records):,} of {_discovered:,} structures "
            f"({sum(record['rows'] for record in _records):,} rows)"
        )

    mo.vstack(
        [
            mo.md(
                f"Discovered **{sum(run['discovered'] for run in archive_runs):,}** structures; "
                f"converted **{len(conversions):,}** "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
            ),
            mo.ui.table(archive_runs),
            mo.ui.table(
                [
                    {_key: str(_value) for _key, _value in record.items()}
                    for record in conversions[:25]
                ]
            ),
        ]
    )
    return archive_runs, conversions


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate every Arrow file

        Read each output back with Arrow IPC, check required columns and types, compare row
        counts, reject nulls or non-finite coordinates, and calculate coordinate ranges.
        These are ranges in the published hickit coordinate system, not physical distances.
        """
    )
    return


@app.cell
def _(conversions, pa):
    import numpy as np

    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
        "haplotype": pa.string(),
    }
    validation = []
    for record in conversions:
        path = record["arrow_file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")
            if table[column].null_count:
                raise ValueError(f"{path.name}: null values in {column}")
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count differs from source conversion")
        if table.schema.metadata[b"source_member"].decode() != record["source_member"]:
            raise ValueError(f"{path.name}: source metadata mismatch")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} coordinates")
            ranges[column] = (float(values.min()), float(values.max()))
        coordinates = table["coord"].to_numpy(zero_copy_only=False)
        if (coordinates < 0).any() or (coordinates % record["resolution_bp"] != 0).any():
            raise ValueError(f"{path.name}: invalid genomic bin starts")

        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "bytes": path.stat().st_size,
                "x_min": ranges["x"][0],
                "x_max": ranges["x"][1],
                "y_min": ranges["y"][0],
                "y_max": ranges["y"][1],
                "z_min": ranges["z"][0],
                "z_max": ranges["z"][1],
            }
        )
    return np, validation


@app.cell
def _(OUT_DIR, archive_runs, conversions, mo, np, validation):
    axis_ranges = {
        axis: (
            min(row[f"{axis}_min"] for row in validation),
            max(row[f"{axis}_max"] for row in validation),
        )
        for axis in ("x", "y", "z")
    }
    row_counts = np.array([row["rows"] for row in validation])
    run_summary = {
        "structures_converted": len(validation),
        "structures_discovered_in_selected_archives": sum(
            run["discovered"] for run in archive_runs
        ),
        "total_beads": int(row_counts.sum()),
        "rows_per_structure_min": int(row_counts.min()),
        "rows_per_structure_median": float(np.median(row_counts)),
        "rows_per_structure_max": int(row_counts.max()),
        "x_range": axis_ranges["x"],
        "y_range": axis_ranges["y"],
        "z_range": axis_ranges["z"],
        "arrow_bytes": sum(row["bytes"] for row in validation),
        "arrow_files_currently_in_out": len(list(OUT_DIR.glob("*.arrow"))),
    }
    print(run_summary)
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation):,} Arrow files** containing "
                f"**{run_summary['total_beads']:,} beads**. `chr`, `coord`, and "
                f"`haplotype` are filled for every row."
            ),
            mo.ui.table([run_summary]),
            mo.md("First 25 converted structures:"),
            mo.ui.table(validation[:25]),
        ]
    )
    return axis_ranges, row_counts, run_summary


if __name__ == "__main__":
    app.run()
