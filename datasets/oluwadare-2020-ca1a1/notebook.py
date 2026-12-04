# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "marimo",
#     "numpy",
#     "pyarrow",
# ]
# ///

import marimo

__generated_with = "0.18.4"
app = marimo.App()


@app.cell
def _():
    import re
    import shutil
    import urllib.request
    from pathlib import Path

    import numpy as np
    import pyarrow as pa

    return Path, np, pa, re, shutil, urllib


@app.cell
def _():
    import marimo as mo

    mo.md(
        """
        # Convert GSDB chromosome models to Arrow

        [GSDB](https://gsdb.mu.hekademeia.org/) contains models from many Hi-C
        datasets and reconstruction algorithms, so this notebook converts a few
        explicitly selected examples rather than downloading the whole portal.
        Each selected `.g.pdb` file is one chromosome model and becomes one
        Apache Arrow IPC file.
        """
    )
    return (mo,)


@app.cell
def _(Path):
    # Set this to a small integer while testing; None converts every request below.
    MAX_STRUCTURES = None

    DATA_DIR = Path(__file__).resolve().parent / "data"
    OUT_DIR = Path(__file__).resolve().parent / "out"
    GSDB_FILES = "https://calla.rnet.missouri.edu/genome3d/GSDB/Database"

    # All examples are human A549 Hi-C (GSE92825_ENCFF056VLK), hg38,
    # vanilla-coverage normalized, at 2.5 Mb resolution.
    EXAMPLE = {
        "gsdb_id": "AU4505QU",
        "dataset": "GSE92825_ENCFF056VLK",
        "normalization": "VC",
        "resolution": "2.5mb",
    }
    STRUCTURE_REQUESTS = [
        {**EXAMPLE, "algorithm": "LorDG", "chromosome": "chr1"},
        {**EXAMPLE, "algorithm": "MOGEN", "chromosome": "chr1"},
        {**EXAMPLE, "algorithm": "Chromosome3D", "chromosome": "chr1"},
        {**EXAMPLE, "algorithm": "LorDG", "chromosome": "chr2"},
    ]

    selected_requests = (
        STRUCTURE_REQUESTS
        if MAX_STRUCTURES is None
        else STRUCTURE_REQUESTS[:MAX_STRUCTURES]
    )
    selected_requests
    return DATA_DIR, GSDB_FILES, OUT_DIR, selected_requests


@app.cell
def _(mo):
    mo.md(
        """
        ## Download individual structures

        GSDB's browse page links per-dataset tar archives. Its directory listings
        also expose individual models at
        `Database/<GSDB ID>/<dataset>/<normalization_resolution>/<algorithm>/<chromosome>.g.pdb`.
        Use `.g.pdb`, not plain `.pdb`: the former includes genomic metadata.
        Downloads are cached under `data/` beside this notebook. A HEAD request
        checks the size first, and downloads are refused above 5 GiB.
        """
    )
    return


@app.cell
def _(DATA_DIR, GSDB_FILES, Path, shutil, urllib, selected_requests):
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    def remote_path(request):
        return "/".join(
            [
                request["gsdb_id"],
                request["dataset"],
                f"{request['normalization']}_{request['resolution']}",
                request["algorithm"],
                f"{request['chromosome']}.g.pdb",
            ]
        )

    def local_path(request):
        return DATA_DIR.joinpath(*remote_path(request).split("/"))

    def output_name(request):
        return "__".join(
            [
                request["dataset"],
                f"{request['normalization']}_{request['resolution']}",
                request["algorithm"],
                request["chromosome"],
            ]
        )

    def download(url, destination, max_bytes=MAX_DOWNLOAD_BYTES):
        if destination.is_file():
            print(f"Using cached {destination.relative_to(DATA_DIR)}")
            return destination

        headers = {"User-Agent": "GSDB-to-Arrow/1.0"}
        head = urllib.request.Request(url, method="HEAD", headers=headers)
        with urllib.request.urlopen(head, timeout=60) as response:
            size = response.headers.get("Content-Length")
        if size is not None and int(size) > max_bytes:
            raise ValueError(f"Refusing {url}: {int(size):,} bytes exceeds the limit")

        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_suffix(destination.suffix + ".part")
        try:
            get = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(get, timeout=60) as response:
                size = response.headers.get("Content-Length")
                if size is not None and int(size) > max_bytes:
                    raise ValueError(f"Refusing {url}: file exceeds the size limit")
                with partial.open("wb") as handle:
                    shutil.copyfileobj(response, handle)
            partial.replace(destination)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
        print(f"Downloaded {destination.relative_to(DATA_DIR)} ({destination.stat().st_size:,} bytes)")
        return destination

    downloaded_files = [
        download(f"{GSDB_FILES}/{remote_path(request)}", local_path(request))
        for request in selected_requests
    ]
    return downloaded_files, output_name


