# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.19.11"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _():
    import collections
    import csv
    import hashlib
    import io
    import os
    import re
    import urllib.request
    import zipfile

    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc

    return collections, csv, hashlib, io, ipc, np, os, pa, re, urllib, zipfile


@app.cell
def _(mo):
    mo.md(
        """
        # Fission-yeast G2 locus trajectories → Apache Arrow

        This notebook converts the 3D live-cell trajectories deposited by Shinkai
        et al., *Integrative modeling of the genome structure and dynamics in
        fission yeast* (PNAS, 2026,
        [10.1073/pnas.2612002123](https://doi.org/10.1073/pnas.2612002123)), at
        [SSBD:repository 493](https://doi.org/10.24631/ssbd.repos.2026.02.493).

        Each input text file describes **one tagged genomic locus in one G2 cell
        over 61 frames**, not a whole-genome conformation. The notebook writes one
        Arrow IPC file per cell trajectory. Coordinates stay in the published
        micrometre units and imaging coordinate system; rows remain in time order.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).parent.resolve()
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Set to a small integer for a quick trial, or None for all 4,751 trajectories.
    MAX_STRUCTURES = None

    ARCHIVE_URL = (
        "https://ssbd.riken.jp/data/ssbd-000493/zip/data_XYZT_in_G2.zip"
    )
    ARCHIVE_SIZE = 24_016_880  # bytes, advertised by SSBD .tree/zip.json
    ARCHIVE_SHA256 = "b6ff1f7a8485cfd8feeadbda1e063a01dc25f21fdeb2e2bba0d3f2230d6c8d09"
    FRAME_INTERVAL_SECONDS = 30

    return (
        ARCHIVE_SHA256,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        BASE_DIR,
        DATA_DIR,
        FRAME_INTERVAL_SECONDS,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## 1. Download the coordinate archive

        Only `data_XYZT_in_G2.zip` (24,016,880 bytes; 22.9 MiB) is downloaded.
        It expands to 4,751 small text files with 68,105,585 bytes of numeric
        data. Files are read directly from the ZIP, so no extracted copy is made.
        Existing valid downloads are reused. The much larger raw-microscopy
        archives and unrelated Hi-C/PHi-C inputs are deliberately not downloaded.
        """
    )
    return


