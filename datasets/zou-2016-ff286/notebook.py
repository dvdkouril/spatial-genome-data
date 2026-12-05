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
    mo.md(r"""
    # Zou et al. (2016): predicted chromatin structures to Arrow

    This notebook converts all **26 predicted 3D chromatin structures** in
    [Zenodo record 45513](https://doi.org/10.5281/zenodo.45513), which accompanies
    **“HSA: integrating multi-track Hi-C data for genome-scale reconstruction of
    3D chromatin structure”** ([paper DOI](https://doi.org/10.1186/s13059-016-0896-1)).

    The structures are Hi-C-derived models used for FISH validation, not microscopy
    snapshots. Coordinates are copied exactly as published, without scaling or alignment.
    Each model becomes one Apache Arrow IPC file suitable for uchimata.
    """)


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # Set this to a small non-negative integer for a trial run; None converts all 26.
    MAX_STRUCTURES = None

    ARCHIVE_URL = "https://zenodo.org/api/records/45513/files/FISH.zip/content"
    ARCHIVE_PATH = DATA_DIR / "FISH.zip"
    ARCHIVE_SIZE = 9_467_724
    ARCHIVE_MD5 = "b41e6db77c7a1d158b6e968c4fde208a"
    return (
        ARCHIVE_MD5,
        ARCHIVE_PATH,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _(ARCHIVE_SIZE, mo):
    mo.md(
        f"""
        ## Download and verify the source archive

        `FISH.zip` is {ARCHIVE_SIZE:,} bytes (about 9.0 MiB). It is downloaded into
        `data/` next to this notebook. A cached file with the expected Zenodo MD5 is
        reused. Files are read directly from the ZIP, so extraction is unnecessary.
        """
    )


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def md5sum(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def download_archive(url, destination, expected_size, expected_md5):
        if destination.exists():
            actual_md5 = md5sum(destination)
            if actual_md5 != expected_md5:
                raise ValueError(
                    f"Cached {destination} has MD5 {actual_md5}, expected {expected_md5}. "
                    "Delete the cached file and run this cell again."
                )
            return "cached"

        temporary = destination.with_suffix(".zip.part")
        request = Request(url, headers={"User-Agent": "zou-2016-arrow-converter/1.0"})
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            if temporary.stat().st_size != expected_size:
                raise ValueError(
                    f"Downloaded {temporary.stat().st_size:,} bytes; "
                    f"expected {expected_size:,}."
                )
            actual_md5 = md5sum(temporary)
            if actual_md5 != expected_md5:
                raise ValueError(
                    f"Downloaded MD5 {actual_md5}; expected {expected_md5}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_archive,)


@app.cell
def _(ARCHIVE_MD5, ARCHIVE_PATH, ARCHIVE_SIZE, ARCHIVE_URL, download_archive):
    download_status = download_archive(
        ARCHIVE_URL, ARCHIVE_PATH, ARCHIVE_SIZE, ARCHIVE_MD5
    )
    print(f"{ARCHIVE_PATH.name}: {download_status}; MD5 verified")
    download_status


@app.cell
def _(mo):
    mo.md(r"""
    ## Inventory and genomic-position mapping

    The archive contains 12 HSA, 8 BACH, and 6 ShRec3D models. The inventory below
    records each coordinate file and the source of its genomic bins:

    * **HSA:** five columns: `start`, `end`, `x`, `y`, `z`.
    * **BACH:** three columns: `x`, `y`, `z`. Its raw-input covariate table supplies
      `chromosome`, `start`, and `end` in the same row order.
    * **ShRec3D:** three whitespace-separated coordinate columns (despite `.xyz`,
      there is no XYZ header). The first two columns of its normalized contact map
      supply `start` and `end` in the same row order.

    This distinction matters: available loci differ by restriction enzyme and by
    normalization. For example, GM06990 HindIII chr22 has 170 raw/covariate bins but
    171 normalized-map bins. Coordinates are therefore **not** borrowed across methods.
    `coord` is each bin's start in bp; filtered bins and gaps are retained as published.
    """)


@app.cell
def _():
    def spec(cell, method, track, chromosome, member, position_source, bins=None):
        return {
            "cell": cell,
            "method": method,
            "track": track,
            "chromosome": chromosome,
            "resolution": 200_000 if cell == "GM06990" else 40_000,
            "member": f"FISH/structures/{member}",
            "position_source": position_source,
            "bins": None if bins is None else f"FISH/contact maps and covariates/{bins}",
        }

    STRUCTURES = [
        # GM06990: human lymphoblastoid cells, chromosomes 14 and 22, 200-kb bins.
        spec("GM06990", "HSA", "HindIII", "chr14", "GM06990/HSA/HindIII/gmh200kchr14.txt", "embedded"),
        spec("GM06990", "HSA", "HindIII", "chr22", "GM06990/HSA/HindIII/gmh200kchr22.txt", "embedded"),
        spec("GM06990", "HSA", "NcoI", "chr14", "GM06990/HSA/NcoI/gmn200kchr14.txt", "embedded"),
        spec("GM06990", "HSA", "NcoI", "chr22", "GM06990/HSA/NcoI/gmn200kchr22.txt", "embedded"),
        spec("GM06990", "HSA", "multi-track", "chr14", "GM06990/HSA/multi-track/gm200kchr14.txt", "embedded"),
        spec("GM06990", "HSA", "multi-track", "chr22", "GM06990/HSA/multi-track/gm200kchr22.txt", "embedded"),
        spec("GM06990", "BACH", "HindIII", "chr14", "GM06990/BACH/HindIII/gmh200kchr14mode_p.txt", "covariates", "GM06990/HindIII/covh200kchr14.txt"),
        spec("GM06990", "BACH", "HindIII", "chr22", "GM06990/BACH/HindIII/gmh200kchr22mode_p.txt", "covariates", "GM06990/HindIII/covh200kchr22.txt"),
        spec("GM06990", "BACH", "NcoI", "chr14", "GM06990/BACH/NcoI/gmn200kchr14mode_p.txt", "covariates", "GM06990/NcoI/covn200kchr14.txt"),
        spec("GM06990", "BACH", "NcoI", "chr22", "GM06990/BACH/NcoI/gmn200kchr22mode_p.txt", "covariates", "GM06990/NcoI/covn200kchr22.txt"),
        spec("GM06990", "ShRec3D", "HindIII", "chr14", "GM06990/SHREC3D/HindIII/gmnh200kchr14.xyz", "normalized", "GM06990/HindIII/gmnh200kchr14.txt"),
        spec("GM06990", "ShRec3D", "HindIII", "chr22", "GM06990/SHREC3D/HindIII/gmnh200kchr22.xyz", "normalized", "GM06990/HindIII/gmnh200kchr22.txt"),
        spec("GM06990", "ShRec3D", "NcoI", "chr14", "GM06990/SHREC3D/NcoI/gmnn200kchr14.xyz", "normalized", "GM06990/NcoI/gmnn200kchr14.txt"),
        spec("GM06990", "ShRec3D", "NcoI", "chr22", "GM06990/SHREC3D/NcoI/gmnn200kchr22.xyz", "normalized", "GM06990/NcoI/gmnn200kchr22.txt"),
        # MESC: mouse embryonic stem cells, chromosomes 2 and 11, 40-kb bins.
        spec("MESC", "HSA", "HindIII", "chr11", "MESC/HSA/HindIII/fh11.txt", "embedded"),
        spec("MESC", "HSA", "HindIII", "chr2", "MESC/HSA/HindIII/fh2.txt", "embedded"),
        spec("MESC", "HSA", "NcoI", "chr11", "MESC/HSA/NcoI/fn11.txt", "embedded"),
        spec("MESC", "HSA", "NcoI", "chr2", "MESC/HSA/NcoI/fn2.txt", "embedded"),
        spec("MESC", "HSA", "multi-track", "chr11", "MESC/HSA/multi-track/f11.txt", "embedded"),
        spec("MESC", "HSA", "multi-track", "chr2", "MESC/HSA/multi-track/f2.txt", "embedded"),
        spec("MESC", "BACH", "HindIII", "chr11", "MESC/BACH/HindIII/fh11mode_p.txt", "covariates", "MESC/HindIII/covfh11.txt"),
        spec("MESC", "BACH", "HindIII", "chr2", "MESC/BACH/HindIII/fh2mode_p.txt", "covariates", "MESC/HindIII/covfh2.txt"),
        spec("MESC", "BACH", "NcoI", "chr11", "MESC/BACH/NcoI/fn11mode_p.txt", "covariates", "MESC/NcoI/covfn11.txt"),
        spec("MESC", "BACH", "NcoI", "chr2", "MESC/BACH/NcoI/fn2mode_p.txt", "covariates", "MESC/NcoI/covfn2.txt"),
        spec("MESC", "ShRec3D", "HindIII", "chr11", "MESC/ShRec3D/HindIII/fhn11.xyz", "normalized", "MESC/HindIII/fhn11.txt"),
        spec("MESC", "ShRec3D", "HindIII", "chr2", "MESC/ShRec3D/HindIII/fhn2.xyz", "normalized", "MESC/HindIII/fhn2.txt"),
    ]

    if len(STRUCTURES) != 26:
        raise ValueError(f"Expected 26 structures, found {len(STRUCTURES)}")
    return (STRUCTURES,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Convert to Arrow IPC

    Every output has `x`, `y`, `z` (`float64`), `chr` (`string`), and `coord`
    (`int64`). Output names include cell type, reconstruction method, Hi-C track,
    chromosome, and resolution. Schema metadata records provenance. The BACH
    `mode_loglike.txt` and `mode_nui.txt` files are likelihood/covariate outputs, not
    coordinates, and are intentionally excluded.
    """)


@app.cell
def _():
    import io
    import zipfile

    import numpy as np
    import pyarrow as pa

    def read_member(archive, member, usecols=None):
        try:
            contents = archive.read(member)
        except KeyError as error:
            raise FileNotFoundError(f"ZIP member not found: {member}") from error
        values = np.loadtxt(io.BytesIO(contents), usecols=usecols, ndmin=2)
        if values.size == 0 or not np.isfinite(values).all():
            raise ValueError(f"Empty or non-finite numeric data in {member}")
        return values

    def output_name(item):
        return (
            f"{item['cell']}__{item['method']}__{item['track']}__"
            f"{item['chromosome']}__{item['resolution'] // 1000}kb.arrow"
        )

    def convert_structure(archive, out_dir, item):
        values = read_member(archive, item["member"])
        source_kind = item["position_source"]
        expected_width = 5 if source_kind == "embedded" else 3
        if values.shape[1] != expected_width:
            raise ValueError(
                f"{item['member']}: expected {expected_width} columns, "
                f"found {values.shape[1]}"
            )

        if source_kind == "embedded":
            xyz = values[:, 2:5]
            starts = values[:, 0]
            ends = values[:, 1]
        else:
            xyz = values
            if source_kind == "covariates":
                intervals = read_member(archive, item["bins"], usecols=(0, 1, 2))
                expected_chromosome = int(item["chromosome"].removeprefix("chr"))
                if not np.all(intervals[:, 0] == expected_chromosome):
                    raise ValueError(f"Unexpected chromosome in {item['bins']}")
                starts, ends = intervals[:, 1], intervals[:, 2]
            elif source_kind == "normalized":
                intervals = read_member(archive, item["bins"], usecols=(0, 1))
                starts, ends = intervals[:, 0], intervals[:, 1]
            else:
                raise ValueError(f"Unknown position source: {source_kind}")

        if len(xyz) != len(starts):
            raise ValueError(
                f"{item['member']} has {len(xyz)} beads but {item['bins']} "
                f"has {len(starts)} genomic bins"
            )
        if not np.all(starts == np.floor(starts)) or not np.all(ends == np.floor(ends)):
            raise ValueError(f"Non-integer genomic interval in {item['member']}")
        if np.any(starts < 0) or np.any(ends <= starts) or np.any(np.diff(starts) <= 0):
            raise ValueError(f"Invalid or unsorted genomic bins for {item['member']}")

        name = output_name(item)
        metadata = {
            "paper_doi": "10.1186/s13059-016-0896-1",
            "dataset_doi": "10.5281/zenodo.45513",
            "source_member": item["member"],
            "genomic_position_source": item["bins"] or "embedded in structure file",
            "cell_type": item["cell"],
            "method": item["method"],
            "track": item["track"],
            "resolution_bp": str(item["resolution"]),
            "coordinate_units": "unspecified in source archive; values not rescaled",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, axis], type=pa.float64()) for axis in range(3)
            ]
            + [
                pa.array([item["chromosome"]] * len(xyz), type=pa.string()),
                pa.array(starts.astype(np.int64), type=pa.int64()),
            ],
            schema=schema,
        )

        destination = out_dir / name
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": name,
            "cell": item["cell"],
            "method": item["method"],
            "track": item["track"],
            "chr": item["chromosome"],
            "rows": table.num_rows,
            "coord_start": int(starts.min()),
            "coord_end": int(starts.max()),
            "position_source": source_kind,
        }

    return convert_structure, np, output_name, pa, zipfile


@app.cell
def _(
    ARCHIVE_PATH,
    MAX_STRUCTURES,
    OUT_DIR,
    STRUCTURES,
    convert_structure,
    output_name,
    zipfile,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_structures = STRUCTURES[:MAX_STRUCTURES]
    names = [output_name(item) for item in STRUCTURES]
    if len(names) != len(set(names)):
        raise ValueError("Arrow output names are not unique")

    with zipfile.ZipFile(ARCHIVE_PATH) as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f"Corrupt ZIP member: {bad_member}")
        conversions = [
            convert_structure(archive, OUT_DIR, item) for item in selected_structures
        ]
    print(f"Converted {len(conversions)} of {len(STRUCTURES)} structures into {OUT_DIR}")
    conversions
    return (conversions,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Validate the Arrow results

    Read each result back through Arrow IPC and check the exact schema, row count,
    chromosome, integer bin starts, and finite coordinates. Coordinate ranges are
    reported below. The three methods use different arbitrary coordinate scales;
    their values should not be compared as physical distances without the scaling
    described in the paper.
    """)


@app.cell
def _(OUT_DIR, conversions, np, pa):
    validation = []
    for record in conversions:
        arrow_path = OUT_DIR / record["file"]
        with pa.ipc.open_file(arrow_path) as reader:
            table = reader.read_all()
        expected_types = [pa.float64()] * 3 + [pa.string(), pa.int64()]
        if table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"{arrow_path.name}: incorrect columns")
        if [field.type for field in table.schema] != expected_types:
            raise TypeError(f"{arrow_path.name}: incorrect Arrow types")
        if table.num_rows != record["rows"] or table.num_rows == 0:
            raise ValueError(f"{arrow_path.name}: incorrect row count")
        if set(table["chr"].to_pylist()) != {record["chr"]}:
            raise ValueError(f"{arrow_path.name}: incorrect chromosome")
        coords = table["coord"].to_numpy(zero_copy_only=False)
        if np.any(np.diff(coords) <= 0):
            raise ValueError(f"{arrow_path.name}: coord is not strictly increasing")

        row = dict(record)
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{arrow_path.name}: non-finite {column} values")
            row[f"{column}_range"] = (float(values.min()), float(values.max()))
        row["bytes"] = arrow_path.stat().st_size
        validation.append(row)
    validation
    return (validation,)


@app.cell
def _(MAX_STRUCTURES, conversions, mo, validation):
    total_rows = sum(row["rows"] for row in validation)
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow files with **{total_rows:,} beads** "
                f"in total (MAX_STRUCTURES={MAX_STRUCTURES!r}). Every file has `chr` and "
                "`coord` populated. `coord_start`/`coord_end` below are the smallest and "
                "largest bin starts, not the end of the final bin."
            ),
            mo.ui.table(validation),
        ]
    )
    print(f"Validated {len(conversions)} Arrow files; {total_rows:,} beads in total")


if __name__ == "__main__":
    app.run()
