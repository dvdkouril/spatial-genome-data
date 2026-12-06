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

    mo.md(
        """
        # RotoStep ChromoShake chains → Arrow

        Convert the three static bead-chain configurations in
        [BloomLabYeast/RotoStep](https://github.com/BloomLabYeast/RotoStep) to
        Apache Arrow IPC files for uchimata. The linked paper is Walker *et al.*,
        **Transient crosslinking kinetics optimize gene cluster interactions**
        (2019), DOI [10.1371/journal.pcbi.1007124](https://doi.org/10.1371/journal.pcbi.1007124).

        These are generic DNA/chromatin polymer examples, not mapped genomic loci.
        Each output therefore has only float64 `x`, `y`, and `z` columns, with the
        published coordinates in metres.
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

    # None converts all three structures; set to 1 or 2 for a quick trial.
    MAX_STRUCTURES = None
    COMMIT = "697ec1117d9218e1da951c323f824d36f4e4ceaa"
    BASE_URL = (
        "https://raw.githubusercontent.com/BloomLabYeast/RotoStep/"
        f"{COMMIT}"
    )
    SOURCE_FILES = (
        ("pinned_chain.cfg", 9_904),
        ("dual_pinned_chain.cfg", 9_904),
        ("half_loop.cfg", 34_835),
    )
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    return (
        BASE_URL,
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_FILES,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download the configurations

        The commit-pinned raw files total 54,643 bytes (about 53 KiB). Their
        expected sizes are checked before downloading; complete cached files in
        `data/` are reused. Each `.cfg` is one static structure, not a trajectory.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size, max_bytes):
        if expected_size > max_bytes:
            raise ValueError(f"Refusing to download {destination.name}: over 5 GiB")
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{expected_size:,}. Delete it and rerun this cell."
                )
            return "cached"

        headers = {"User-Agent": "rotostep-arrow-converter/1.0"}
        with urlopen(Request(url, method="HEAD", headers=headers), timeout=30) as response:
            remote_size = response.headers.get("Content-Length")
        if remote_size is not None and int(remote_size) != expected_size:
            raise ValueError(
                f"Remote {destination.name} has {remote_size} bytes; "
                f"expected {expected_size}."
            )

        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(Request(url, headers=headers), timeout=60) as response:
                with temporary.open("wb") as output:
                    shutil.copyfileobj(response, output)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise IOError(
                    f"Incomplete download of {destination.name}: {actual_size:,} "
                    f"of {expected_size:,} bytes"
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(BASE_URL, DATA_DIR, MAX_DOWNLOAD_BYTES, MAX_STRUCTURES, SOURCE_FILES, download_file):
    if not (MAX_STRUCTURES is None or (
        isinstance(MAX_STRUCTURES, int) and MAX_STRUCTURES >= 0
    )):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_sources = SOURCE_FILES[:MAX_STRUCTURES]
    downloaded_files = []
    for filename, expected_size in selected_sources:
        destination = DATA_DIR / filename
        status = download_file(
            f"{BASE_URL}/{filename}", destination, expected_size, MAX_DOWNLOAD_BYTES
        )
        print(f"{status}: {filename} ({expected_size:,} bytes)")
        downloaded_files.append(destination)
    return downloaded_files, selected_sources


@app.cell
def _(mo):
    mo.md(
        """
        ## Parse masses and follow the springs

        A `mass` record is `mass id mass_kg x y z [color]`; fields 4–6 are the
        coordinates. `spring id1 id2 rest_length spring_constant` records define
        connectivity. The parser checks that all masses belong to one unbranched
        chain, then orders beads from the lowest-ID endpoint along its springs.

        The RotoStep README describes the pinned chain as one micron long, and its
        C++ generator converts microns to metres. The spring rest lengths are
        `1e-8`, consistent with 10 nm spacing. Coordinates are not rescaled.
        """
    )
    return


@app.cell
def _():
    import math
    from collections import defaultdict

    def read_chain(path):
        masses = {}
        edges = []
        for line_number, raw_line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            fields = raw_line.strip().split()
            if not fields or fields[0].startswith("#"):
                continue
            if fields[0] == "mass":
                if len(fields) < 6:
                    raise ValueError(f"Bad mass record at {path.name}:{line_number}")
                bead_id = int(fields[1])
                if bead_id in masses:
                    raise ValueError(f"Duplicate bead ID {bead_id} in {path.name}")
                xyz = tuple(float(value) for value in fields[3:6])
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"Non-finite coordinate at {path.name}:{line_number}")
                masses[bead_id] = xyz
            elif fields[0] == "spring":
                if len(fields) < 5:
                    raise ValueError(f"Bad spring record at {path.name}:{line_number}")
                edges.append((int(fields[1]), int(fields[2])))

        if len(masses) < 2:
            raise ValueError(f"Expected a chain of at least two beads in {path.name}")
        adjacency = defaultdict(list)
        for left, right in edges:
            if left == right or left not in masses or right not in masses:
                raise ValueError(f"Invalid spring {left}–{right} in {path.name}")
            adjacency[left].append(right)
            adjacency[right].append(left)
        if len(edges) != len(masses) - 1 or set(adjacency) != set(masses):
            raise ValueError(f"Springs do not form one simple chain in {path.name}")
        endpoints = sorted(bead for bead, neighbors in adjacency.items() if len(neighbors) == 1)
        if len(endpoints) != 2 or any(len(neighbors) > 2 for neighbors in adjacency.values()):
            raise ValueError(f"Branched or cyclic spring graph in {path.name}")

        order = []
        previous, current = None, endpoints[0]
        while current is not None:
            order.append(current)
            candidates = [bead for bead in adjacency[current] if bead != previous]
            previous, current = current, (candidates[0] if candidates else None)
        if len(order) != len(masses) or len(set(order)) != len(order):
            raise ValueError(f"Disconnected spring graph in {path.name}")
        return [masses[bead_id] for bead_id in order]

    return (read_chain,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Write one Arrow IPC file per chain

        `chr` and `coord` are omitted deliberately. RotoStep supplies no chromosome,
        genomic interval, or bead-to-base-pair mapping for these examples. Bead IDs
        define connectivity only and must not be presented as genomic positions.
        Provenance and coordinate units are retained as Arrow schema metadata.
        """
    )
    return