@app.cell
def _(ARCHIVE_SHA256, ARCHIVE_SIZE, ARCHIVE_URL, DATA_DIR, hashlib, os, urllib):
    def sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    archive_path = DATA_DIR / "data_XYZT_in_G2.zip"
    already_valid = (
        archive_path.exists()
        and archive_path.stat().st_size == ARCHIVE_SIZE
        and sha256(archive_path) == ARCHIVE_SHA256
    )
    if already_valid:
        print(f"Using cached {archive_path.name} ({ARCHIVE_SIZE:,} bytes)")
    else:
        archive_path.unlink(missing_ok=True)
        temporary = archive_path.with_suffix(".zip.part")
        request = urllib.request.Request(
            ARCHIVE_URL,
            headers={"User-Agent": "ssbd-trajectory-arrow-converter/1.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                content_length = response.headers.get("Content-Length")
                if content_length is not None and int(content_length) != ARCHIVE_SIZE:
                    raise ValueError(
                        f"Unexpected advertised archive size: {content_length}"
                    )
                with temporary.open("wb") as output:
                    for block in iter(lambda: response.read(1024 * 1024), b""):
                        output.write(block)
            if temporary.stat().st_size != ARCHIVE_SIZE:
                raise ValueError("Downloaded archive has the wrong size")
            if sha256(temporary) != ARCHIVE_SHA256:
                raise ValueError("Downloaded archive failed its SHA-256 check")
            os.replace(temporary, archive_path)
            print(f"Downloaded {archive_path.name} ({ARCHIVE_SIZE:,} bytes)")
        finally:
            temporary.unlink(missing_ok=True)

    return (archive_path,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 2. Resolve locus IDs to chromosomes and base pairs

        SSBD's directory names contain a locus name and numeric locus ID, for
        example `A01_594`. The paper's **Dataset S1** maps these IDs to genomic
        positions. Its 143-row CSV (including 12 loci without G2 trajectories)
        is embedded verbatim below and cached under `data/`; this avoids making a
        separate publisher-supplement request that can be blocked by anti-bot
        checks. The expected file size is 3,838 bytes and MD5 is
        `fa6ac39f20b5c27a7eb45ee6c9db9186`.

        `A`, `B`, and `C` are chromosomes **I**, **II**, and **III**, respectively.
        `coord` is the supplement's `Genomic position [bp]` without rounding or
        rebasing. [Dataset S1 source](https://www.pnas.org/doi/suppl/10.1073/pnas.2612002123/suppl_file/pnas.2612002123.sd01.csv).
        """
    )
    return


@app.cell
def _(DATA_DIR, csv, hashlib, io):
    # Verbatim PNAS Dataset S01 CSV (pnas.2612002123.sd01.csv).
    LOCUS_METADATA_CSV = """Locus name,Locus ID,Genomic position [bp],Genomic distance from centromere [kb],#Trajectories analyzed in G2 phase
A01,594,50946,3702.741,51
A02,595,94498,3659.189,44
A03,501,217912,3535.775,33
A04,596,272653,3481.034,50
A05,502,325930,3427.757,40
A06,597,425597,3328.09,44
A07,598,463596,3290.091,34
A08,503,553980,3199.707,48
A09,,639405,,
A10,600,667382,3086.305,23
A11,601,765526,2988.161,31
A12,602,842624,2911.063,35
A13,504,912607,2841.08,33
A14,603,981422,2772.265,42
A15,505,1027014,2726.673,22
A16,506,1089958,2663.729,42
A17,604,1210928,2542.759,40
A18,507,1276130,2477.557,35
A19,605,1329091,2424.596,34
A20,606,1381967,2371.72,36
A21,508,1485261,2268.426,36
A22,509,1572568,2181.119,34
A23,510,1664658,2089.029,27
A24,607,1760902,1992.785,40
A25,608,1866360,1887.327,48
A26,511,1921920,1831.767,51
A27,512,2052316,1701.371,34
A28,513,2110800,1642.887,37
A29,514,2215220,1538.467,31
A30,609,2304577,1449.11,32
A31,515,2385377,1368.31,38
A32,610,2438381,1315.306,19
A33,611,2527713,1225.974,49
A34,516,2600539,1153.148,50
A35,612,2669250,1084.437,64
A36,517,2786827,966.86,49
A37,613,2882384,871.303,35
A38,518,2937494,816.193,44
A39,614,2996013,757.674,28
A40,519,3059909,693.778,28
A41,615,3184877,568.81,32
A42,520,3281070,472.617,30
A43,521,3404852,348.835,39
A44,522,3497734,255.953,16
A45,523,3559368,194.319,39
A46,,3675200,,
A47,,3739076,,
A48,,3830016,,
A49,525,3920465,131.044,26
A50,618,4004001,214.58,42
A51,526,4106221,316.8,41
A52,527,4196586,407.165,37
A53,528,4299146,509.725,39
A54,529,4450168,660.747,22
A55,619,4510983,721.562,39
A56,530,4577519,788.098,38
A57,620,4648678,859.257,46
A58,621,4701979,912.558,36
A59,622,4782589,993.168,35
A60,531,4852463,1063.042,45
A61,532,4964028,1174.607,40
A62,533,5024382,1234.961,35
A63,,5096313,,
A64,623,5177335,1387.914,51
A65,535,5256188,1466.767,37
A66,536,5393083,1603.662,54
A67,624,5479451,1690.03,42
B01,537,110029,1492.235,41
B02,538,159887,1442.377,52
B03,539,277440,1324.824,24
B04,,343050,,
B05,626,449000,1153.264,38
B06,627,539260,1063.004,41
B07,540,636874,965.39,35
B08,,739653,,
B09,542,828428,773.836,37
B10,,934372,,
B11,629,1006688,595.576,31
B12,543,1028562,573.702,43
B13,544,1136375,465.889,32
B14,545,1224061,378.203,38
B15,546,1277831,324.433,29
B16,630,1363490,238.774,23
B17,547,1463491,138.773,36
B18,548,1554538,47.726,34
B19,,1648000,,
B20,549,1727771,83.024,28
B21,550,1823968,179.221,27
B22,551,1915147,270.4,41
B23,552,1962938,318.191,22
B24,553,2074884,430.137,37
B25,632,2159853,515.106,46
B26,554,2254416,609.669,36
B27,555,2366555,721.808,40
B28,556,2470824,826.077,58
B29,557,2553418,908.671,30
B30,558,2647289,1002.542,41
B31,559,2750390,1105.643,36
B32,560,2847916,1203.169,37
B33,561,2938954,1294.207,23
B34,562,3040956,1396.209,34
B35,633,3140566,1495.819,31
B36,563,3237304,1592.557,38
B37,564,3337527,1692.78,40
B38,565,3516819,1872.072,34
B39,634,3530977,1886.23,44
B40,566,3615774,1971.027,45
B41,567,3659380,2014.633,37
B42,568,3762502,2117.755,34
B43,635,3862500,2217.753,33
B44,569,3925880,2281.133,21
B45,636,3987400,2342.653,40
B46,,4110630,,
B47,,4172323,,
B48,570,4255523,2610.776,34
B49,571,4344090,2699.343,46
B50,572,4403495,2758.748,34
C01,639,42728,1028.176,42
C02,573,113974,956.93,35
C03,574,214549,856.355,34
C04,575,319994,750.91,34
C05,576,397988,672.916,38
C06,577,505789,565.115,25
C07,578,558957,511.947,37
C08,579,666416,404.488,36
C09,640,756290,314.614,21
C10,580,853882,217.022,37
C11,581,971822,99.082,28
C12,,1064740,,
C13,583,1140428,3.425,11
C14,584,1244477,107.474,39
C15,641,1316291,179.288,6
C16,585,1448223,311.22,41
C17,586,1524066,387.063,22
C18,642,1632149,495.146,24
C19,587,1727794,590.791,38
C20,588,1822398,685.395,37
C21,589,1928730,791.727,38
C22,590,2023785,886.782,28
C23,591,2107032,970.029,66
C24,592,2209985,1072.982,26
C25,593,2335879,1198.876,41
C26,643,2418000,1280.997,34
"""

    metadata_bytes = LOCUS_METADATA_CSV.encode("utf-8")
    assert len(metadata_bytes) == 3838
    assert hashlib.md5(metadata_bytes).hexdigest() == "fa6ac39f20b5c27a7eb45ee6c9db9186"
    metadata_path = DATA_DIR / "pnas.2612002123.sd01.csv"
    if not metadata_path.exists():
        metadata_path.write_bytes(metadata_bytes)
    assert metadata_path.read_bytes() == metadata_bytes, (
        "Cached Dataset S1 differs from the embedded, verified published table"
    )

    metadata_rows = list(csv.DictReader(io.StringIO(LOCUS_METADATA_CSV)))
    assert len(metadata_rows) == 143
    chromosome_by_prefix = {"A": "I", "B": "II", "C": "III"}
    loci = {}
    for metadata_row in metadata_rows:
        locus_id = metadata_row["Locus ID"]
        if not locus_id:
            continue
        locus_name = metadata_row["Locus name"]
        loci[locus_id] = {
            "locus_name": locus_name,
            "locus_id": int(locus_id),
            "chr": chromosome_by_prefix[locus_name[0]],
            "coord": int(metadata_row["Genomic position [bp]"]),
            "expected_trajectories": int(metadata_row["#Trajectories analyzed in G2 phase"]),
        }
    assert len(loci) == 131
    assert sum(v["expected_trajectories"] for v in loci.values()) == 4751
    print(f"Resolved {len(loci)} tracked loci from the 143-row Dataset S1")

    return loci, metadata_path


@app.cell
def _(mo):
    mo.md(
        """
        ## 3. Inventory and validate the source files

        Source paths match
        `data_XYZT_in_G2/<locus-name>_<locus-ID>/cell_<final-cell-ID>.txt`.
        The inventory checks every file against Dataset S1's per-locus trajectory
        counts and verifies the ZIP CRCs. `MAX_STRUCTURES` is applied **after**
        this complete inventory, so a trial run still validates what is present.
        """
    )
    return


@app.cell
def _(archive_path, collections, loci, re, zipfile):
    member_pattern = re.compile(
        r"data_XYZT_in_G2/(?P<batch_tag>[ABC]\d{2})_(?P<locus_id>\d+)/"
        r"cell_(?P<final_cell_id>\d+)\.txt"
    )
    with zipfile.ZipFile(archive_path) as inventory_archive:
        bad_member = inventory_archive.testzip()
        if bad_member is not None:
            raise ValueError(f"CRC failure in ZIP member {bad_member}")
        names = [
            info.filename
            for info in inventory_archive.infolist()
            if not info.is_dir()
        ]

    archive_members = []
    actual_counts = collections.Counter()
    for member_name in names:
        match = member_pattern.fullmatch(member_name)
        if match is None:
            raise ValueError(f"Unexpected archive member path: {member_name}")
        fields = match.groupdict()
        locus = loci.get(fields["locus_id"])
        if locus is None:
            raise ValueError(f"No Dataset S1 mapping for {member_name}")
        if fields["batch_tag"] != locus["locus_name"]:
            raise ValueError(f"Locus name/ID mismatch in {member_name}")
        actual_counts[fields["locus_id"]] += 1
        archive_members.append(
            {
                "name": member_name,
                "batch_tag": fields["batch_tag"],
                "final_cell_id": int(fields["final_cell_id"]),
                **locus,
            }
        )

    expected_counts = {
        locus_id: fields["expected_trajectories"]
        for locus_id, fields in loci.items()
    }
    assert dict(actual_counts) == expected_counts, "Per-locus file counts differ"
    archive_members.sort(
        key=lambda item: (item["locus_name"], item["final_cell_id"])
    )
    assert len(archive_members) == 4751
    print(
        f"Validated {len(archive_members):,} trajectories at "
        f"{len(actual_counts)} loci"
    )

    return (archive_members,)


@app.cell
def _(mo):
    mo.md(
        """
        ## 4. Convert each trajectory to Arrow IPC

        Every source file has 61 rows and nine columns: SPB XYZ (1–3), **locus
        XYZ (4–6)**, and nucleolus-centre XYZ (7–9). Only columns 4–6 become
        `x`, `y`, `z`; SPB and nucleolus coordinates are not genomic-locus
        positions and are omitted. Each output also carries `frame` (1–61),
        `time_seconds` (0, 30, …, 1800), and source identifiers.

        Output names are `out/<locus-name>_<locus-ID>_cell_<final-cell-ID>.arrow`.
        Existing `.arrow` files in `out/` are cleared so lowering
        `MAX_STRUCTURES` cannot leave stale outputs. Writes are atomic and use
        `pyarrow.ipc.new_file`.
        """
    )
    return


@app.cell
def _(
    FRAME_INTERVAL_SECONDS,
    MAX_STRUCTURES,
    OUT_DIR,
    archive_members,
    archive_path,
    ipc,
    np,
    os,
    pa,
    zipfile,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a nonnegative integer")
    selected = (
        archive_members
        if MAX_STRUCTURES is None
        else archive_members[:MAX_STRUCTURES]
    )
    for previous in OUT_DIR.glob("*.arrow"):
        previous.unlink()

    results = []
    output_paths = []
    with zipfile.ZipFile(archive_path) as conversion_archive:
        for index, member in enumerate(selected, start=1):
            with conversion_archive.open(member["name"]) as source:
                values = np.loadtxt(source, dtype=np.float64, ndmin=2)
            if values.shape != (61, 9):
                raise ValueError(
                    f"Expected 61 x 9 numeric data in {member['name']}, "
                    f"got {values.shape}"
                )
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite coordinate in {member['name']}")

            locus_xyz = values[:, 3:6]
            frame = np.arange(1, 62, dtype=np.int64)
            n_rows = len(frame)
            trajectory_table = pa.Table.from_arrays(
                [
                    pa.array(locus_xyz[:, 0], type=pa.float64()),
                    pa.array(locus_xyz[:, 1], type=pa.float64()),
                    pa.array(locus_xyz[:, 2], type=pa.float64()),
                    pa.array([member["chr"]] * n_rows, type=pa.string()),
                    pa.array(
                        np.full(n_rows, member["coord"], dtype=np.int64),
                        type=pa.int64(),
                    ),
                    pa.array(frame, type=pa.int64()),
                    pa.array((frame - 1) * FRAME_INTERVAL_SECONDS, type=pa.int64()),
                    pa.array([member["locus_name"]] * n_rows, type=pa.string()),
                    pa.array(
                        np.full(n_rows, member["locus_id"], dtype=np.int64),
                        type=pa.int64(),
                    ),
                    pa.array(
                        np.full(n_rows, member["final_cell_id"], dtype=np.int64),
                        type=pa.int64(),
                    ),
                    pa.array([member["batch_tag"]] * n_rows, type=pa.string()),
                ],
                names=[
                    "x",
                    "y",
                    "z",
                    "chr",
                    "coord",
                    "frame",
                    "time_seconds",
                    "locus_name",
                    "locus_id",
                    "final_cell_id",
                    "batch_tag",
                ],
            )
            trajectory_table = trajectory_table.replace_schema_metadata(
                {
                    "source": "10.24631/ssbd.repos.2026.02.493",
                    "source_member": member["name"],
                    "structure_type": "single-locus G2-cell trajectory",
                    "coordinate_units": "micrometres",
                    "frame_interval_seconds": str(FRAME_INTERVAL_SECONDS),
                }
            )

            output_path = OUT_DIR / (
                f"{member['locus_name']}_{member['locus_id']}_"
                f"cell_{member['final_cell_id']}.arrow"
            )
            temporary_path = output_path.with_suffix(".arrow.tmp")
            try:
                with ipc.new_file(
                    str(temporary_path), trajectory_table.schema
                ) as writer:
                    writer.write_table(trajectory_table)
                os.replace(temporary_path, output_path)
            finally:
                temporary_path.unlink(missing_ok=True)

            result = {
                "file": output_path.name,
                "structure_type": "single-locus trajectory",
                "locus_name": member["locus_name"],
                "locus_id": member["locus_id"],
                "final_cell_id": member["final_cell_id"],
                "rows": n_rows,
                "chr": member["chr"],
                "coord": member["coord"],
            }
            for axis_index, axis in enumerate(("x", "y", "z")):
                result[f"{axis}_min"] = float(locus_xyz[:, axis_index].min())
                result[f"{axis}_max"] = float(locus_xyz[:, axis_index].max())
            results.append(result)
            output_paths.append(output_path)
            if index % 500 == 0 or index == len(selected):
                print(f"Converted {index:,}/{len(selected):,} trajectories")

    return output_paths, results


@app.cell
def _(mo):
    mo.md(
        """
        ## 5. Read back and summarize the Arrow files

        The check below reopens every selected IPC file, checks its schema and
        row count, and reports global coordinate ranges. The browser contains
        one summary row per trajectory; the preview shows actual converted
        values. All rows in a trajectory share one `chr` and `coord`, while
        `frame` distinguishes the 61 observations.
        """
    )
    return


@app.cell
def _(ipc, mo, np, output_paths, pa, results):
    expected_types = [
        pa.float64(),
        pa.float64(),
        pa.float64(),
        pa.string(),
        pa.int64(),
        pa.int64(),
        pa.int64(),
        pa.string(),
        pa.int64(),
        pa.int64(),
        pa.string(),
    ]
    row_counts = set()
    chromosomes = set()
    genomic_positions = set()
    coordinate_min = np.full(3, np.inf)
    coordinate_max = np.full(3, -np.inf)
    preview = None

    for path in output_paths:
        with ipc.open_file(str(path)) as reader:
            output_table = reader.read_all()
        if output_table.schema.types != expected_types:
            raise ValueError(
                f"Unexpected schema in {path.name}: {output_table.schema}"
            )
        if output_table.num_rows != 61:
            raise ValueError(f"Unexpected row count in {path.name}")
        row_counts.add(output_table.num_rows)
        chromosomes.update(output_table["chr"].to_pylist())
        genomic_positions.update(output_table["coord"].to_pylist())
        xyz = np.column_stack(
            [
                output_table[axis].to_numpy(zero_copy_only=False)
                for axis in ("x", "y", "z")
            ]
        )
        coordinate_min = np.minimum(coordinate_min, xyz.min(axis=0))
        coordinate_max = np.maximum(coordinate_max, xyz.max(axis=0))
        if preview is None:
            preview = output_table.slice(0, 5)

    summary_stats = {
        "structures": len(output_paths),
        "total_rows": len(output_paths) * 61,
        "rows_per_structure": sorted(row_counts),
        "chromosomes": sorted(chromosomes),
        "loci": len(genomic_positions),
        "coord_range_bp": (
            [min(genomic_positions), max(genomic_positions)]
            if genomic_positions
            else None
        ),
        "x_range_um": coordinate_min[0].item() if results else None,
        "x_max_um": coordinate_max[0].item() if results else None,
        "y_range_um": coordinate_min[1].item() if results else None,
        "y_max_um": coordinate_max[1].item() if results else None,
        "z_range_um": coordinate_min[2].item() if results else None,
        "z_max_um": coordinate_max[2].item() if results else None,
    }
    print(f"Read back {summary_stats['structures']:,} Arrow files")
    print(f"Total rows: {summary_stats['total_rows']:,}; rows/file: {row_counts}")
    if results:
        print(
            "Locus coordinate ranges (um): "
            f"x [{coordinate_min[0]:.6f}, {coordinate_max[0]:.6f}], "
            f"y [{coordinate_min[1]:.6f}, {coordinate_max[1]:.6f}], "
            f"z [{coordinate_min[2]:.6f}, {coordinate_max[2]:.6f}]"
        )
        print(
            f"Genomic positions: {min(genomic_positions):,}–"
            f"{max(genomic_positions):,} bp; chromosomes {sorted(chromosomes)}"
        )

    results_browser = mo.ui.table(results, page_size=10, label="Converted structures")
    preview_browser = (
        mo.ui.table(preview.to_pylist(), label="First five converted rows")
        if preview is not None
        else mo.md("No structures selected.")
    )
    mo.vstack(
        [
            mo.md(f"### Run summary\n\n```json\n{summary_stats}\n```"),
            results_browser,
            preview_browser,
        ]
    )
    return preview, results_browser, summary_stats


if __name__ == "__main__":
    app.run()