@app.cell
def _(downloaded_files, mo):
    preview = "\n".join(downloaded_files[0].read_text().splitlines()[:12])
    mo.md(
        f"""
        ### Example of the published format

        `{downloaded_files[0].name}` starts with the following records. Notice
        that each genomic interval follows its coordinate-bearing `ATOM` record.

        ```text
        {preview}
        ```
        """
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse coordinates and exact bin positions

        PDB coordinates are read from the fixed-width ATOM fields (columns
        31–38, 39–46, and 47–54). This also works when adjacent numbers have no
        separating space. The following `REMARK <chromosome> <start> <end>`
        supplies each bead's interval. These published positions account for
        filtered/missing bins; they must **not** be reconstructed as
        `row_index * resolution`. The Arrow `coord` column is the interval start
        in bp, and `chr` is normalized to names such as `chr1`.
        """
    )
    return


@app.cell
def _(np, pa, re):
    def parse_gpdb(path):
        beads = []
        pending = None
        for line_number, line in enumerate(path.read_text().splitlines(), start=1):
            if line.startswith(("ATOM  ", "HETATM")):
                if pending is not None:
                    raise ValueError(
                        f"{path}:{pending[0]}: ATOM has no genomic REMARK"
                    )
                try:
                    xyz = (
                        float(line[30:38]),
                        float(line[38:46]),
                        float(line[46:54]),
                    )
                except ValueError as error:
                    raise ValueError(
                        f"{path}:{line_number}: cannot parse ATOM coordinates: {line!r}"
                    ) from error
                pending = (line_number, xyz)
                continue

            match = re.fullmatch(r"REMARK\s+(\S+)\s+(\d+)\s+(\d+)\s*", line)
            if match is None:
                continue
            if pending is None:
                raise ValueError(
                    f"{path}:{line_number}: genomic REMARK has no preceding ATOM"
                )
            chromosome, start, end = match.groups()
            if int(end) < int(start):
                raise ValueError(f"{path}:{line_number}: invalid genomic interval")
            if not chromosome.startswith("chr"):
                chromosome = "chr" + chromosome
            beads.append((*pending[1], chromosome, int(start), int(end)))
            pending = None

        if pending is not None:
            raise ValueError(f"{path}:{pending[0]}: final ATOM has no genomic REMARK")
        if not beads:
            raise ValueError(f"{path}: no ATOM/genomic-REMARK pairs found")

        xyz = np.asarray([bead[:3] for bead in beads], dtype=np.float64)
        if not np.isfinite(xyz).all():
            raise ValueError(f"{path}: non-finite coordinates")
        return pa.Table.from_arrays(
            [
                pa.array(xyz[:, 0], type=pa.float64()),
                pa.array(xyz[:, 1], type=pa.float64()),
                pa.array(xyz[:, 2], type=pa.float64()),
                pa.array([bead[3] for bead in beads], type=pa.string()),
                pa.array([bead[4] for bead in beads], type=pa.int64()),
            ],
            names=["x", "y", "z", "chr", "coord"],
        )

    return (parse_gpdb,)


@app.cell
def _(OUT_DIR, downloaded_files, mo, output_name, pa, parse_gpdb, selected_requests):
    mo.md(
        """
        ## Write one Arrow IPC file per model

        Only the five requested columns are written. Coordinates remain exactly
        in the published model units; there is no centering or rescaling.
        """
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    output_paths = []
    for request, source in zip(selected_requests, downloaded_files, strict=True):
        _table = parse_gpdb(source)
        destination = OUT_DIR / f"{output_name(request)}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        with pa.OSFile(str(temporary), "wb") as sink:
            with pa.ipc.new_file(sink, _table.schema) as writer:
                writer.write_table(_table)
        temporary.replace(destination)
        output_paths.append(destination)
        print(f"Wrote {destination.name}: {_table.num_rows:,} beads")
    return (output_paths,)


@app.cell
def _(mo, output_paths, pa):
    # Read the files back, check their schemas, and summarize their contents.
    expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
    summaries = []
    for path in output_paths:
        with pa.ipc.open_file(str(path)) as _reader:
            _table = _reader.read_all()
        assert _table.column_names == ["x", "y", "z", "chr", "coord"]
        assert _table.schema.types == expected_types
        assert _table.num_rows > 0
        summaries.append(
            {
                "file": path.name,
                "rows": _table.num_rows,
                "x_range": (min(_table["x"].to_pylist()), max(_table["x"].to_pylist())),
                "y_range": (min(_table["y"].to_pylist()), max(_table["y"].to_pylist())),
                "z_range": (min(_table["z"].to_pylist()), max(_table["z"].to_pylist())),
                "chromosomes": sorted(set(_table["chr"].to_pylist())),
                "coord_range_bp": (
                    min(_table["coord"].to_pylist()),
                    max(_table["coord"].to_pylist()),
                ),
            }
        )
    mo.md("## Written files\n\n" + "\n".join(f"- `{p.name}`" for p in output_paths))
    summaries
    return (summaries,)


@app.cell
def _(output_paths, pa):
    with pa.ipc.open_file(str(output_paths[0])) as _reader:
        first_output_preview = _reader.read_all().slice(0, 6)
    first_output_preview
    return


if __name__ == "__main__":
    app.run()