@app.cell
def _(BASE_URL, OUT_DIR, downloaded_files, read_chain):
    import numpy as np
    import pyarrow as pa

    def write_arrow(source_path):
        coordinates = np.asarray(read_chain(source_path), dtype=np.float64)
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
            ],
            metadata={
                b"source_repository": b"https://github.com/BloomLabYeast/RotoStep",
                b"source_url": f"{BASE_URL}/{source_path.name}".encode(),
                b"paper_doi": b"10.1371/journal.pcbi.1007124",
                b"coordinate_units": b"m",
                b"bead_order": b"spring connectivity from lowest-ID endpoint",
            },
        )
        table = pa.Table.from_arrays(
            [pa.array(coordinates[:, axis], type=pa.float64()) for axis in range(3)],
            schema=schema,
        )
        destination = OUT_DIR / f"{source_path.stem}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.OSFile(str(temporary), "wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Wrote {destination.name}: {table.num_rows} beads")
        return destination

    written_files = [write_arrow(path) for path in downloaded_files]
    return np, pa, written_files


@app.cell
def _(mo, np, pa, written_files):
    summaries = []
    for path in written_files:
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        assert table.column_names == ["x", "y", "z"]
        assert all(table.column(axis).type == pa.float64() for axis in ("x", "y", "z"))
        xyz = np.column_stack([table[column].to_numpy() for column in ("x", "y", "z")])
        assert np.isfinite(xyz).all()
        summaries.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "x range (µm)": f"{xyz[:, 0].min() * 1e6:.6g} … {xyz[:, 0].max() * 1e6:.6g}",
                "y range (µm)": f"{xyz[:, 1].min() * 1e6:.6g} … {xyz[:, 1].max() * 1e6:.6g}",
                "z range (µm)": f"{xyz[:, 2].min() * 1e6:.6g} … {xyz[:, 2].max() * 1e6:.6g}",
            }
        )
        print(f"\n{path.name}: {table.schema}")
        print(f"First three rows: {table.slice(0, 3).to_pylist()}")

    if summaries:
        columns = list(summaries[0])
        lines = [
            "## Output check",
            "",
            "Ranges below are displayed in µm; values stored in Arrow remain in metres.",
            "",
            "| " + " | ".join(columns) + " |",
            "| " + " | ".join("---" for _ in columns) + " |",
        ]
        lines.extend(
            "| " + " | ".join(str(row[column]) for column in columns) + " |"
            for row in summaries
        )
        mo.md("\n".join(lines))
    else:
        mo.md("No structures selected; set `MAX_STRUCTURES` to `None` or a positive integer.")
    return (summaries,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Scope and caveat

        Walker *et al.* describe full-yeast-genome simulations with 2,803 beads of
        approximately 5 kb each, but their Data Availability statement says those
        very large simulation files were not deposited. The organization link points
        to experimental data and code; these three RotoStep examples are the static
        coordinate files found there. They should not be interpreted as the paper's
        full-genome models, and the paper's 5 kb resolution is not applied to them.
        """
    )
    return


if __name__ == "__main__":
    app.run()
